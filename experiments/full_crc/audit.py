"""Audit saved runs and prove that deliberately altered observations fail."""
from . import rtl,abort
from pathlib import Path
import json,sys,re
def audit(primary):
 total=[0]*4
 for folder,groups in ((Path(primary),['smoke','timing','bits','syndrome']),(Path(primary),['abort'])):
  record=json.loads((folder/'report.json').read_text())
  assert record['pass'] and all(x[1]==0 for x in record['commands'])
  for n,h in record['sources'].items():
   p=folder/n if n.endswith('.sv') else rtl.root/'src'/n if n.endswith('.v') else Path(__file__).with_name(n)
   assert rtl.digest(p.read_bytes())==h
  for g in groups:
   module=abort if g=='abort' else rtl
   f=module.make(g)
   assert f.rows==(folder/(g+'.vec')).read_text().splitlines()
   log=(folder/(g+'.log')).read_text()
   counts,summary=record['results'][g]
   assert 'PASS %s rows %s requests %s byte checks %s cycles'%tuple(counts) in log
   total=[x+int(y) for x,y in zip(total,counts)]
   assert json.loads(json.dumps(module.score(f,log)))==summary
   if g=='smoke':
    for pattern,repl in [('REJECT 109 147 13','REJECT 109 2 64'),('REJECT 108 2 64','DRIVE 100\n# REJECT 108 2 64'),('EDGE 2954 0','EDGE 2955 0'),('DRIVE 108','DRIVE 107')]:
     assert pattern in log
     try:rtl.score(f,log.replace(pattern,repl,1))
     except AssertionError:continue
     raise AssertionError('missed mutation '+pattern)
   print(g,rtl.digest((folder/(g+'.log')).read_bytes()))
 print('PASS four negative controls and totals',total)
if __name__=='__main__':audit(*sys.argv[1:])
