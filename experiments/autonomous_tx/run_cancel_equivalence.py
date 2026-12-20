from pathlib import Path
import subprocess,json,os,tempfile
ROOT=Path(__file__).resolve().parents[2]
os.chdir(ROOT)
(ROOT/'runs').mkdir(exist_ok=True)
out=Path(tempfile.mkdtemp(prefix='tx-cancel-equivalence-',dir=ROOT/'runs'));print(out,flush=True)
old=subprocess.check_output(['git','show','3abbeca:src/autonomous_tx.v']).decode().replace('module autonomous_tx (','module baseline_autonomous_tx (',1)
(out/'baseline.v').write_text(old,encoding='utf-8')
r={'result':'FAIL','source_commit':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'commands':[],'scope':'Behavioral RTL equivalence to frozen 3abbeca serializer, arbitrary reset/enable/abort, valid enqueue counts'}
try:
 for tool,args in [('vlog',['-version']),('vsim',['-version']),('vlib',['work']),('vlog',['-sv',str(Path('src/autonomous_tx.v').resolve()),str((out/'baseline.v').resolve()),str(Path('experiments/autonomous_tx/tx_cancel_equivalence.sv').resolve())]),('vsim',['-c','-onfinish','stop','work.tx_cancel_equivalence','-do','onerror {quit -code 1}; run -all; quit -code 0'])]:
  cmd=['C:/intelFPGA/23.1std/questa_fse/win64/'+tool+'.exe',*args]
  p=subprocess.run(cmd,cwd=out,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
  log=f'{len(r["commands"])}-{tool}.log';(out/log).write_bytes(p.stdout);r['commands'].append({'argv':cmd,'exit_status':p.returncode,'log':log});assert p.returncode==0,p.stdout[-3000:]
 assert b'PASS 200000 primitive cycles' in p.stdout and b'** Fatal' not in p.stdout
 r['result']='PASS'
finally:(out/'result.json').write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8')
print(r['result'])
