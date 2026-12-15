
"""Instruction-event software study; private symbolic ISA, no RTL encoding."""
import argparse, binascii, hashlib, json, platform, random, subprocess, sys
from collections import deque
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
PROFILES={'xor':(8,0,0), 'crc8':(8,7,0), 'crc16':(16,0x1021,0xffff)}

def reference(data,profile):
    if profile=='crc16': return binascii.crc_hqx(bytes(data),0xffff)
    if profile=='xor':
        value=0
        for byte in data:value^=byte
        return value
    # Independent polynomial long division, not the VM's feedback loop.
    value=int.from_bytes(bytes(data)+b'\0','big'); divisor=0x107
    for bit in range(value.bit_length()-1,7,-1):
        if value&(1<<bit):value^=divisor<<(bit-8)
    return value

def frame(payload,profile,command=1,length=None):
    body=[command,len(payload) if length is None else length,*payload]
    return [0xa5,*body,*reference(body,profile).to_bytes(PROFILES[profile][0]//8,'big')]

def program(profile,backend):
    code=[];labels={}
    def label(n):labels[n]=len(code)
    def emit(op,*args):code.append((op,*args))
    def update(src):
        emit('FEED',src)
        if profile=='xor':return
        if backend!='alu':emit('CRC_STEP',8 if backend=='serial' else 1);return
        emit('BITS',8); name='bit'+str(len(code));label(name)
        emit('SHIFT');emit('NO_CARRY',name+'next');emit('POLY');label(name+'next');emit('BIT_DEC',name)
    emit('PIN_INIT');label('seek');emit('RX_IDLE','recover');emit('EQ',0xa5,'command');emit('JMP','seek')
    label('command');emit('RX','recover');emit('EQ',1,'length');emit('JMP','recover')
    label('length');emit('RX','recover');emit('MAX',16,'recover');emit('LEN');emit('INIT')
    update('one');update('length')
    label('payload');emit('EMPTY','check');emit('RX','recover');emit('STORE');update('rx');emit('DEC');emit('JMP','payload')
    label('check')
    for byte in range(PROFILES[profile][0]//8):
        emit('RX','recover');emit('CHECK',byte,'recover')
    emit('TX',0x5a);emit('TX',1);emit('TX_LEN');emit('REWIND')
    label('reply');emit('END','trailer');emit('READ');emit('TX_RX');emit('JMP','reply')
    label('trailer')
    for byte in range(PROFILES[profile][0]//8):emit('TX_CRC',byte)
    emit('JMP','seek');label('recover');emit('DISCARD');emit('JMP','seek')
    # Existing UART serializer expands to LOAD_TX/MOV_RX_TX plus eight
    # instructions (LOOP/OUT/DELAY/TXBIT/DELAY/DJNZ/OUT/DELAY), inline.
    words=sum(9 if op[0].startswith('TX') else 3 if op[0]=='CHECK' else 2 if op[0]=='PIN_INIT' else 1 for op in code)
    return code,labels,words

class VM:
    def __init__(self,profile,backend,events,depth=2,capacity=16):
        self.profile=profile;self.backend=backend;self.width,self.poly,self.seed=PROFILES[profile]
        self.code,self.labels,self.words=program(profile,backend)
        self.events=deque(events);self.queue=deque();self.depth=depth;self.capacity=capacity
        self.time=0;self.pc=0;self.rx=0;self.crc=0;self.remaining=0;self.length=0;self.bits=0
        self.mem=[];self.index=0;self.carry=0;self.error=False;self.max_queue=0;self.max_mem=0
        self.op_cycles={};self.overruns=0;self.recoveries=0;self.output=[];self.starts=[];self.steps=0
    def advance(self,n):
        end=self.time+n
        # Pre-edge semantics: events at the next instruction edge cannot bypass FIFO.
        while self.events and self.events[0][0]<end:
            _,byte,bad=self.events.popleft()
            if bad:self.error=True
            elif len(self.queue)==self.depth:self.error=True;self.overruns+=1
            else:self.queue.append(byte);self.max_queue=max(self.max_queue,len(self.queue))
        self.time=end
    def branch(self,name):self.pc=self.labels[name]
    def run(self,limit):
        while self.time<limit:
            self.steps+=1; ins=self.code[self.pc];op,*a=ins;self.pc+=1;cost=1
            if op=='PIN_INIT':cost=2
            elif op in ('RX','RX_IDLE'):
                if self.error:self.branch(a[0])
                elif self.queue:self.rx=self.queue.popleft()
                else:
                    next_time=self.events[0][0]+1 if self.events else limit
                    if op=='RX' and next_time-self.time>3000:
                        cost=3000;self.branch(a[0])
                    else:cost=max(1,next_time-self.time);self.pc-=1
            elif op=='EQ':
                if self.rx==a[0]:self.branch(a[1])
            elif op=='JMP':self.branch(a[0])
            elif op=='MAX':
                if self.rx>a[0]:self.branch(a[1])
            elif op=='LEN':self.length=self.remaining=self.rx;self.mem=[];self.index=0
            elif op=='INIT':self.crc=self.seed
            elif op=='FEED':
                value={'one':1,'length':self.length,'rx':self.rx}[a[0]]
                self.crc^=value<<(self.width-8)
            elif op=='CRC_STEP':
                cost=a[0]
                for _ in range(8):self.shift();self.crc^=self.poly if self.carry else 0
            elif op=='BITS':self.bits=a[0]
            elif op=='SHIFT':self.shift()
            elif op=='NO_CARRY':
                if not self.carry:self.branch(a[0])
            elif op=='POLY':self.crc^=self.poly
            elif op=='BIT_DEC':
                self.bits-=1
                if self.bits:self.branch(a[0])
            elif op=='EMPTY':
                if self.remaining==0:self.branch(a[0])
            elif op=='STORE':
                if len(self.mem)>=self.capacity:self.branch('recover')
                else:self.mem.append(self.rx);self.index+=1;self.max_mem=max(self.max_mem,len(self.mem))
            elif op=='DEC':self.remaining-=1
            elif op=='CHECK':
                cost=2
                if self.rx!=self.crc.to_bytes(self.width//8,'big')[a[0]]:self.branch(a[1])
            elif op=='REWIND':self.index=0
            elif op=='END':
                if self.index==len(self.mem):self.branch(a[0])
            elif op=='READ':self.rx=self.mem[self.index];self.index+=1
            elif op.startswith('TX'):
                value=a[0] if op=='TX' else self.length if op=='TX_LEN' else self.rx if op=='TX_RX' else self.crc.to_bytes(self.width//8,'big')[a[0]]
                self.starts.append(self.time+2);self.output.append(value);cost=1740
            elif op=='DISCARD':
                self.queue.clear();self.error=False;self.mem=[];self.recoveries+=1
            else:raise AssertionError(op)
            self.op_cycles[op]=self.op_cycles.get(op,0)+cost
            self.advance(cost)
        return self
    def shift(self):
        self.carry=self.crc>>(self.width-1);self.crc=(self.crc<<1)&((1<<self.width)-1)

def events(data,start=0,bit_ticks=174,bad=-1):
    # Independent byte receiver abstraction: byte visible at stop center +3 clocks.
    return [(start+i*10*bit_ticks+9*bit_ticks+bit_ticks//2+3,b,i==bad) for i,b in enumerate(data)]

def trial(payload,profile,backend,depth=2,capacity=16,bit_ticks=174):
    request=frame(payload,profile); wire=events(request,bit_ticks=bit_ticks)
    m=VM(profile,backend,wire,depth,capacity).run(len(request)*10*bit_ticks+(len(payload)+8)*1745+5000)
    expected=[0x5a,*request[1:]]
    assert m.output==expected,(profile,backend,len(payload),m.output)
    stop=wire[-1][0]-3
    return dict(words=m.words,program_bytes=m.words*3,fits_64_words=m.words<=64,
        stop_center_to_reply_cycles=m.starts[0]-stop,first_request_to_last_reply_cycles=m.starts[-1]+1740,
        peak_rx_fifo=m.max_queue,peak_payload_bytes=m.max_mem,overruns=m.overruns,
        reply_bytes=len(expected),per_packet_host_transactions=0)

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=ROOT/'runs/variable-packet-study');args=p.parse_args();out=args.out;out.mkdir(parents=True,exist_ok=True)
    result=dict(result='FAIL',model_only=True,source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),python=sys.version,platform=platform.platform(),git_status=subprocess.check_output(['git','status','--short'],cwd=ROOT,text=True),source_sha256={n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in ['model/engine.py','tools/assembler.py','tools/isa_v2.py']},measurements={},checks={})
    try:
        from tools.assembler import assemble
        from model.engine import Engine
        uart_source="OUT 2,2\nOE 2,2\nLOAD_TX 150\nLOOP 8\nOUT 2,0\nDELAY 173\nbit:\nTXBIT P1,LSB\nDELAY 172\nDJNZ bit\nOUT 2,2\nDELAY 171\nHALT\n"
        e=Engine();words=assemble(uart_source);e.load_program(words);e.start();first=None
        while e.running:
            e.tick(4)
            if first is None and e.oe&2 and not e.out&2:first=e.cycle
        assert len(words)-3==9 and e.cycle-3==1740 and first-3==2
        result['uart_macro_calibration']=dict(public_model_words=9,cycles=1740,start_offset=2)
        assert reference(b'123456789','crc8')==0xf4
        assert reference(b'123456789','crc16')==0x29b1
        rng=random.Random(2435)
        for profile in PROFILES:
            for backend in (['alu'] if profile=='xor' else ['alu','serial','parallel']):
                name=profile+'_'+backend;code,labels,words=program(profile,backend)
                (out/(name+'.pseudo.asm')).write_text('\n'.join(f'{i:03}: '+str(op) for i,op in enumerate(code))+'\n')
                cases=[]
                for length in range(17):
                    for pattern in [bytes(length),bytes([255])*length,bytes(rng.randrange(256) for _ in range(length))]:
                        cases.append(trial(pattern,profile,backend))
                result['measurements'][name]=dict(words=words,bytes=words*3,fits_64=words<=64,valid_cases=len(cases),latency_cycles_range=[min(c['stop_center_to_reply_cycles'] for c in cases),max(c['stop_center_to_reply_cycles'] for c in cases)],length_sweep=[trial(bytes(range(n)),profile,backend) for n in range(17)])
                recovery=0
                valid=frame([0,0xa5,255],profile);expected=[0x5a,*valid[1:]]
                bad_packets=[frame([1,2],profile,command=3),frame([],profile,length=17),frame([],profile,length=255)]
                corrupt=frame([1,2],profile);corrupt[-1]^=1;bad_packets.append(corrupt)
                bad_packets += [valid[:i] for i in range(1,len(valid))]
                for bad in bad_packets:
                    start=len(bad)*1740+8000
                    m=VM(profile,backend,events(bad)+events(valid,start)).run(start+50000)
                    assert m.output==expected,(name,bad,m.output);recovery+=1
                for index in range(len(valid)):
                    start=len(valid)*1740+8000
                    m=VM(profile,backend,events(valid,bad=index)+events(valid,start)).run(start+50000)
                    assert m.output==expected;recovery+=1
                result['checks'][name]=dict(recovery_cases=recovery)
        # Exhaust all single-bit errors on a representative maximum frame.
        corruption={}
        for profile in PROFILES:
            body=frame(list(range(16)),profile)[1:];check_bytes=PROFILES[profile][0]//8
            missed=0
            for bit in range(len(body)*8):
                bad=body.copy();bad[bit//8]^=1<<(bit%8)
                missed+=reference(bad[:-check_bytes],profile)==int.from_bytes(bytes(bad[-check_bytes:]),'big')
            assert missed==0
            paired=body.copy();paired[2]^=1;paired[3]^=1
            accepted=0
            valid=frame([0x55],profile);expected=[0x5a,*valid[1:]]
            for bit in range(len(body)*8):
                bad=body.copy();bad[bit//8]^=1<<(bit%8);bad=[0xa5,*bad]
                start=len(bad)*1740+8000
                m=VM(profile,'alu' if profile=='xor' else 'serial',events(bad)+events(valid,start)).run(start+60000)
                assert m.output==expected,(profile,bit,m.output)
                accepted+=1
            corruption[profile]=dict(vm_rejection_and_recovery_cases=accepted,single_bit_errors_tested=len(body)*8,single_bit_errors_missed=missed,paired_example_undetected=reference(paired[:-check_bytes],profile)==int.from_bytes(bytes(paired[-check_bytes:]),'big'))
        result['corruption']=corruption
        # No quiet gap, two maximum echo frames: blocking TX overlaps reception.
        pressure=[]
        req=frame(list(range(16)),'crc16')
        for depth in [1,2,4,8,16,32]:
            m=VM('crc16','serial',events(req)+events(req,len(req)*1740),depth).run(200000)
            assert m.output in [[0x5a,*req[1:]],[0x5a,*req[1:]]*2]
            pressure.append(dict(depth=depth,reply_frames=len(m.output)//len(req),overruns=m.overruns,peak=m.max_queue))
        result['pressure']=pressure
        result['traffic_sweep']=[]
        for n in [0,1,8,16]:
            req=frame(list(range(n)),'crc16');expected=[0x5a,*req[1:]]
            for depth in [2,16,21,32]:
                for gap in [0,1740,10000,40000]:
                    wire=[]
                    for i in range(20):wire+=events(req,i*(len(req)*1740+gap))
                    m=VM('crc16','serial',wire,depth).run(20*(len(req)*1740+gap)+100000)
                    assert m.output==expected*(len(m.output)//len(expected))
                    result['traffic_sweep'].append(dict(length=n,depth=depth,gap=gap,offered_packets=20,
                        replies=len(m.output)//len(expected),overruns=m.overruns,peak_rx=m.max_queue))
        result['payload_capacity']=[]
        for capacity in [0,1,8,15,16]:
            req=frame(list(range(16)),'crc16');m=VM('crc16','serial',events(req),capacity=capacity).run(100000)
            assert bool(m.output)==(capacity==16)
            result['payload_capacity'].append(dict(capacity=capacity,replies=len(m.output)//len(req)))
        result['lowering']={}
        for name,m in result['measurements'].items():
            profile,backend=name.split('_');code,labels,words=program(profile,backend)
            tx_sites=sum(op[0].startswith('TX') for op in code)
            shared=words-7*tx_sites+9
            result['lowering'][name]=dict(inline_words=words,shared_uart_words=shared,
                shared_uart_bytes=shared*3,fits_64=shared<=64,
                initial_program_load_spi_bytes=9+7*shared,
                additional_mechanism='single-level CALL/RET and 6-bit return register; 2 words per TX site, 9-word shared serializer')
        result['host_baseline']=[]
        for profile in PROFILES:
            for n in [0,1,8,16]:
                byte_count=3+n+PROFILES[profile][0]//8
                bursts=(byte_count+3)//4
                spi_bytes=5*byte_count+byte_count+4*bursts
                result['host_baseline'].append(dict(profile=profile,length=n,
                    per_packet_spi_transactions=byte_count+bursts,
                    spi_wire_bytes=spi_bytes,spi_active_us_at_1mhz=spi_bytes*8,
                    earliest_reply_service_us=40+8*min(8,byte_count+4),
                    exclusions='status polls, CPU CRC time, OS scheduling, FIFO retries; analytical lower bound'))
        # CRC update service budgets at independent byte-event intervals. These
        # are compute models, not UART/SPI line-level interoperability claims.
        result['compute']={}
        for profile in PROFILES:
            for backend in (['alu'] if profile=='xor' else ['alu','serial','parallel']):
                code,labels,_=program(profile,backend)
                begin=next(i for i,x in enumerate(code) if x==('FEED','rx'))
                end=next(i for i in range(begin,len(code)) if code[i][0]=='DEC')
                costs=[]
                for byte in range(256):
                    m=VM(profile,backend,[]);m.pc=begin;m.rx=byte;m.crc=PROFILES[profile][2]
                    # Run just this update, with DEC replaced by HALT-equivalent
                    # self-branch sentinel; count steps by single instruction cap.
                    while m.pc!=end:
                        m.run(m.time+1)
                    costs.append(m.time)
                result['compute'][profile+'_'+backend]=dict(update_cycles_min=min(costs),update_cycles_max=max(costs),
                    compute_only_max_bytes_per_second=20000000/max(costs),
                    caveat='Hypothetical instruction timings; excludes transport/control and physical critical path')

        result['result']='PASS'
    finally:
        result['input_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        (out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ['measurements','checks','traffic_sweep','host_baseline']},indent=2))
    for name,m in result['measurements'].items():print(name,m['words'],m['latency_cycles_range'])
if __name__=='__main__':main()
