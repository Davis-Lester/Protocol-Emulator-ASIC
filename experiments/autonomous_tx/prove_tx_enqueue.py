"""Prove autonomous TX enqueue admission equivalence with arbitrary instruction/register state.
This is a combinational cut-point proof, not sequential core equivalence.
"""
import argparse,hashlib,json,re,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--yosys',required=True)
 p.add_argument('--git',default='git')
 a=p.parse_args();(ROOT/'runs').mkdir(exist_ok=True)
 out=Path(tempfile.mkdtemp(prefix='tx-enqueue-proof-',dir=ROOT/'runs'));print(out,flush=True)
 inputs=[ROOT/'src/protocol_core.v',ROOT/'src/timed_rx.v',ROOT/'src/autonomous_tx.v',Path(__file__)]
 r={'result':'FAIL','scope':'Combinational admission proof; sequential cell outputs are arbitrary shared cut points; instruction fetch replaced by arbitrary input word','commands':[],'source_commit':subprocess.check_output([a.git,'rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'source_sha256':{str(x.relative_to(ROOT)):hashlib.sha256(x.read_bytes()).hexdigest() for x in inputs}}
 def run(name,cmd):
  cmd=list(map(str,cmd));v=subprocess.run(cmd,cwd=out,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
  (out/name).write_bytes(v.stdout);r['commands'].append({'argv':cmd,'exit_status':v.returncode,'log':name})
  if v.returncode:raise RuntimeError(v.stdout[-2500:].decode(errors='replace'))
  return v.stdout.decode(errors='replace')
 try:
  r['yosys']=run('version.log',[a.yosys,'-V']).strip()
  s=inputs[0].read_text(encoding='utf-8')
  ports='output wire [7:0] pin_out, output wire [7:0] pin_oe'
  fetch='wire [23:0] word = memory[pc[5:0]];'
  assert ports in s and fetch in s and 'wire atx_enqueue' in s
  s=s.replace(ports,ports+', input wire [23:0] proof_word, output wire enqueue_equivalent')
  s=s.replace(fetch,'wire [23:0] word = proof_word;')
  s=s.replace('\nendmodule','\n assign enqueue_equivalent = atx_enqueue == (execute && atx_escape && atx_kind!=3 && atx_instruction_ready);\nendmodule')
  (out/'proof_core.v').write_text(s,encoding='utf-8')
  for en in [0,1]:
   script=['read_verilog proof_core.v '+str(inputs[1].as_posix())+' '+str(inputs[2].as_posix()),f'chparam -set ENABLE_PACKED_SERIAL {en} -set ENABLE_TIMED_RX 1 -set ENABLE_AUTONOMOUS_RX 1 -set ENABLE_PACKET_OPS 1 -set ENABLE_BYTE_OPS 1 -set ENABLE_AUTONOMOUS_TX 1 protocol_core','prep -top protocol_core -flatten','memory_map','opt','sat -prove enqueue_equivalent 1 -ignore_unknown_cells -show enqueue_equivalent']
   name=f'proof-{en}.ys';(out/name).write_text('\n'.join(script)+'\n',encoding='utf-8')
   log=run(f'proof-{en}.log',[a.yosys,'-Q','-T','-s',name])
   ignored=set(re.findall(r'Failed to import cell .*?\(type (.*?)\)',log))
   assert ignored <= {'$adff','$adffe','$dff','$dffe','$sdff','$sdffe','$sdffce'},ignored
   assert 'SAT proof finished - no model found: SUCCESS' in log
  r['result']='PASS'
 finally:(out/'result.json').write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8')
 print(r['result'])
if __name__=='__main__':main()
