"""Private software-only encodings; no production capability or opcode change."""
from collections import deque
from dataclasses import dataclass
from experiments.autonomous_tx.model import TxEngine, compile_source as legacy_compile, listing as legacy_listing
from experiments.programmable_serial.engine import SerialEngine
from tools.isa_v2 import SerialWord
from model.engine import Fault, HostError

CAPABILITY_PROPOSAL=1<<5
TAG=0xE0007A
BR_TAG=0xE0008A
NAMES=('XFER_PUT','XFER_RX','XFER_IMM','XFER_POP','XFER_COUNT','XFER_DRAIN','EVENT_WAIT','EVENT_ACK','EVENT_TIMEOUT')
RX_READY,TX_SPACE,IDLE,TIMEOUT,ERROR,UART_RX=1,2,4,8,16,32

def encode(name,arg=0,target=0):
    if type(arg) is not int or type(target) is not int:raise ValueError('integer operands')
    if name=='BR_EVENT':
        if not 1<=arg<=63 or not 0<=target<64:raise ValueError('branch fields')
        return BR_TAG|(arg<<14)|(target<<8)
    if name not in NAMES or target:raise ValueError('operation')
    limit=255 if name in ('XFER_IMM','EVENT_TIMEOUT') else 3 if name=='XFER_COUNT' else 63 if name=='EVENT_WAIT' else 24 if name=='EVENT_ACK' else 0
    if not 0<=arg<=limit or (name=='EVENT_WAIT' and not arg) or (name=='EVENT_ACK' and arg&~24):raise ValueError('reserved operand')
    return TAG|(NAMES.index(name)<<16)|(arg<<8)

def decode(word):
    if type(word) is not int or not 0<=word<=0xffffff:raise ValueError('word')
    tag=word&0xf000ff
    if tag==BR_TAG:
        arg=(word>>14)&63;target=(word>>8)&63;name='BR_EVENT'
    elif tag==TAG:
        op=(word>>16)&15
        if op>=len(NAMES):raise ValueError('reserved operation')
        name=NAMES[op];arg=(word>>8)&255;target=0
    else:raise ValueError('tag')
    if encode(name,arg,target)!=word:raise ValueError('noncanonical encoding')
    return name,arg,target

def compile_source(source):
    lines=[];patches={};labels={};pc=0
    for raw in source.splitlines():
        line=raw.split(';',1)[0].strip()
        if not line:continue
        if line.endswith(':'):
            label=line[:-1]
            if label in labels:raise ValueError('duplicate label')
            labels[label]=pc;lines.append(line);continue
        fields=line.replace(',',' ').split();name=fields[0].upper()
        if name in NAMES or name=='BR_EVENT':
            need=3 if name=='BR_EVENT' else 2 if name in ('XFER_IMM','XFER_COUNT','EVENT_WAIT','EVENT_ACK','EVENT_TIMEOUT') else 1
            if len(fields)!=need:raise ValueError('operand count')
            patches[pc]=fields;line='CLEAR_RX'
        lines.append(line);pc+=1
    words=legacy_compile('\n'.join(lines))
    for pc,fields in patches.items():
        name=fields[0].upper();arg=int(fields[1],0) if len(fields)>1 else 0
        target=labels[fields[2]] if len(fields)>2 and fields[2] in labels else int(fields[2],0) if len(fields)>2 else 0
        words[pc]=encode(name,arg,target)
    return words

def listing(words):
    words=list(words);lines=legacy_listing([0xE00000 if w&0xf000ff in (TAG,BR_TAG) else w for w in words]).splitlines()
    for i,w in enumerate(words):
        if w&0xf000ff in (TAG,BR_TAG):
            n,a,t=decode(w);lines[i]=n+(f' {a}, {t}' if n=='BR_EVENT' else f' {a}' if n in ('XFER_IMM','XFER_COUNT','EVENT_WAIT','EVENT_ACK','EVENT_TIMEOUT') else '')
    return '\n'.join(lines)+'\n'

