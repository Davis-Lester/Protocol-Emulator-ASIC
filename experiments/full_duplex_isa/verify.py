"""Independent clock-edge SPI peer and encoded execution measurements."""
from experiments.full_duplex_isa.model import *
from experiments.autonomous_tx.model import Config

class Peer:
    def __init__(self,p,responses):
        self.p=p;self.responses=responses;self.index=0;self.bit=0;self.level=0
        self.prev_cs=1;self.prev_clock=bool(p.mode&2);self.received=[];self.acc=0
    def launch(self):
        value=self.responses[self.index%len(self.responses)]
        self.level=(value>>(7-self.bit if self.p.msb else self.bit))&1
    def observe(self,row):
        p=self.p;cs=(row.uio_out>>p.cs)&1;clock=(row.uio_out>>p.clock)&1
        if self.prev_cs and not cs:
            self.bit=0;self.acc=0
            if not p.mode&1:self.launch()
        if not cs and clock!=self.prev_clock:
            leading=clock!=bool(p.mode&2)
            if leading!=bool(p.mode&1):
                value=(row.uio_out>>p.tx)&1
                self.acc=(self.acc<<1)|value if p.msb else self.acc|(value<<self.bit)
                self.bit+=1
            elif self.bit<8:self.launch()
        if not self.prev_cs and cs:
            assert self.bit==8,('short SPI frame',self.bit)
            self.received.append(self.acc);self.index+=1
        self.prev_cs=cs;self.prev_clock=clock

SPI_BRIDGE='''EVENT_TIMEOUT 0
LOOP 8
submit:
XFER_IMM 165
DJNZ submit
LOOP 8
receive:
EVENT_WAIT 9
BR_EVENT 8, fail
XFER_POP
TX_RX
DJNZ receive
XFER_DRAIN
TX_DRAIN
HALT
fail:
TRAP 1
'''
UART_RELAY='''EVENT_WAIT 48
BR_EVENT 16, fail
GET_TIMED_RX 0
TX_RX
JMP 0
fail:
TRAP 2
'''
COUNTED='''LOOP 8
submit:
XFER_IMM 150
DJNZ submit
read:
EVENT_WAIT 9
BR_EVENT 8, fail
XFER_POP
XFER_COUNT 1
BRRX 0, check
JMP read
check:
BR_EVENT 4, done
JMP read
done:
HALT
fail:
TRAP 3
'''

class UARTPeer:
    def __init__(self,ticks):
        self.ticks=ticks;self.due=None;self.slot=0;self.value=0;self.bytes=[]
    def observe(self,cycle,level):
        if self.due is None and level==0:
            self.due=cycle+self.ticks//2;self.slot=0;self.value=0
        if cycle!=self.due:return
        if self.slot==0:assert level==0
        elif self.slot==9:
            assert level==1,'bad UART stop';self.bytes.append(self.value);self.due=None;return
        else:self.value|=level<<(self.slot-1)
        self.slot+=1;self.due+=self.ticks

def spi_episode(mode=0,msb=True,half_period=10,mutate_receive=False):
    e=QueuedEngine();p=Profile(mode=mode,msb=msb,half_period=half_period)
    e.configure(p);e.configure_tx(Config(pin=1,bit_ticks=4));e.load_program(compile_source(SPI_BRIDGE));e.start()
    responses=[0x96,0x3c,0xa5,0,255,0x81,0x55,0xaa];peer=Peer(p,responses);values=[];retired=0
    uart=UARTPeer(4)
    for _ in range(12000):
        row=e.tick(peer.level<<p.rx);peer.observe(row);uart.observe(e.cycle,(row.uio_out>>1)&1 if row.uio_oe&2 else 1);retired+=row.retired
        if row.retired and row.word==encode('XFER_POP'):
            if mutate_receive and not values:e.rx_shift^=1
            values.append(e.rx_shift)
        if not e.running:break
    assert not e.running and not e.fault and values==responses and peer.received==[165]*8 and uart.bytes==responses,('SPI/UART oracle',mode,msb,values,peer.received,e.fault)
    assert e.counts()==(0,0,8,0) and e.uio_oe==0
    return dict(mode=mode,msb=msb,half_period=half_period,cycles=e.cycle,retired=retired,received=values,wire_tx=peer.received)

def crc_spi_episode():
    from pathlib import Path
    from experiments.variable_packet.study import frame
    root=Path(__file__).resolve().parents[2]
    original=(root/'experiments/autonomous_tx/crc16_reply.asm').read_text()
    words=compile_source('\n'.join('XFER_IMM '+str(i) for i in range(8))+'\n'+original)
    e=QueuedEngine();p=Profile();e.configure(p);e.configure_receiver(engine_owner=True);e.configure_tx(Config());e.load_program(words);e.start()
    peer=Peer(p,[0x96,0x3c,0xa5,0,255,0x81,0x55,0xaa]);uart=UARTPeer(174)
    wire=[1]*20;expected=[]
    for index,n in enumerate([0,16,8,0,16,8]):
        req=frame([(index*29+j*73)&255 for j in range(n)],'crc16');expected.extend([0x5a,*req[1:]])
        for value in req:
            for bit in [0,*((value>>i)&1 for i in range(8)),1]:wire.extend([bit]*174)
    wire.extend([1]*45000)
    for bit in wire:
        row=e.tick((bit<<2)|(peer.level<<p.rx));peer.observe(row);uart.observe(e.cycle,(row.uio_out>>1)&1 if row.uio_oe&2 else 1)
    assert not e.fault and uart.bytes==expected and peer.received==list(range(8))
    assert len(e.completed)==8 and len(e.pending)==0 and not e.worker
    return dict(words=len(words),free_words=64-len(words),cycles=e.cycle,uart_reply_bytes=len(uart.bytes),spi_bytes=len(peer.received),host_operations=0)
