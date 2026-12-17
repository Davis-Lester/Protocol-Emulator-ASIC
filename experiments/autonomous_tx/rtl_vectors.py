"""Actual host-command and per-edge model vectors for autonomous TX RTL."""
from pathlib import Path
import copy,itertools
from experiments.autonomous_tx.model import TxEngine,Config,compile_source,TAG,encode
from experiments.duplex.study import Decoder
from experiments.variable_packet.study import frame
from tools.assembler import assemble

class Reference(TxEngine):
    def write_tx(self,value):
        if isinstance(value,tuple):return self.write_tx_burst(value)
        return super().write_tx(value)

class Vectors:
    def __init__(self,path):
        self.file=path.open('w');self.rows=0;self.cases=[];self.e=Reference();self.stage=[];self.selected=False;self.collect=None
    def tick(self,pin=4,op=None,size=0,data=0,*,reset=False,response=0,action=None,host=None):
        e=self.e;e.tick(pin,reset=reset,stop=op==1,tx_write=host)
        if action:action()
        if reset:self.stage=[];self.selected=False
        flags=len(e.receiver.fifo)|(e.receiver_enabled<<2)|(e.receiver.framing_error<<3)|(e.receiver.overrun<<4)|(e.engine_owns_rx<<5)
        vals=[int(reset),pin,int(op is not None),op or 0,size,data,response,e.uio_out,e.uio_oe,e.running,e.trap_code or int(e.fault),e.pc,e.rx_shift,e.tx_shift,flags,len(e.tx_queue),int(e.active_tx is not None),e.tx_wait or 0]
        self.file.write(' '.join(f'{int(v):x}' for v in vals)+'\n');self.rows+=1
        if self.collect:self.collect.step(e.cycle,(e.uio_out>>1)&1 if e.uio_oe&2 else 1)
    def cmd(self,op,size=0,data=0,action=None,response=0,host=None):self.tick(op=op,size=size,data=data,action=action,response=response,host=host)
    def idle(self,n):
        for _ in range(n):self.tick()
    def configure(self,cfg):
        b=cfg.pack();self.cmd(0x13,4,int.from_bytes(b[:4],'big'));self.cmd(0x14,4,int.from_bytes(b[4:8],'big'))
        self.cmd(0x15,2,int.from_bytes(b[8:],'big'),action=lambda:self.e.configure_tx(cfg))
    def setup(self,words,cfg=None,rx=False,enabled=True):
        self.collect=None;self.e=Reference(enabled=enabled);e=self.e;self.tick(reset=True)
        self.cmd(0x0c,response=(0x0002011f00000000 if enabled else 0x0002010f00000000))
        self.cmd(0x0d,4,10<<16|64,action=lambda:e.configure_serial(10,64))
        self.cmd(2,1,len(words),action=lambda:e.begin_load(len(words)))
        for w in words:self.cmd(3,3,w,action=lambda w=w:e.write_word(w))
        self.cmd(4,action=e.commit_load)
        if rx:
            self.cmd(0x11,1,1,action=lambda:setattr(e,'engine_owns_rx',True))
            self.cmd(0x0e,3,0xaef5,action=lambda:e.configure_receiver(engine_owner=True))
        if cfg:self.configure(cfg)
        self.cmd(6,action=e.start);return e
    def packet(self,name,lengths,groups=None):
        source=Path(__file__).with_name('crc16_reply.asm').read_text();words=compile_source(source)
        start=self.rows;e=self.setup(words,Config(),rx=True);self.collect=Decoder();expected=[];self.idle(20)
        if groups is None:
            groups=[(frame([(k*29+j*73)&255 for j in range(n)],'crc16'),-1,0,True) for k,n in enumerate(lengths)]
        for req,bad,gap,valid in groups:
            for j,b in enumerate(req):
                for bit in [0,*((b>>i)&1 for i in range(8)),int(j!=bad)]:
                    for _ in range(174):self.tick(bit<<2)
            if valid:expected.extend([0x5a,*req[1:]])
            self.idle(gap)
        self.idle(45000);assert self.collect.bytes==expected,(name,self.collect.bytes[:8],expected[:8]);assert not e.fault
        self.cases.append({'name':name,'cycles':self.rows-start,'reply_bytes':len(expected)});self.collect=None