@dataclass(frozen=True)
class Profile:
    clock:int=3
    tx:int=4
    rx:int=5
    cs:int=6
    half_period:int=10
    mode:int=0
    msb:bool=True
    owner:str='engine'
    timeout:int=0
    def __post_init__(self):
        pins=(self.clock,self.tx,self.rx,self.cs)
        if any(type(p) is not int or not 0<=p<8 for p in pins) or len(set(pins))!=4:raise ValueError('pins')
        if type(self.half_period) is not int or not 3<=self.half_period<=65535:raise ValueError('period')
        if type(self.mode) is not int or not 0<=self.mode<4 or type(self.msb) is not bool:raise ValueError('mode')
        if self.owner not in ('host','engine') or type(self.timeout) is not int or not 0<=self.timeout<=65535:raise ValueError('ownership/timeout')
    def pack(self):
        return bytes([1,self.clock|(self.tx<<3),self.rx|(self.cs<<3),self.mode|(self.msb<<2)|((self.owner=='engine')<<3)])+self.half_period.to_bytes(2,'little')+self.timeout.to_bytes(2,'little')+bytes([8,8])
    @classmethod
    def unpack(cls,data):
        data=bytes(data)
        if len(data)!=10 or data[0]!=1 or data[1]&0xc0 or data[2]&0xc0 or data[3]&0xf0 or data[8:]!=bytes([8,8]):raise ValueError('profile record')
        p=cls(data[1]&7,data[1]>>3,data[2]&7,data[2]>>3,int.from_bytes(data[4:6],'little'),data[3]&3,bool(data[3]&4),'engine' if data[3]&8 else 'host',int.from_bytes(data[6:8],'little'))
        if p.pack()!=data:raise ValueError('canonical profile')
        return p
    @property
    def mask(self):return sum(1<<p for p in (self.clock,self.tx,self.rx,self.cs))

