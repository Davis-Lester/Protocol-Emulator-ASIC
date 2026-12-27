"""Run the unchanged ASIC top through Mode 0 SPI with Questa."""
from .study import code,wire,play,capture,image,sent_period,validate,crc_hqx,root
from experiments.store_rtl.vectors import Frames
from pathlib import Path
from random import Random
from itertools import combinations
from collections import Counter
import hashlib,subprocess,json,tempfile,sys,re

def digest(b):return hashlib.sha256(b).hexdigest()
class Suite(Frames):
 def __init__(self):
  super().__init__(True)
  self.install(code);self.cases=[]
 def launch(self,data,kind,values=None,replay=False):
  n=len(data);res=crc_hqx(data,0)
  error=147 if res>>8 else 2 if res else 0
  deadline=13*n+(5 if error==147 else 4)
  if not replay:self.host.load(data)
  self.add(8,deadline,expected=error)
  self.host.play(n,cyclic=True)
  case=dict(start=len(self.rows),kind=kind,data=data.hex(),error=error,deadline=deadline)
  self.cases.append(case)
  if error:
   assert values is None
   self.add(4,expected=error)
   self.command(0,reply=bytes([2,10,error,13 if error==147 else 64,0,0]))
   self.state()
   self.command(38,bytes([128+n]),3)
   self.host.clear()
   self.add(4)
  else:
   assert values
   case['values']=values
   case['duration']=2550+sum(map(sent_period,values))+13*n
   self.end(case['duration'])
   self.state(2,n)

