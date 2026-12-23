"""Host-boundary/per-edge vectors for opt-in queued transfers and events."""
from pathlib import Path
import json,random
from experiments.full_duplex_isa.model import QueuedEngine,Profile,compile_source,encode,TAG,BR_TAG
from experiments.full_duplex_isa.verify import SPI_BRIDGE,COUNTED,UART_RELAY,Peer,UARTPeer
from experiments.autonomous_tx.model import Config
from experiments.variable_packet.study import frame

class Vectors:
 def __init__(self,path):self.file=path.open('w');self.e=QueuedEngine();self.rows=0;self.cases=[]
 def tick(self,pin=4,op=None,size=0,data=0,response=0,action=None,before=None,reset=False):
  if before:before()
  e=self.e;e.tick(pin,reset=reset,stop=op==1)
  if action:action()
  flags=len(e.receiver.fifo)|(e.receiver_enabled<<2)|(e.receiver.framing_error<<3)|(e.receiver.overrun<<4)|(e.engine_owns_rx<<5)
  pn,rn,free,busy=e.counts()
  vals=[reset,pin,op is not None,op or 0,size,data,response,e.uio_out,e.uio_oe,e.running,e.trap_code or int(e.fault),e.pc,e.rx_shift,e.tx_shift,flags,len(e.tx_queue),e.active_tx is not None,e.tx_wait or 0,pn,rn,busy,e.wait_age,{None:0,'admission':1,'pop':2,'drain':3,'event':4}[e.last_timeout]]
  self.file.write(' '.join(f'{int(x):x}' for x in vals)+'\n');self.rows+=1
 def cmd(self,op,size=0,data=0,**kw):self.tick(op=op,size=size,data=data,**kw)
 def setup(self,words,profile=Profile(),uart=None,rx=False):
  self.e=QueuedEngine();e=self.e;self.tick(reset=True);self.cmd(12,response=0x0002013f00000000)
  self.cmd(13,4,(10<<16)|65535,action=lambda:e.configure_serial(10,65535))
  self.cmd(2,1,len(words),action=lambda:e.begin_load(len(words)))
  for w in words:self.cmd(3,3,w,action=lambda w=w:e.write_word(w))
  self.cmd(4,action=e.commit_load)
  if rx:
   self.cmd(0x11,1,1,action=lambda:setattr(e,'engine_owns_rx',True));self.cmd(14,3,0xaef5,action=lambda:e.configure_receiver(engine_owner=True))
  if uart:
   b=uart.pack();self.cmd(0x13,4,int.from_bytes(b[:4],'big'));self.cmd(0x14,4,int.from_bytes(b[4:8],'big'));self.cmd(0x15,2,int.from_bytes(b[8:],'big'),action=lambda:e.configure_tx(uart))
  if profile:
   b=profile.pack();self.cmd(0x18,4,int.from_bytes(b[:4],'big'));self.cmd(0x19,4,int.from_bytes(b[4:8],'big'));self.cmd(0x1a,2,int.from_bytes(b[8:],'big'),action=lambda:e.configure(profile))
  self.cmd(6,action=e.start);return e
 def spi(self,mode,msb,h):
  start=self.rows;e=self.setup(compile_source(SPI_BRIDGE),Profile(mode=mode,msb=msb,half_period=h),Config(bit_ticks=4))
  peer=Peer(e.profile,[0x96,0x3c,0xa5,0,255,0x81,0x55,0xaa]);uart=UARTPeer(4)
  for _ in range(5000):
   self.tick(peer.level<<e.profile.rx)
   class Row:pass
   r=Row();r.uio_out=e.uio_out;r.uio_oe=e.uio_oe;peer.observe(r);uart.observe(e.cycle,(e.uio_out>>1)&1 if e.uio_oe&2 else 1)
   if not e.running:break
  assert not e.fault and peer.received==[165]*8 and uart.bytes==peer.responses
  self.cases.append(dict(name=f'spi_{mode}_{msb}_{h}',cycles=self.rows-start))
 def crc(self):
  source=Path(__file__).parents[1]/'autonomous_tx/crc16_reply.asm'
  words=compile_source('\n'.join('XFER_IMM '+str(i) for i in range(8))+'\n'+source.read_text())
  assert len(words)==53;start=self.rows;e=self.setup(words,uart=Config(),rx=True);peer=Peer(e.profile,[0x96]);uart=UARTPeer(174);expected=[]
  wire=[1]*20
  for k,n in enumerate([0,16,8,0,16,8]):
   req=frame([(k*29+j*73)&255 for j in range(n)],'crc16');expected.extend([0x5a,*req[1:]])
   for b in req:
    for bit in [0,*((b>>j)&1 for j in range(8)),1]:wire.extend([bit]*174)
  wire.extend([1]*45000)
  for bit in wire:
   self.tick((bit<<2)|(peer.level<<5))
   class Row:pass
   r=Row();r.uio_out=e.uio_out;r.uio_oe=e.uio_oe;peer.observe(r);uart.observe(e.cycle,(e.uio_out>>1)&1 if e.uio_oe&2 else 1)
  assert not e.fault and uart.bytes==expected and peer.received==list(range(8))
  self.cases.append(dict(name='53_word_crc_spi',cycles=self.rows-start,reply_bytes=len(expected)))

