"""Interrupt program admission with asynchronous reset or deselection."""
from . import rtl
from .study import code,wire
from collections import Counter
import re
basescore=rtl.score
def make(group):
 assert group=='abort'
 f=rtl.Suite()
 f.aborts=[]
 v=[0x123456,0xabcdef,0xffffff,0]
 d=wire(v)
 for tag in (9,10):
  for offset in (0,1,12,13,104,207,208,209,210,211,212):
   f.host.load(d)
   f.add(8,212)
   f.add(tag,offset,data=0x260190)
   f.aborts.append((tag,offset))
   f.version=1
   f.install(code)
   f.state()
   f.command(38,b'\x90',3)
  f.launch(d,'post_abort',v)
 return f

def score(f,log):
 log=re.sub(r"^# ", "", log, flags=re.M)
 assert [(int(t),int(n)) for t,n in re.findall(r'^ABORT (\d+) (\d+)',log,re.M)]==f.aborts
 # An aborted PLAY must never reach the first output or any fault.
 chunks=re.split(r'(?=^START )',log,flags=re.M)
 completed=[]
 for chunk in chunks:
  if re.search(r'^ABORT ',chunk,re.M):
   assert not re.search(r'^(DRIVE|EDGE|REJECT) ',chunk,re.M)
  else:completed.append(chunk)
 return dict(interrupts=len(f.aborts),recovery=basescore(f,''.join(completed)))
