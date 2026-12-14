"""Bounded replay comparison against pinned pre-extension RTL, not formal proof."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from experiments.serial_rx.run_autonomous_rtl import vectors as autonomous_vectors
from experiments.programmable_serial.rtl_vectors import make_vectors

ROOT=Path(__file__).resolve().parents[2]
BASELINE='c86ce9d8affbeb34b3878ddf1bf0d08eba830eb2'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--packet-run',type=Path,required=True,help='passing run_packet_rtl directory')
    parser.add_argument('--verilator-root',type=Path,default=Path('C:/msys64/ucrt64/share/verilator'))
    args=parser.parse_args()
    packet_run=args.packet_run.resolve()
    packet_record=json.loads((packet_run/'result.json').read_text(encoding='utf-8'))
    assert packet_record['result']=='PASS'
    out=Path(tempfile.mkdtemp(prefix='packet-compat-',dir=ROOT/'runs'))
    print(out,flush=True)
    vr=args.verilator_root.resolve();inc=vr/'include'
    suffix='.exe' if os.name=='nt' else ''
    record=dict(source_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
        baseline_commit=BASELINE,result='FAIL',simulation='behavioral bounded RTL replay; not formal equivalence',
        pdk='none',commands=[],source_sha256={},baseline_original_sha256={})
    def run(name,argv):
        argv=list(map(str,argv))
        p=subprocess.run(argv,cwd=out,env=dict(os.environ,VERILATOR_ROOT=vr.as_posix()),stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        (out/name).write_bytes(p.stdout)
        record['commands'].append(dict(argv=argv,exit_code=p.returncode,log=name))
        text=p.stdout.decode(errors='replace')
        if p.returncode:raise RuntimeError(text[-2500:])
        return text
    try:
        for name in ('protocol_core','timed_rx'):
            blob=subprocess.check_output(['git','show',f'{BASELINE}:src/{name}.v'],cwd=ROOT)
            record['baseline_original_sha256'][name]=hashlib.sha256(blob).hexdigest()
            text=blob.decode('utf-8').replace('module '+name,'module baseline_'+name,1)
            if name=='protocol_core':text=text.replace('timed_rx receiver','baseline_timed_rx receiver',1)
            (out/('baseline_'+name+'.v')).write_text(text,encoding='utf-8',newline='\n')
        autonomous_vectors(out/'autonomous.txt')
        make_vectors(out/'packed.txt')
        count=0
        with (out/'controls.txt').open('w',encoding='ascii') as dest:
            for path,new in ((packet_run/'vectors.txt',True),(out/'autonomous.txt',False),(out/'packed.txt',False)):
                with path.open(encoding='ascii') as source:
                    for line in source:
                        f=line.split()
                        if new:fields=f[:6]
                        else:fields=[f[0],f[1],str(int(int(f[2],16)!=0)),*f[2:5]]
                        dest.write(' '.join(fields)+'\n');count+=1
        record['cycles']=count
        record['controls_sha256']=hashlib.sha256((out/'controls.txt').read_bytes()).hexdigest()
        sources=[ROOT/'src/protocol_core.v',ROOT/'src/timed_rx.v',out/'baseline_protocol_core.v',out/'baseline_timed_rx.v',ROOT/'experiments/serial_rx/packet_compat_tb.sv']
        for p in [*sources,Path(__file__),ROOT/'experiments/serial_rx/run_autonomous_rtl.py',ROOT/'experiments/programmable_serial/rtl_vectors.py']:
            record['source_sha256'][p.as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
        run('verilator-version.log',[vr/'bin'/('verilator_bin'+suffix),'--version'])
        run('compiler-version.log',['g++','--version'])
        run('elaborate.log',[vr/'bin'/('verilator_bin'+suffix),'--cc','--main','--timing','--top-module','packet_compat_tb','-Wno-fatal',*[Path(os.path.relpath(p,out)).as_posix() for p in sources]])
        executable=out/('compat'+suffix)
        run('build.log',['g++','-std=c++20','-O0','-DVL_TIME_CONTEXT','-Iobj_dir',f'-I{inc}',f'-I{inc/"vltstd"}',*sorted((out/'obj_dir').glob('*.cpp')),inc/'verilated.cpp',inc/'verilated_threads.cpp',inc/'verilated_timing.cpp',*(['-lws2_32'] if os.name=='nt' else ['-pthread']),'-o',executable])
        text=run('simulate.log',[executable])
        assert f'PASS disabled packet extension baseline replay {count} cycles' in text
        print(text,flush=True)
        record['result']='PASS'
    finally:(out/'result.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':main()
