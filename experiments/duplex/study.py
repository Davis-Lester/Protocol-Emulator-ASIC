"""Software-only full-duplex study using the production 59-word cycle model."""
from collections import deque
from dataclasses import replace
from pathlib import Path
import argparse, binascii, hashlib, json, platform, subprocess, sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from experiments.variable_packet.byte_isa import ByteEngine, compile_source, encode
from experiments.serial_rx.study import TimedReceiver
from experiments.variable_packet.study import frame

TICKS=174
CHAR=10*TICKS

class SizedReceiver(TimedReceiver):
    """Study-only capacity variation; all sampling/edge semantics retained."""
    def __init__(self, depth=2):
        if depth<1:raise ValueError('depth')
        self.depth=depth
        super().__init__()
    def step(self,cycle,pin,*,pop=False,enable=True,reset=False):
        if not enable or reset:self.reset();return None
        result=self.fifo.popleft() if pop and self.fifo else None
        bit=int(pin==self.idle)
        if self.state=='idle':
            if bit:self.state='start'
        elif self.state=='start':
            if not bit:self.state='qualify';self.due=cycle+self.bit_ticks//2
        elif cycle==self.due:
            if self.state=='qualify':
                if bit:self.state='start'
                else:self.state='data';self.word=self.index=0
            elif self.state=='data':
                self.word|=bit<<self.index;self.index+=1
                if self.index==self.width:self.state='stop'
            elif not bit:self.framing_error=True;self.state='idle'
            else:
                if len(self.fifo)==self.depth:self.overrun=True
                else:self.fifo.append(self.word)
                self.state='start'
            self.due+=self.bit_ticks
        return result

class QueuedTX:
    """Hypothetical TX byte snapshots; depth excludes active shift register."""
    def __init__(self,depth,gap=0):
        if depth<1 or gap<0:raise ValueError('TX configuration')
        self.depth=depth;self.gap=gap;self.queue=deque();self.active=None
        self.ready=0;self.peak=0;self.frames=[]
    def offer(self,value):
        if len(self.queue)>=self.depth:return False
        self.queue.append(value);self.peak=max(self.peak,len(self.queue));return True
    def step(self,cycle):
        if self.active is not None and cycle>=self.active[0]+CHAR:
            self.ready=self.active[0]+CHAR+self.gap;self.active=None
        if self.active is None and self.queue and cycle>=self.ready:
            self.active=(cycle,self.queue.popleft());self.frames.append(self.active)
        if self.active is None:return 1
        start,value=self.active;slot=(cycle-start)//TICKS
        return 0 if slot==0 else 1 if slot==9 else (value>>(slot-1))&1
    @property
    def pending(self):return bool(self.queue) or self.active is not None

class DuplexEngine(ByteEngine):
    def __init__(self,depth,uart_pc,tx_depth=0,tx_gap=0):
        self.rx_depth=depth;self.uart_pc=uart_pc;self.async_tx=QueuedTX(tx_depth,tx_gap) if tx_depth else None
        super().__init__()
    def _execute(self,word,pins):
        if self.async_tx is not None and word==encode('CALL',self.uart_pc):
            # A proposed one-word enqueue replaces CALL uart; no production encoding.
            if not self.async_tx.offer(self.tx_shift):return False
            self.pc+=1;return True
        return super()._execute(word,pins)
    def tick(self,pins=0,**events):
        level=self.async_tx.step(self.cycle+1) if self.async_tx else None
        row=super().tick(pins,**events)
        if self.async_tx:row=replace(row,uio_out=(row.uio_out&~2)|(level<<1))
        return row

class Decoder:
    """Independent 8N1 stop-center sampling of observed TX pins."""
    def __init__(self):self.due=None;self.slot=0;self.value=0;self.bytes=[];self.starts=[]
    def step(self,cycle,level):
        if self.due is None and not level:self.due=cycle+TICKS//2;self.slot=0;self.value=0;self.starts.append(cycle)
        if cycle!=self.due:return
        if self.slot==0:assert level==0,'TX start'
        elif self.slot==9:
            assert level==1,'TX stop';self.bytes.append(self.value);self.due=None;return
        else:self.value|=level<<(self.slot-1)
        self.slot+=1;self.due+=TICKS

SOURCE=ROOT/'experiments/variable_packet/crc16_reply.asm'
WORDS,LABELS=compile_source(SOURCE.read_text())

