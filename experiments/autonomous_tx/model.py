"""Private encoded autonomous-TX proposal. No production assembler/RTL changes."""
from collections import deque
from dataclasses import dataclass
from experiments.variable_packet.byte_isa import ByteEngine
from model.engine import Fault, HostError
from tools.assembler import assemble, disassemble
from tools.isa_v2 import SerialWord

TAG=0xE0006A
NAMES=('TX_PUT','TX_RX','TX_IMM','TX_DRAIN')
CAPABILITY=1<<4  # Proposed only; never advertised by production hardware.

def encode(name,arg=0):
    if name not in NAMES or type(arg) is not int or not 0<=arg<=(255 if name=='TX_IMM' else 0):raise ValueError('TX operand')
    return TAG|(NAMES.index(name)<<16)|(arg<<8)

def decode(word):
    if type(word) is not int or not 0<=word<1<<24 or word&0xF000FF!=TAG:raise ValueError('TX escape')
    op=(word>>16)&15;arg=(word>>8)&255
    if op>=len(NAMES) or (op!=2 and arg):raise ValueError('Reserved TX encoding')
    return NAMES[op],arg

def compile_source(source):
    lines=[];patches={};pc=0
    for raw in source.splitlines():
        line=raw.split(';',1)[0].strip()
        if not line:continue
        if line.endswith(':'):lines.append(line);continue
        parts=line.replace(',',' ').split();name=parts[0].upper()
        if name in NAMES:
            if len(parts)!=(2 if name=='TX_IMM' else 1):raise ValueError('TX operand count')
            patches[pc]=encode(name,int(parts[1],0) if len(parts)==2 else 0);line='CLEAR_RX'
        lines.append(line);pc+=1
    words=assemble('\n'.join(lines),isa=2)
    for pc,word in patches.items():words[pc]=word
    return words

def listing(words):
    words=list(words);public=[0xE00000 if w&0xF000FF==TAG else w for w in words]
    lines=disassemble(public,isa=2).splitlines()
    for i,w in enumerate(words):
        if w&0xF000FF==TAG:
            name,arg=decode(w);lines[i]=name+(f' {arg}' if name=='TX_IMM' else '')
    return '\n'.join(lines)+'\n'

@dataclass(frozen=True)
class Config:
    pin:int=1
    owner:str='engine'
    width:int=8
    parity:str='none'
    stop_bits:int=1
    msb:bool=False
    idle:int=1
    bit_ticks:int=174
    gap:int=0
    timeout:int=0
    def __post_init__(self):
        ints={'pin':(0,7),'width':(5,8),'stop_bits':(1,2),'idle':(0,1),'bit_ticks':(4,65535),'gap':(0,65535),'timeout':(0,65535)}
        for key,(a,b) in ints.items():
            v=getattr(self,key)
            if type(v) is not int or not a<=v<=b:raise ValueError('Config '+key)
        if self.owner not in ('host','engine') or self.parity not in ('none','even','odd') or type(self.msb) is not bool:raise ValueError('Config flags')
    def pack(self):
        flags=self.pin|(self.owner=='engine')<<3|int(self.msb)<<4|self.idle<<5|(self.stop_bits-1)<<6
        return bytes([1,flags,self.width,('none','even','odd').index(self.parity)])+b''.join(v.to_bytes(2,'little') for v in [self.bit_ticks,self.gap,self.timeout])
    @classmethod
    def unpack(cls,data):
        if len(data)!=10 or data[0]!=1 or data[1]&128 or data[3]>2:raise ValueError('Config record')
        f=data[1]
        return cls(f&7,'engine' if f&8 else 'host',data[2],('none','even','odd')[data[3]],1+((f>>6)&1),bool(f&16),(f>>5)&1,*[int.from_bytes(data[i:i+2],'little') for i in [4,6,8]])

def levels(value,cfg):
    bits=[(value>>i)&1 for i in (range(cfg.width-1,-1,-1) if cfg.msb else range(cfg.width))]
    parity=[] if cfg.parity=='none' else [(sum(bits)&1)^(cfg.parity=='odd')]
    return [b^(1-cfg.idle) for b in [0,*bits,*parity,*([1]*cfg.stop_bits)]]