def make(group):
 f=Suite();rng=Random(2441)
 if group=='smoke':
  v=[0x123456,0xabcdef];d=wire(v)
  f.launch(bytes(7)+b'\x01','high')
  f.launch(bytes(7)+b'\x89','low')
  f.launch(d,'recover',v)
 elif group=='bits':
  for n in [2,3,4]:
   v=[rng.getrandbits(24) for _ in range(n)]
   d=wire(v);bits=range(len(d)*8)
   def flip(mask):return (int.from_bytes(d,'big')^mask).to_bytes(len(d),'big')
   for i in bits:f.launch(flip(1<<i),'single')
   for i,j in rng.sample(list(combinations(bits,2)),128):
    f.launch(flip((1<<i)|(1<<j)),'double')
   f.launch(d,'recover',v)
 elif group=='syndrome':
  d=wire([0x123456,0xabcdef])
  table={}
  for i in range(65536):
   b=d[:3]+bytes([i>>8])+d[4:7]+bytes([i&255])
   table[crc_hqx(b,0)]=b
  assert len(table)==65536 and table[0]==d
  for i in range(1,256):
   f.launch(table[i],'low')
   f.launch(table[i<<8],'high')
  f.launch(d,'recover',[0x123456,0xabcdef])
  f.launch(bytes.fromhex('132477b9abcdef85'),'collision',[0x132477,0xabcdef])
 elif group=='timing':
  for n in range(1,5):
   v=[0x123456,0xabcdef,0xffffff,0][:n];d=wire(v)
   f.launch(d,'valid',v*2)
   f.launch(d,'replay',v,True)
  bycrc={}
  for x in range(256):
   v=x*0x010101
   bycrc.setdefault((sent_period(v)-26400)//150-sum(int(c,16) for c in f'{v:06x}'),v)
  assert len(bycrc)==16
  for i in range(0,16,4):
   v=[bycrc[j] for j in range(i,i+4)]
   f.launch(wire(v),'crc4',v)
 else:raise ValueError(group)
 return f
def score(f,log):
 starts=[];traces={};current=None
 for line in log.splitlines():
  a=line.removeprefix('# ').split()
  if not a:continue
  if a[0]=='START':
   current=int(a[1]);starts.append(current)
   traces[current]=dict(EDGE=[],DRIVE=[],REJECT=[],END=[])
  if a[0] in ('EDGE','DRIVE','REJECT','END'):
   traces[current][a[0]].append(tuple(map(int,a[1:])))
 assert starts==[c['start'] for c in f.cases]
 crc=set();frames=0
 for c in f.cases:
  t=traces[c['start']];n=len(bytes.fromhex(c['data']));d=c['deadline'];err=c['error']
  e=play(code,bytes.fromhex(c['data']))
  if err:
   assert capture(e,d+1)==(None,[]) and e.cycle==d and not e.running
   assert (e.trap_code or int(e.fault))==err
   assert t==dict(EDGE=[],DRIVE=[],REJECT=[(d,err,64 if err==2 else 13)],END=[])
  else:
   v=c['values'];edges=t['EDGE'];frames+=len(v)
   assert t['DRIVE']==[(d,)] and not t['REJECT'] and t['END']==[(c['duration'],)]
   assert capture(e,c['duration'])==(d,edges) and not e.fault
   shifted=[(x-13*n,y) for x,y in edges]
   validate('sent',v,shifted)
   assert capture(play(image('sent'),b''.join(i.to_bytes(3,'big') for i in v[:n//4])),c['duration']-13*n)==(1,shifted)
   crc.update((b-a)//150-12 for (a,_),(b,_) in zip(edges[16::20],edges[18::20]))
 return dict(cases=Counter(c['kind'] for c in f.cases),faults=Counter(c['error'] for c in f.cases),frames=frames,crc4=sorted(crc))
def main(groups):
 assert __debug__ and len(code)==64
 sha=digest(b''.join(x.to_bytes(3,'big') for x in code))
 assert sha=='277e2cde583fbfd672d7591174e99f946bd5dfc437ac0d5fc8d2d24a62569922'
 (root/'runs').mkdir(exist_ok=True)
 out=Path(tempfile.mkdtemp(prefix='full-crc-',dir=root/'runs'));print(out,flush=True)
 tb=out/'store_tb.sv';tb.write_bytes(Path(__file__).with_name('store_tb.sv').read_bytes())
 files=[root/'src'/(x+'.v') for x in 'protocol_emulator protocol_core protocol_spi queued_transfer timed_rx autonomous_tx'.split()]
 rev=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
 m=dict(commit=rev,image=sha,pdk='none, RTL',commands=[],results={},sources={p.name:digest(p.read_bytes()) for p in files+[tb]+list(Path(__file__).parent.glob('*.py'))})
 def execute(name,*args):
  p=subprocess.run(list(map(str,args)),cwd=out,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=300)
  (out/(name+'.log')).write_bytes(p.stdout)
  m['commands'].append([name,p.returncode,*map(str,args)])
  if p.returncode:raise RuntimeError(p.stdout[-700:])
  return p.stdout.decode(errors='replace')
 try:
  m['version']=execute('version','vsim','-version')
  execute('library','vlib','work')
  execute('compile','vlog','-sv',*files,tb)
  for group in groups:
   from . import abort
   suite=abort.make if group=='abort' else make
   f=suite(group);vec='\n'.join(f.rows)+'\n'
   for name in ('frames',group):(out/(name+'.vec')).write_text(vec)
   (out/(group+'.json')).write_text(json.dumps(f.cases))
   log=execute(group,'vsim','-c','-do','onerror {quit -code 1}; run -all; quit -f','-onfinish','exit','store_tb')
   passed=re.search(r'PASS (\d+) rows (\d+) requests (\d+) byte checks (\d+) cycles',log)
   assert passed and 'Fatal:' not in log and 'Errors: 0, Warnings: 0' in log,log[-700:]
   result=(abort.score if group=='abort' else score)(f,log)
   if group=='timing':assert result['crc4']==list(range(16))
   m['results'][group]=[passed.groups(),result]
   print(group,m['results'][group],flush=True)
  m['pass']=True
 finally:(out/'report.json').write_text(json.dumps(m,indent=2))
if __name__=='__main__':main(sys.argv[1:] or ['smoke','timing','bits','syndrome','abort'])
