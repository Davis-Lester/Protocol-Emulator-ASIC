"""Supplement existing checked RTL binary with counted-program/fullness cases."""
from pathlib import Path
from types import SimpleNamespace
import hashlib,json,subprocess,sys
from experiments.full_duplex_isa.rtl_vectors import Vectors
from experiments.full_duplex_isa.verify import COUNTED,Peer
from experiments.full_duplex_isa.model import compile_source,Profile
ROOT=Path(__file__).resolve().parents[2]
def main():
 out=Path(sys.argv[1]).resolve();base=json.loads((out/'result.json').read_text(encoding='utf-8'));assert base['result']=='PASS'
 for n,h in base['source_sha256'].items():assert hashlib.sha256((ROOT/n).read_bytes()).hexdigest()==h,n
 v=Vectors(out/'supplement.txt')
 try:
  for mode in range(4):
   for source in [COUNTED,'XFER_IMM 1\nXFER_COUNT 3\nXFER_COUNT 0\nXFER_COUNT 2\nEVENT_WAIT 1\nXFER_COUNT 1\nXFER_POP\nXFER_DRAIN\nHALT']:
    start=v.rows;e=v.setup(compile_source(source),Profile(mode=mode));peer=Peer(e.profile,[0x96]);before=0
    for _ in range(3000):
     v.tick(peer.level<<5);peer.observe(SimpleNamespace(uio_out=e.uio_out,uio_oe=e.uio_oe))
     if not e.running:break
    assert not e.running and not e.fault
    v.cases.append(dict(name=f'counted_snapshots_mode{mode}',cycles=v.rows-start))
  start=v.rows;e=v.setup(compile_source('EVENT_WAIT 1\nJMP 1'),Profile(timeout=0x1234))
  for _ in range(4800):v.tick(32)
  assert e.last_timeout=='event'
  v.cases.append(dict(name='16bit_profile_timeout_endian',cycles=v.rows-start))
  start=v.rows;e=v.setup(compile_source('XFER_IMM 150\nXFER_POP\nXFER_DRAIN\nHALT'),Profile(half_period=258,mode=1,timeout=0x1234))
  for _ in range(5000):
   v.tick(32)
   if not e.running:break
  assert not e.running and not e.fault
  v.cases.append(dict(name='16bit_profile_half_period_endian',cycles=v.rows-start))
 finally:v.file.close()
 cmd=[str(out/'queued.exe'),'+VECTORS=supplement.txt'];p=subprocess.run(cmd,cwd=out,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(out/'supplement.log').write_bytes(p.stdout)
 assert p.returncode==0 and f'PASS queued RTL {v.rows} compared cycles'.encode() in p.stdout,p.stdout.decode(errors='replace')[-3000:]
 r=dict(result='PASS',command=cmd,exit_code=p.returncode,cycles=v.rows,cases=v.cases,source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),base_result_sha256=hashlib.sha256((out/'result.json').read_bytes()).hexdigest())
 (out/'supplement.json').write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8');print(r['result'],r['cycles'],'supplemental compared cycles')
if __name__=='__main__':main()