class TxEngine(ByteEngine):
    def __init__(self,*,depth=32,enabled=True):
        if type(depth) is not int or not 1<=depth<=32:raise ValueError('TX depth')
        self.depth=depth;self.feature_enabled=enabled
        super().__init__()
    def _abort_tx(self):
        self.tx_queue=deque();self.active_tx=None;self.tx_ready=0;self.tx_level=1;self.tx_wait=None
    def reset(self):
        super().reset();self.tx_config=None;self._abort_tx();self.tx_peak=0;self.tx_frames=[]
    def start(self):
        super().start();self._abort_tx();self.tx_peak=0;self.tx_frames=[]
        if self.tx_config:self.tx_level=self.tx_config.idle
    def stop(self):
        super().stop();self._abort_tx()
    def load_program(self,words):
        words=list(words)
        for w in words:
            if w&0xF000FF==TAG:
                decode(w)
                if not self.feature_enabled:raise HostError('Missing proposed TX capability')
        super().load_program(words)
    def configure_tx(self,config):
        self._stopped()
        if config is not None and (not self.feature_enabled or not isinstance(config,Config)):raise HostError('TX configuration unsupported')
        if config and (self.od_mask&(1<<config.pin) or self.receiver_enabled and config.pin==2):raise HostError('TX pin conflict')
        self.tx_config=config;self._abort_tx()
    def configure_od(self,mask):
        if self.tx_config and mask&(1<<self.tx_config.pin):raise HostError('TX pin must be push-pull')
        super().configure_od(mask)
    def configure_receiver(self,**kwargs):
        if self.tx_config and self.tx_config.pin==2:raise HostError('RX pin reserved')
        super().configure_receiver(**kwargs)
    @property
    def uio_out(self):
        out=super().uio_out
        if self.tx_config and self.running and not self.needs_reset:
            out=(out&~(1<<self.tx_config.pin))|(self.tx_level<<self.tx_config.pin)
        return out
    @property
    def uio_oe(self):
        oe=super().uio_oe
        if self.tx_config and self.running and not self.needs_reset:oe|=1<<self.tx_config.pin
        return oe
    def write_tx_burst(self,values):
        if self.tx_config:
            values=tuple(values)
            if self.needs_reset or not self.running or self.tx_config.owner!='host':raise HostError('Autonomous TX producer ownership')
            if not 1<=len(values)<=4 or any(type(v) is not int or not 0<=v<256 for v in values):raise HostError('TX burst')
            if len(self.tx_queue)+len(values)>self.depth:raise HostError('TX full')
            self.tx_queue.extend(values);self.tx_peak=max(self.tx_peak,len(self.tx_queue));return
        super().write_tx_burst(values)
    def _advance_tx(self,cycle):
        cfg=self.tx_config
        if not cfg or not self.running:return
        if self.active_tx and cycle>=self.active_tx[0]+len(self.active_tx[2])*cfg.bit_ticks:
            self.tx_ready=self.active_tx[0]+len(self.active_tx[2])*cfg.bit_ticks+cfg.gap;self.active_tx=None
        if not self.active_tx and self.tx_queue and cycle>=self.tx_ready:
            value=self.tx_queue.popleft();self.active_tx=(cycle,value,levels(value,cfg));self.tx_frames.append((cycle,value))
        self.tx_level=self.active_tx[2][(cycle-self.active_tx[0])//cfg.bit_ticks] if self.active_tx else cfg.idle
    def _wait_tx(self,ready):
        if ready:self.tx_wait=None;return True
        count=self.tx_config.timeout
        if count:
            if self.tx_wait is None:self.tx_wait=count
            self.tx_wait-=1
            if not self.tx_wait:self._fail(Fault.TX_TIMEOUT)
        return False
    def _execute(self,word,pins):
        cfg=self.tx_config
        if word&0xF000FF==TAG:
            try:name,arg=decode(word)
            except ValueError:self._fail(Fault.ILLEGAL_INSTRUCTION);return False
            if not self.feature_enabled or not cfg or cfg.owner!='engine':self._fail(Fault.ILLEGAL_INSTRUCTION);return False
            ready=not self.tx_queue and not self.active_tx if name=='TX_DRAIN' else len(self.tx_queue)<self.depth
            if not self._wait_tx(ready):return False
            if name!='TX_DRAIN':
                self.tx_queue.append(arg if name=='TX_IMM' else self.rx_shift if name=='TX_RX' else self.tx_shift)
                self.tx_peak=max(self.tx_peak,len(self.tx_queue))
            self.pc+=1;return True
        if cfg:
            op=word>>20;operand=word&0xFFFFF;conflict=False
            if op in (1,2):conflict=bool((operand>>8)&(1<<cfg.pin))
            elif op==9:conflict=(operand&7)==cfg.pin
            elif op==14 and operand&1:
                try:settings=SerialWord.decode(operand);conflict=cfg.pin in (settings.clock,settings.tx)
                except ValueError:pass
            # A configured autonomous queue never shares legacy FIFO producer/consumer semantics.
            if op==8:conflict=True
            if conflict:self._fail(Fault.ILLEGAL_INSTRUCTION);return False
        return super()._execute(word,pins)
    def tick(self,pins=0,**events):
        if not (events.get('reset') or events.get('stop') or events.get('ena',True)==False or self.needs_reset):self._advance_tx(self.cycle+1)
        return super().tick(pins,**events)