def generate(path):
 v=Vectors(path)
 try:
  for mode in range(4):
   for msb in [False,True]:
    for h in [3,10]:v.spi(mode,msb,h)
  # Exhaustive primary operand decode, plus all masks and boundary targets.
  start=v.rows
  for op in range(16):
   for arg in range(256):
    e=v.setup([TAG|op<<16|arg<<8,0],Profile(timeout=2))
    for _ in range(5):v.tick(32)
  for mask in range(64):
   for target in [0,1,63]:
    v.setup([BR_TAG|mask<<14|target<<8,0])
    for _ in range(3):v.tick()
  v.cases.append(dict(name='encoding_decode',cycles=v.rows-start))
  start=v.rows
  for phase in range(1,180):
   for action in ['stop','reset','deselect']:
    e=v.setup(compile_source('XFER_IMM 1\nTX_IMM 42\nEVENT_WAIT 1\nJMP 3'),uart=Config())
    for _ in range(phase):v.tick(32)
    v.tick(32,op=1 if action=='stop' else None,reset=action!='stop')
    for _ in range(6):v.tick(32)
  v.cases.append(dict(name='537_core_cancel_phases_reset_represents_wrapper_deselect',cycles=v.rows-start))
  start=v.rows
  e=v.setup(compile_source('XFER_IMM 1\nJMP 0'))
  for _ in range(3000):v.tick(32)
  assert len(e.pending)==len(e.completed)==8
  for limit in [1,2,159,160,161]:
   v.setup(compile_source(f'XFER_IMM 1\nEVENT_TIMEOUT {limit}\nXFER_POP\nXFER_DRAIN\nEVENT_ACK 24\nJMP 5'))
   for _ in range(400):v.tick(32)
  v.cases.append(dict(name='backpressure_timeout',cycles=v.rows-start))
  # Random host producer and consumer are applied before the worker edge.
  rng=random.Random(7231);start=v.rows;e=v.setup(compile_source('JMP 0'),Profile(owner='host'));values=list(range(100));sent=0;got=[]
  for t in range(30000):
   if sent<100 and len(e.pending)<8 and rng.randrange(3)==0:
    n=min(4,8-len(e.pending),100-sent);chunk=values[sent:sent+n];sent+=n
    v.cmd(0x1d,n,int.from_bytes(bytes(chunk),'big'),before=lambda chunk=chunk:e.host_put(chunk))
   elif e.completed and rng.randrange(3)==0:
    n=min(4,len(e.completed));data=e.host_pop(n);got.extend(data)
    v.cmd(0x1e,1,n,response=(n<<48)|int.from_bytes(data+bytes(4-n),'big')<<16)
   else:v.tick(32)
   if len(got)==100:break
  assert sent==100 and len(got)==100
  v.cases.append(dict(name='atomic_host_contention',cycles=v.rows-start))
  start=v.rows
  e=v.setup(compile_source('JMP 0'))
  v.cmd(0x1d,1,1,response=3<<56);v.cmd(0x1e,1,1,response=3<<56)
  v.cmd(0x18,4,0x0123350c,response=3<<56)
  v.cmd(1)
  v.cmd(0x19,4,0x0a000000,response=3<<56);v.cmd(0x1a,2,0x0808,response=3<<56)
  v.cmd(0x18,3,0,response=2<<56)
  for header,timing,commit in [(0x0023350c,0x0a000000,0x0808),(0x011b350c,0x0a000000,0x0808),(0x0123350c,0x02000000,0x0808),(0x0123350c,0x0a000000,0x0809)]:
   v.cmd(0x18,4,header);v.cmd(0x19,4,timing);v.cmd(0x1a,2,commit,response=4<<56)
  v.cmd(0x1c,response=0x0004030000000000)
  v.cmd(5,1,16,response=3<<56)
  v.cmd(14,3,0xaedb,response=3<<56) # Profile owns P5.
  v.cmd(0x13,4,0x012c0800);v.cmd(0x14,4,0xae000000);v.cmd(0x15,2,0,response=4<<56)
  e=v.setup(compile_source('JMP 0'),Profile(owner='host'))
  for _ in range(2200):
   if len(e.pending)<8:
    n=min(4,8-len(e.pending));chunk=[0x96]*n;v.cmd(0x1d,n,int.from_bytes(bytes(chunk),'big'),before=lambda chunk=chunk:e.host_put(chunk))
   else:v.tick(32)
  assert len(e.pending)==8 and len(e.completed)==8
  v.cmd(0x1d,1,1,response=5<<56);v.cmd(0x1e,1,0,response=4<<56)
  data=e.host_pop(4);v.cmd(0x1e,1,4,response=(4<<48)|(int.from_bytes(data,'big')<<16))
  v.cmd(0x1e,1,9,response=4<<56)
  v.cmd(1);v.cmd(0x1b,action=lambda:e.configure(None));v.cmd(0x1c,response=4<<48)
  v.cases.append(dict(name='host_rejection_staging_ownership_atomicity',cycles=v.rows-start))
  start=v.rows;e=v.setup(compile_source('EVENT_WAIT 1'))
  for _ in range(66000):v.tick(32)
  assert e.wait_age==65535
  v.cases.append(dict(name='infinite_wait_age_saturation',cycles=v.rows-start))
  start=v.rows;e=v.setup(compile_source(UART_RELAY),profile=None,uart=Config(),rx=True)
  wire=[1]*20
  for value,stop in [(0x96,1),(0xa5,0)]:
   for bit in [0,*((value>>i)&1 for i in range(8)),stop]:wire.extend([bit]*174)
   wire.extend([1]*2500)
  for bit in wire:v.tick(bit<<2)
  assert e.trap_code==2
  v.cases.append(dict(name='uart_relay_malformed_stop_event',cycles=v.rows-start))
  v.crc();return dict(cycles=v.rows,cases=v.cases)
 finally:v.file.close()