class QueuedEngine(TxEngine):
    """CPU plus independent clocked byte engine, counted TX/RX depth eight.
    Worker advances before CPU on each edge. RX slots are reserved before
    wire admission. Only the standalone pin-model worker samples input.
    """
    def _cancel(self):
        self.pending=deque();self.completed=deque();self.worker=None
        self.wait_age=0;self.sticky=0;self.last_timeout=None;self.last_ok=False
    def reset(self):
        super().reset();self.profile=None;self.wait_limit=0;self._cancel()
    def start(self):
        super().start();self._cancel();self.wait_limit=self.profile.timeout if self.profile else 0
    def stop(self):
        super().stop();self._cancel()
    def configure(self,profile):
        self._stopped()
        if profile is not None and not isinstance(profile,Profile):raise HostError('profile')
        if profile:
            if self.od_mask&profile.mask or self.tx_config and profile.mask&(1<<self.tx_config.pin) or self.receiver_enabled and profile.mask&4:raise HostError('pin owner conflict')
        self.profile=profile;self._cancel()
    def configure_tx(self,cfg):
        if cfg and self.profile and self.profile.mask&(1<<cfg.pin):raise HostError('pin owner conflict')
        super().configure_tx(cfg)
    def configure_receiver(self,**kwargs):
        if self.profile and self.profile.mask&4:raise HostError('pin owner conflict')
        super().configure_receiver(**kwargs)
    def configure_od(self,mask):
        if self.profile and mask&self.profile.mask:raise HostError('pin owner conflict')
        super().configure_od(mask)
    def _owner(self,who):
        if not self.profile or self.profile.owner!=who:raise HostError('queue ownership')
    def host_put(self,values):
        self._owner('host');values=tuple(values)
        if not self.running or not 1<=len(values)<=4 or any(type(v) is not int or not 0<=v<=255 for v in values) or len(self.pending)+len(values)>8:raise HostError('atomic admission')
        self.pending.extend(values)
    def host_pop(self,count):
        self._owner('host')
        if not self.running or type(count) is not int or not 1<=count<=4 or len(self.completed)<count:raise HostError('atomic pop')
        return bytes(self.completed.popleft() for _ in range(count))
    def counts(self):return (len(self.pending),len(self.completed),8-len(self.pending),int(self.worker is not None))
    def events(self):
        if not self.running or self.needs_reset:return 0
        levels=(RX_READY if self.completed else 0)|(TX_SPACE if self.profile and len(self.pending)<8 else 0)|(IDLE if self.profile and not self.pending and self.worker is None else 0)
        return levels|self.sticky|(UART_RX if self.receiver.fifo else 0)|(ERROR if self.receiver.overrun or self.receiver.framing_error else 0)
    @property
    def uio_out(self):
        value=super().uio_out
        if self.profile and self.running and not self.needs_reset:
            p=self.profile;mask=(1<<p.clock)|(1<<p.tx)|(1<<p.cs)
            wire=self.worker.out if self.worker else int(bool(p.mode&2))<<p.clock
            value=(value&~mask)|(wire&((1<<p.clock)|(1<<p.tx)))|(0 if self.worker else 1<<p.cs)
        return value
    @property
    def uio_oe(self):
        value=super().uio_oe
        if self.profile and self.running and not self.needs_reset:
            p=self.profile;value|=(1<<p.clock)|(1<<p.tx)|(1<<p.cs);value&=~(1<<p.rx)
        return value
    def _advance_worker(self,pins):
        if self.worker:
            row=self.worker.tick(pins)
            if row.retired and row.pc_before==0:
                assert len(self.completed)<8
                self.completed.append(self.worker.rx_shift);self.worker=None
        # Launch only on an edge after completion: explicit one-edge interbyte gap.
        elif self.pending and len(self.completed)<8:
            p=self.profile;spec=SerialWord(clock=p.clock,tx=p.tx,rx=p.rx,bits=8,msb=p.msb,cpol=bool(p.mode&2),cpha=bool(p.mode&1),from_latch=True,capture_only=True)
            self.worker=SerialEngine(p.half_period,65535);self.worker.load_program([spec.encode(),0]);self.worker.start();self.worker.tx_shift=self.pending.popleft()
            # Admit at launch edge, giving CPHA=0 first-bit setup and idle SCK.
            self.worker.tick(pins)
    def _await(self,ready,reason):
        if ready:self.wait_age=0;self.last_ok=True;return True
        self.wait_age=min(self.wait_age+1,65535)
        if self.wait_limit and self.wait_age>=self.wait_limit:
            self.sticky|=TIMEOUT;self.last_timeout=reason;self.last_ok=False;self.wait_age=0;self.pc+=1;return None
        return False
    def _execute(self,word,pins):
        if word&0xf000ff in (TAG,BR_TAG):
            try:n,a,target=decode(word)
            except ValueError:self._fail(Fault.ILLEGAL_INSTRUCTION);return False
            if n=='BR_EVENT':
                if target>=self.word_count:self._fail(Fault.PC_RANGE);return False
                self.pc=target if self.events()&a else self.pc+1;return True
            if n=='EVENT_TIMEOUT':self.wait_limit=a;self.wait_age=0
            elif n=='EVENT_ACK':
                self.sticky=(self.sticky&~a)|self.edge_raised
                if a&TIMEOUT:self.last_timeout=None
            elif n=='EVENT_WAIT':
                ok=self._await(bool(self.events()&a),'event')
                if ok is not True:return ok is None
            else:
                if not self.profile or self.profile.owner!='engine':self._fail(Fault.ILLEGAL_INSTRUCTION);return False
                if n=='XFER_COUNT':self.rx_shift=self.counts()[a]
                else:
                    ready=bool(self.completed) if n=='XFER_POP' else not self.pending and self.worker is None if n=='XFER_DRAIN' else len(self.pending)<8
                    ok=self._await(ready,'pop' if n=='XFER_POP' else 'drain' if n=='XFER_DRAIN' else 'admission')
                    if ok is not True:return ok is None
                    if n=='XFER_POP':self.rx_shift=self.completed.popleft()
                    elif n!='XFER_DRAIN':self.pending.append(a if n=='XFER_IMM' else self.rx_shift if n=='XFER_RX' else self.tx_shift)
            self.pc+=1;return True
        if self.profile:
            op=word>>20;operand=word&0xfffff;mask=self.profile.mask
            if (op in (1,2) and (operand>>8)&mask) or (op==9 and mask&(1<<(operand&7))) or (op==14 and operand&1):
                self._fail(Fault.ILLEGAL_INSTRUCTION);return False
        return super()._execute(word,pins)
    def tick(self,pins=0,*,raised=0,**kwargs):
        if raised&~24:raise ValueError('sticky events')
        self.edge_raised=raised
        if self.running and not self.needs_reset and not kwargs.get('reset') and not kwargs.get('stop') and kwargs.get('ena',True):
            self.sticky|=raised
            if self.profile:self._advance_worker(pins)
        return super().tick(pins,**kwargs)
