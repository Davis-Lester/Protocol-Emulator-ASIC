from pathlib import Path
import os,subprocess,sys,json,hashlib,tempfile,shutil
from experiments.full_duplex_isa.rtl_vectors import generate
ROOT=Path(__file__).resolve().parents[2]
def main():
 out=Path(tempfile.mkdtemp(prefix='queued-rtl-',dir=ROOT/'runs'));print(out,flush=True)
 r=dict(result='FAIL',commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),commands=[],pdk='none; RTL simulation')
 vr=Path('C:/msys64/ucrt64/share/verilator');inc=vr/'include';env=dict(os.environ,VERILATOR_ROOT=str(vr))
 def run(name,cmd):
  p=subprocess.run(list(map(str,cmd)),cwd=out,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(out/name).write_bytes(p.stdout);r['commands'].append(dict(argv=list(map(str,cmd)),exit_code=p.returncode,log=name))
  if p.returncode:raise RuntimeError(p.stdout.decode(errors='replace')[-6000:])
  return p.stdout.decode(errors='replace')
 try:
  run('version.log',[vr/'bin/verilator_bin.exe','--version']);run('compiler-version.log',['g++','--version'])
  vector_paths=[ROOT/'experiments/full_duplex_isa/rtl_vectors.py',ROOT/'experiments/full_duplex_isa/model.py',ROOT/'experiments/full_duplex_isa/verify.py',ROOT/'tools/assembler.py',ROOT/'tools/queued_ops.py']
  vector_hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in vector_paths}
  r['vector_source_sha256']=vector_hashes
  if len(sys.argv)>1:
   prior=Path(sys.argv[1]);saved=json.loads((prior/'result.json').read_text(encoding='utf-8'));assert saved['vector_source_sha256']==vector_hashes,'stale vectors';shutil.copyfile(prior/'vectors.txt',out/'vectors.txt');r.update(cycles=saved['cycles'],cases=saved['cases'],reused_vectors=str(prior))
  else:r.update(generate(out/'vectors.txt'))
  print(r['cycles'],'vectors',flush=True)
  baseline=subprocess.check_output(['git','show','28e0ccd:src/protocol_core.v'],cwd=ROOT).decode().replace('module protocol_core','module baseline_protocol_core',1)
  (out/'baseline.v').write_text(baseline,encoding='utf-8')
  sources=[ROOT/'src'/n for n in ['protocol_core.v','queued_transfer.v','autonomous_tx.v','timed_rx.v']]+[ROOT/'experiments/full_duplex_isa/queued_rtl_tb.sv',out/'baseline.v']
  run('elaborate.log',[vr/'bin/verilator_bin.exe','--cc','--main','--timing','--top-module','queued_rtl_tb','--Mdir','obj','-Wno-fatal',*[Path(os.path.relpath(p,out)).as_posix() for p in sources]])
  exe=out/'queued.exe'
  run('build.log',['g++','-std=c++20','-O1','-DVL_TIME_CONTEXT','-Iobj','-I'+str(inc),'-I'+str(inc/'vltstd'),*sorted((out/'obj').glob('*.cpp')),inc/'verilated.cpp',inc/'verilated_threads.cpp',inc/'verilated_timing.cpp','-lws2_32','-o',exe])
  text=run('simulate.log',[exe]);assert f"PASS queued RTL {r['cycles']} compared cycles" in text;print(text[-1000:],flush=True)
  first=(out/'vectors.txt').read_text(encoding='ascii').splitlines()[0].split();first[7]=f'{int(first[7],16)^1:x}'
  (out/'negative.txt').write_text(' '.join(first)+'\n',encoding='ascii')
  negative=subprocess.run([str(exe),'+VECTORS=negative.txt'],cwd=out,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
  (out/'negative.log').write_bytes(negative.stdout)
  assert negative.returncode!=0 and b'queued mismatch row 0' in negative.stdout
  r['negative_control']=dict(exit_code=negative.returncode,result='PASS deliberate expected output mutation rejected')
  from experiments.full_duplex_isa.model import compile_source
  words=compile_source('\n'.join('XFER_IMM '+str(i) for i in range(8))+'\n'+(ROOT/'experiments/autonomous_tx/crc16_reply.asm').read_text())
  assert len(words)==53;(out/'crc53.hex').write_text(''.join(f'{w:06x}\n' for w in words),encoding='ascii')
  more=[ROOT/'src'/n for n in ['protocol_emulator.v','protocol_spi.v','protocol_core.v','queued_transfer.v','autonomous_tx.v','timed_rx.v']]+[ROOT/'experiments/full_duplex_isa/queued_spi_tb.sv']
  run('spi-elaborate.log',[vr/'bin/verilator_bin.exe','--cc','--main','--timing','--top-module','queued_spi_tb','--Mdir','spiobj','-Wno-fatal',*[Path(os.path.relpath(p,out)).as_posix() for p in more]])
  sex=out/'queued-spi.exe'
  run('spi-build.log',['g++','-std=c++20','-O1','-DVL_TIME_CONTEXT','-Ispiobj','-I'+str(inc),'-I'+str(inc/'vltstd'),*sorted((out/'spiobj').glob('*.cpp')),inc/'verilated.cpp',inc/'verilated_threads.cpp',inc/'verilated_timing.cpp','-lws2_32','-o',sex])
  text=run('spi-simulate.log',[sex]);assert 'PASS queued 53-word' in text;print(text[-700:],flush=True)
  sources+=more
  event_sources=[ROOT/'src/queued_transfer.v',ROOT/'experiments/full_duplex_isa/queued_event_tb.sv']
  run('event-elaborate.log',[vr/'bin/verilator_bin.exe','--cc','--main','--timing','--top-module','queued_event_tb','--Mdir','eventobj','-Wno-fatal',*[Path(os.path.relpath(p,out)).as_posix() for p in event_sources]])
  eex=out/'queued-event.exe'
  run('event-build.log',['g++','-std=c++20','-O1','-DVL_TIME_CONTEXT','-Ieventobj','-I'+str(inc),'-I'+str(inc/'vltstd'),*sorted((out/'eventobj').glob('*.cpp')),inc/'verilated.cpp',inc/'verilated_threads.cpp',inc/'verilated_timing.cpp','-lws2_32','-o',eex])
  text=run('event-simulate.log',[eex]);assert 'PASS queued event' in text
  sources+=event_sources
  r['result']='PASS'
 finally:
  paths=[*sources,ROOT/'experiments/full_duplex_isa/rtl_vectors.py',ROOT/'experiments/full_duplex_isa/model.py',ROOT/'experiments/full_duplex_isa/run_rtl.py',*vector_paths] if 'sources' in locals() else []
  r['source_sha256']={os.path.relpath(p,ROOT).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
  (out/'result.json').write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8')
if __name__=='__main__':main()
