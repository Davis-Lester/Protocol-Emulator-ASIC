"""SENT upload encoder and cyclic playback oracle (post-admission only)."""
from pathlib import Path
from experiments.minimal_delay.model import Minimal
from tools.byte_ops import encode_byte
root=Path(__file__).resolve().parents[2]
from experiments.minimal_delay.model import compile_image,image
from experiments.store_rtl.vectors import sent_period,validate
from binascii import crc_hqx
asm=Path(__file__).with_name('sent.asm').read_text()
code=compile_image(asm)
# Invert the 16-bit linear contribution of the two split check bytes.
def solve():
 basis={}
 for i in range(16):
  a=1<<i
  x=crc_hqx(bytes([a>>8,0,0,0,a&255]),0)
  while x:
   k=x.bit_length()-1
   if k not in basis:
    basis[k]=(x,a)
    break
   v,b=basis[k]
   x^=v
   a^=b
 assert len(basis)==16
 return basis
basis=solve()
def wire(values):
 values=tuple(values)
 if not 1<=len(values)<=4 or any(type(x) is not int or not 0<=x<1<<24 for x in values):
  raise ValueError('expected one to four unsigned 24-bit samples')
 if len(values)==1:values*=2
 data=bytearray().join(v.to_bytes(3,'big')+bytes(1) for v in values)
 target=crc_hqx(data,0)
 check=0
 while target:
  v,b=basis[target.bit_length()-1]
  target^=v
  check^=b
 data[-5],data[-1]=divmod(check,256)
 assert crc_hqx(data,0)==0
 return bytes(data)
class CyclicPlayback(Minimal):
    """Only model reads used by the two SENT images. SPI is checked by the RTL bench."""
    def _execute(self, word, pins):
        if word == encode_byte('COUNT_RX'):
            if self.rx_shift > 16:
                return self.trap(0x94)
            self.remaining = self.saved_length = self.rx_shift
            self.pc += 1
            return True
        if word >> 16 == 0x80:
            self.tx_shift = self.storage[self.cursor]
            self.cursor = (self.cursor + 1) % self.size
            self.pc += 1
            return True
        return super()._execute(word, pins)


def play(words, data):
    assert 1 <= len(data) <= 16
    engine = CyclicPlayback()
    engine.begin_load(len(words))
    for word in words:
        engine.write_word(word)
    engine.commit_load()
    engine.start()
    engine.size = engine.valid_count = engine.saved_length = engine.remaining = len(data)
    engine.storage[:len(data)] = data
    return engine


def capture(e,ticks,fast=True):
 edges=[];t=0;prev=255;oe=None
 while t<ticks:
  r=e.tick(prev)
  if not r.running:break
  if r.uio_oe and oe is None:oe=t
  assert r.uio_oe in (0,1)
  line=r.uio_out|(255^r.uio_oe)
  if (prev^line)&1:edges.append((t,line&1))
  prev=line;t+=1
  if fast and not r.retired and (r.word>>20==3 or r.word>>16==0x94):
   skip=min(ticks-t,max(0,e._remaining-3))
   e.cycle+=skip;e._remaining-=skip;t+=skip
 return oe,edges
