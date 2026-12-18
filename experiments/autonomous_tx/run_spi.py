"""Independent host-SPI/UART top-level verification, no FPGA execution."""
from pathlib import Path
import hashlib,json,subprocess,tempfile,sys
from tools.assembler import assemble,hex_text
from experiments.autonomous_tx.model import compile_source
ROOT=Path(__file__).resolve().parents[2]
def main():
 out=Path(tempfile.mkdtemp(prefix='autonomous-tx-spi-',dir=ROOT/'runs'));print(out,flush=True)
 record={'result':'FAIL','commands':[],'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'verification':'Behavioral top-level RTL, no PDK or physical run'}
 sources=[*sorted((ROOT/'src').glob('*.v')),ROOT/'experiments/autonomous_tx/tx_spi_tb.sv']
 record['source_sha256']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
 bin=Path('C:/intelFPGA/23.1std/questa_fse/win64')
 def call(tool,args,name):
  argv=[str(bin/(tool+'.exe')),*map(str,args)];p=subprocess.run(argv,cwd=out,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace')
  (out/name).write_text(p.stdout);record['commands'].append({'argv':argv,'exit':p.returncode,'log':name})
  if p.returncode:raise RuntimeError(p.stdout[-2500:])
  return p.stdout
 try:
  source=(ROOT/'experiments/autonomous_tx/crc16_reply.asm').read_text();words=assemble(source,isa=2)
  assert len(words)==45 and words==compile_source(source);(out/'crc16.hex').write_text(hex_text(words))
  for tool in ['vlog','vsim']:call(tool,['-version'],tool+'-version.log')
  call('vlib',['work'],'vlib.log');call('vlog',['-sv',*sources],'compile.log')
  text=call('vsim',['-c','-onfinish','stop','work.tx_spi_tb','-do','onerror {quit -code 1}; run 12 ms; quit -code 0'],'simulate.log')
  assert 'PASS byte SPI 45-word loading, lengths 0..16, 1055 checked reply bytes' in text and '** Fatal' not in text and '** Error' not in text
  record['result']='PASS';record['reply_bytes']=1055
 finally:(out/'result.json').write_text(json.dumps(record,indent=2)+'\n')
 print(record['result'])
if __name__=='__main__':main()