def vectors(path):
    v=Vectors(path)
    try:
        for op in range(16):
            for arg in range(256):
                e=v.setup([TAG|op<<16|arg<<8,0],Config(bit_ticks=4));v.idle(4)
        v.cases.append({'name':'4096_encoded_operand_patterns','cycles':v.rows})
        for width,parity,stop,msb,idle in itertools.product(range(5,9),['none','even','odd'],[1,2],[False,True],[0,1]):
            v.setup([encode('TX_IMM',0x96),encode('TX_DRAIN'),0],Config(width=width,parity=parity,stop_bits=stop,msb=msb,idle=idle,bit_ticks=4));v.idle(56)
        v.cases.append({'name':'96_framing_configurations'})
        # Small-depth behavior is driven at the real depth 32, including timeout/full replacement.
        for timeout in [0,1,2]:
            e=v.setup([encode('TX_IMM',i) for i in range(34)]+[encode('TX_DRAIN'),0],Config(bit_ticks=4,timeout=timeout));v.idle(1500)
        for when in [1,2,7,18,37,41,42,100]:
            for action in ['stop','reset','halt','fault']:
                kernel=[encode('TX_IMM',0x96),0x3000ff,0];e=v.setup(kernel,Config(bit_ticks=4));v.idle(when)
                if action=='stop':v.cmd(1)
                elif action=='reset':v.tick(reset=True)
                else:
                    # Load a kernel that reaches HALT/TRAP at the selected frame phase.
                    e=v.setup([encode('TX_IMM',0x96),0x300000+when,0 if action=='halt' else 0xf00001],Config(bit_ticks=4));v.idle(when+4)
                v.idle(5)
        for word in [0x100202,0x200202,0x900001,0x800000,0xe2c711,0xe04711]:
            v.setup([word,0],Config(bit_ticks=4));v.idle(6)
        e=v.setup([encode('TX_IMM',1),0],enabled=False);v.idle(4)
        v.cmd(0x13,4,0x01290800,response=1<<56)
        # Host mode uses independent admission before instruction execution.
        e=v.setup([0x500000],Config(owner='host',bit_ticks=4))
        for i in range(10):
            v.cmd(7,1,i,host=(i,));v.idle(2)
        v.idle(500);v.cmd(1)
        v.cmd(0x13,4,0x01290800);v.cmd(0x15,2,0,response=3<<56) # missing timing chunk
        v.cmd(0x14,4,0x04000000);v.cmd(0x15,2,0,action=lambda:e.configure_tx(Config(bit_ticks=4)))
        v.cmd(0x16,action=lambda:e.configure_tx(None))
        # Invalid staged values cannot replace the committed configuration.
        v.cmd(0x13,4,0x01290400);v.cmd(0x14,4,0x04000000);v.cmd(0x15,2,0,response=4<<56)
        v.cases.append({'name':'ownership_backpressure_lifecycle_staging'})
        for n in range(17):v.packet('length_'+str(n),[n]);print('generated encoded packet length',n,flush=True)
        v.packet('stream_32_max',[16]*32)
        good=frame([0x12,0xa5,255],'crc16')
        for i in [-1,-2]:
            bad=good.copy();bad[i]^=1;v.packet('bad_crc_'+str(i),[],[(bad,-1,8000,False),(good,-1,0,True)])
        for i in range(8):v.packet('bad_stop_'+str(i),[],[(good,i,8000,False),(good,-1,0,True)])
        for i in range(1,8):v.packet('truncation_'+str(i),[],[(good[:i],-1,8000,False),(good,-1,0,True)])
        return {'cycles':v.rows,'cases':v.cases}
    finally:v.file.close()
