"""Compare packet-disabled and enabled core mapping with identical timing/library inputs."""
import argparse,hashlib,json,re,shutil,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--yosys',default='yowasp-yosys')
    p.add_argument('--liberty',type=Path,required=True)
    p.add_argument('--techmap',type=Path,required=True)
    a=p.parse_args()
    out=Path(tempfile.mkdtemp(prefix='packet-synth-',dir=ROOT/'runs'))
    print(out,flush=True)
    rec=dict(result='FAIL',source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),git_status=subprocess.check_output(['git','status','--short'],cwd=ROOT,text=True),commands=[],variants={},source_sha256={},pdk='CMOS5L typical Liberty; mapping only, no routed timing')
    for src,dst in [(ROOT/'src/protocol_core.v','core.v'),(ROOT/'src/timed_rx.v','timed_rx.v'),(a.liberty,'target.lib'),(a.techmap,'techmap.v')]:
        shutil.copy2(src,out/dst);rec['source_sha256'][dst]=hashlib.sha256((out/dst).read_bytes()).hexdigest()
    rec['source_sha256']['runner']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    def run(name,argv):
        argv=list(map(str,argv));item=dict(argv=argv,exit_code=None,log=name);rec['commands'].append(item)
        r=subprocess.run(argv,cwd=out,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        (out/name).write_bytes(r.stdout);item['exit_code']=r.returncode
        text=r.stdout.decode(errors='replace')
        if r.returncode:raise RuntimeError(text[-2500:])
        return text
    try:
        rec['yosys']=run('version.log',[a.yosys,'-V']).strip()
        for name,enabled in [('disabled',0),('enabled',1)]:
            print('Mapping',name,flush=True)
            steps=['read_verilog core.v timed_rx.v',f'chparam -set ENABLE_PACKED_SERIAL 1 -set ENABLE_TIMED_RX 1 -set ENABLE_AUTONOMOUS_RX 1 -set ENABLE_PACKET_OPS {enabled} protocol_core','synth -top protocol_core -flatten -run begin:fine','memory_map','opt','techmap -map techmap.v','opt','check -assert',f'tee -o {name}-generic.json stat -json','ltp -noff','dffunmap','dfflibmap -liberty target.lib','abc -liberty target.lib','opt_clean',f'tee -o {name}-mapped.json stat -json -liberty target.lib']
            (out/(name+'.ys')).write_text('\n'.join(steps)+'\n',encoding='utf-8')
            log=run(name+'.log',[a.yosys,'-Q','-T','-s',name+'.ys'])
            generic=json.loads((out/(name+'-generic.json')).read_text())['design']
            mapped=json.loads((out/(name+'-mapped.json')).read_text())['design']
            assert mapped.get('area',0)>0 and not any(x.startswith('$') and x != '$scopeinfo' for x in mapped['num_cells_by_type'])
            depth=re.search(r'Longest topological path .*?length=(\d+)',log)
            assert depth,'missing depth'
            rec['variants'][name]=dict(area_um2=mapped['area'],mapped_cells=mapped['num_cells']-mapped['num_cells_by_type'].get('$scopeinfo',0),generic_cells=generic['num_cells'],register_bits=sum(n for c,n in generic['num_cells_by_type'].items() if c.startswith('$_DFF')),generic_logic_depth=int(depth[1]))
            print(name,rec['variants'][name],flush=True)
        base=rec['variants']['disabled'];trial=rec['variants']['enabled']
        rec['delta_area_um2']=trial['area_um2']-base['area_um2']
        rec['delta_area_percent']=100*rec['delta_area_um2']/base['area_um2']
        rec['result']='PASS'
    finally:(out/'result.json').write_text(json.dumps(rec,indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':main()
