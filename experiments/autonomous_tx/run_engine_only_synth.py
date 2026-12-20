"""Compare actual engine-only top with the frozen qualified full top.
Production RTL is unchanged between variants. Results are pre-layout estimates.
"""
import argparse,hashlib,json,re,shutil,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['yosys','abc','sta','techmap','liberty']:p.add_argument('--'+name,required=True)
 p.add_argument('--git',default='git');a=p.parse_args();(ROOT/'runs').mkdir(exist_ok=True)
 out=Path(tempfile.mkdtemp(prefix='engine-only-synth-',dir=ROOT/'runs'));print(out,flush=True)
 inputs=[*sorted((ROOT/'src').glob('*.v')),Path(a.techmap),Path(a.liberty),Path(__file__)]
 r={'result':'FAIL','source_commit':subprocess.check_output([a.git,'rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'source_sha256':{str(x):hashlib.sha256(x.read_bytes()).hexdigest() for x in inputs},'commands':[],'variants':{},'assumptions':'CMOS5L typical local library, ideal 20ns clock, I/O delay 2ns, input slew 0.1ns, output load 0.005pF; no wires, CTS or repair; RMII address holes resolved zero equally in all variants'}
 def run(name,cmd):
  cmd=list(map(str,cmd));v=subprocess.run(cmd,cwd=out,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(out/name).write_bytes(v.stdout);r['commands'].append({'argv':cmd,'exit_status':v.returncode,'log':name})
  if v.returncode:raise RuntimeError(v.stdout[-2500:].decode(errors='replace'))
  return v.stdout.decode(errors='replace')
 try:
  for x in inputs[:-3]:shutil.copyfile(x,out/x.name)
  shutil.copyfile(a.liberty,out/'target.lib');shutil.copyfile(a.techmap,out/'techmap.v')
  for tool,args in [('yosys',['-V']),('abc',['-c','version']),('sta',['-version'])]:r[tool]=run(tool+'-version.log',[getattr(a,tool),*args]).strip()
  sources=' '.join(x.name for x in inputs[:-3] if x.name!='project.v')
  baseline=subprocess.check_output([a.git,'show','e907eeb:src/protocol_emulator.v'],cwd=ROOT).decode().replace('module tt_um_davis_lester_protocol_emulator','module reference_full_top',1)
  (out/'reference_top.v').write_text(baseline,encoding='utf-8')
  for name,top in [('reference-full','reference_full_top'),('engine-only','tt_um_davis_lester_protocol_emulator')]:
   print('Mapping',name,flush=True)
   wrapper='module area_probe(input wire clk,rst_n,ena,input wire [7:0] ui_in,uio_in,output wire [7:0] uo_out,uio_out,uio_oe);\n'
   wrapper+=top+' dut(.clk(clk),.rst_n(rst_n),.ena(ena),.ui_in(ui_in),.uio_in(uio_in),.uo_out(uo_out),.uio_out(uio_out),.uio_oe(uio_oe));\nendmodule\n'
   (out/'area_probe.v').write_text(wrapper,encoding='utf-8');(out/(name+'-wrapper.v')).write_text(wrapper,encoding='utf-8')
   steps=[f'read_verilog {sources} reference_top.v area_probe.v','synth -top area_probe -flatten -run begin:fine','memory_map','opt','setundef -undriven -zero','techmap -map techmap.v','opt','check -assert',f'tee -o {name}-generic.json stat -json','dffunmap','dfflibmap -liberty target.lib',f'abc -exe {a.abc} -liberty target.lib','opt_clean','read_liberty -lib target.lib','check -assert',f'tee -o {name}-mapped.json stat -json -liberty target.lib',f'write_verilog -noattr -noexpr -simple-lhs {name}.v']
   (out/(name+'.ys')).write_text('\n'.join(steps)+'\n',encoding='utf-8');log=run(name+'-synth.log',[a.yosys,'-Q','-T','-s',name+'.ys'])
   g=json.loads((out/(name+'-generic.json')).read_text())['design'];m=json.loads((out/(name+'-mapped.json')).read_text())['design'];assert m['area']>0 and not any(c.startswith('$') for c in m['num_cells_by_type'])
   tcl=f"""read_liberty target.lib
read_verilog {name}.v
link_design area_probe
create_clock -name clk -period 20 [get_ports clk]
set_input_delay 2 -clock clk [get_ports {{*in* ena}}]
set_output_delay 2 -clock clk [all_outputs]
set_input_transition 0.1 [get_ports {{*in* ena}}]
set_load 0.005 [all_outputs]
set_false_path -from [get_ports rst_n]
check_setup -verbose
report_checks -path_delay max -group_count 1 -digits 4
report_worst_slack -digits 4
report_tns -digits 4
puts TIMING_COMPLETE
exit
"""
   (out/(name+'.tcl')).write_text(tcl,encoding='utf-8');t=run(name+'-sta.log',[a.sta,'-exit',name+'.tcl']);assert 'TIMING_COMPLETE' in t and not re.search(r'(?m)^Error',t)
   slack=float(re.search(r'worst slack\s+(-?[\d.]+)',t)[1]);r['variants'][name]={'area_um2':m['area'],'mapped_cells':m['num_cells'],'register_bits':sum(n for c,n in g['num_cells_by_type'].items() if c.startswith(('$_DFF','$_SDFF'))),'worst_slack_ns':slack,'setup_20ns_met':slack>=0}
   print(name,r['variants'][name],flush=True)
  for x in inputs:assert hashlib.sha256(x.read_bytes()).hexdigest()==r['source_sha256'][str(x)]
  r['result']='PASS mapping/STA analysis; timing criteria recorded separately'
 finally:(out/'result.json').write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8')
if __name__=='__main__':main()