def trial(lengths,*,depth=2,tx_depth=0,gap=0,bit_ticks=174,tx_gap=0,phase=20,stock=False):
    e=ByteEngine() if stock else DuplexEngine(depth,LABELS['uart'],tx_depth,tx_gap)
    e.load_program(WORDS);e.configure_receiver(engine_owner=True)
    if not stock:e.receiver=SizedReceiver(depth)
    e.start();decoder=Decoder();wire=bytearray([1]*phase);requests=[];ends=[]
    for index,n in enumerate(lengths):
        payload=[(index*29+k*73)&255 for k in range(n)]
        request=frame(payload,'crc16');requests.append([0x5a,*request[1:]])
        for value in request:
            for level in [0,*((value>>b)&1 for b in range(8)),1]:wire.extend([level]*bit_ticks)
        ends.append(len(wire));wire.extend([1]*gap)
    last_input=ends[-1];wire.extend([1]*((len(lengths)+2)*21*(CHAR+12)+4000))
    peak=discard=overrun_edges=0;prior_overrun=False;end_cycle=0
    for cycle,level in enumerate(wire,1):
        row=e.tick(level<<2);assert not e.fault
        decoder.step(cycle,(row.uio_out>>1)&1 if row.uio_oe&2 else 1)
        peak=max(peak,len(e.receiver.fifo))
        overrun_edges+=int(e.receiver.overrun and not prior_overrun);prior_overrun=e.receiver.overrun
        if row.retired and row.pc_before==LABELS['recover']:discard+=1
        pending=tx_depth and e.async_tx.pending
        if cycle>len(wire)-4000 or (cycle>last_input+4000 and not pending and e.pc==LABELS['seek'] and not e.receiver.fifo and decoder.due is None):
            end_cycle=cycle;break
    # Check each output packet's length and CRC against an independent library.
    data=decoder.bytes;packets=[];offset=0
    while offset<len(data):
        assert data[offset]==0x5a and len(data)-offset>=5,('partial/bad reply',data[offset:])
        size=data[offset+2]+5;reply=data[offset:offset+size];assert len(reply)==size
        assert int.from_bytes(bytes(reply[-2:]),'big')==binascii.crc_hqx(bytes(reply[1:-2]),0xffff)
        packets.append(reply);offset+=size
    cursor=0
    for reply in packets:
        while cursor<len(requests) and requests[cursor]!=reply:cursor+=1
        assert cursor<len(requests),'unexpected reply';cursor+=1
    all_ok=packets==requests
    latencies=[]
    if all_ok:
        offset=0
        for request,end in zip(requests,ends):latencies.append(decoder.starts[offset]-end);offset+=len(request)
    return dict(requests=len(lengths),replies=len(packets),lost=len(lengths)-len(packets),all_replies_exact=all_ok,
        rx_depth=depth,tx_depth=tx_depth,rx_peak=peak,tx_peak=e.async_tx.peak if tx_depth else 0,
        overrun_episodes=overrun_edges,recovery_discards=discard,cycles=end_cycle,
        input_span_cycles=last_input-phase,completed_payload_bytes=sum(len(p)-5 for p in packets),
        first_reply_latency_from_request_end_cycles=latencies,
        last_reply_stop_end_cycle=decoder.starts[-1]+CHAR if decoder.starts else None,
        host_operations_during_execution=0,reply_bytes=len(data),
        output_sha256=hashlib.sha256(bytes(data)).hexdigest())

def study():
    result={'model_only':True,'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        'python':sys.version,'platform':platform.platform(),'program_words':len(WORDS),
        'proposed_enqueue_program_words':LABELS['uart'],'rows':{},'calibration':{}}
    # Pin/cycle calibration: custom depth=2 must reproduce the actual engine.
    for n in [0,16]:
        actual=trial([n],stock=True);copy=trial([n]);assert actual==copy
        assert actual['all_replies_exact'];result['calibration'][str(n)]=actual
    workloads={'empty':[0]*8,'medium':[8]*8,'maximum':[16]*8,'alternating':[16,0]*4}
    for name,lengths in workloads.items():
        for depth,tx in [(2,0),(8,0),(24,0),(64,0),(2,1),(8,4),(24,16),(24,32)]:
            key=f'{name}_rx{depth}_tx{tx}';result['rows'][key]=trial(lengths,depth=depth,tx_depth=tx)
            print(key,result['rows'][key]['replies'],'/',len(lengths),flush=True)
    # Host-paced comparison, baud/phase and implementation-gap sensitivity.
    for n in [0,16]:
        result['rows'][f'paced_{n}']=trial([n]*4,gap=(n+5)*(CHAR+12)+200)
        assert result['rows'][f'paced_{n}']['all_replies_exact']
    for ticks in [168,181]:result['rows'][f'baud_{ticks}']=trial([16]*8,depth=24,tx_depth=32,bit_ticks=ticks)
    for phase in [21,107]:result['rows'][f'phase_{phase}']=trial([16]*8,depth=24,tx_depth=32,phase=phase)
    result['rows']['tx_gap_8']=trial([16]*8,depth=24,tx_depth=32,tx_gap=8)
    # Offload removes the shared serializer; remaining parser stays on one context.
    assert len(WORDS)==59 and LABELS['uart']==50
    for name in workloads:assert result['rows'][name+'_rx24_tx32']['all_replies_exact']
    result['result']='PASS';result['source_sha256']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),SOURCE,ROOT/'experiments/variable_packet/byte_isa.py',ROOT/'experiments/serial_rx/autonomous.py',ROOT/'experiments/serial_rx/packet_assessment.py',ROOT/'experiments/serial_rx/study.py',ROOT/'model/engine.py']}
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,default=ROOT/'runs/duplex/results.json');args=parser.parse_args()
    record=study();args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(record,indent=2)+'\n')
