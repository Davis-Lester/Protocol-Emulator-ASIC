"""Reproducible behavioral RTL differential and host-SPI packet verification."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import shutil

from experiments.autonomous_tx.rtl_vectors import vectors
from experiments.variable_packet.byte_isa import compile_source
from tools.assembler import assemble,hex_text

ROOT=Path(__file__).resolve().parents[2]


def main():
    if not __debug__:
        raise SystemExit("Run with Python assertions enabled. Vector generation uses assertions.")
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verilator-root',type=Path,default=Path('C:/msys64/ucrt64/share/verilator'))
    parser.add_argument('--compiler',default='g++')
    parser.add_argument('--directed-only',action='store_true',help='Supplement primitive coverage; independent SPI/UART program test still runs')
    parser.add_argument('--reuse-vectors',type=Path,help='Reuse completed vectors after checking generator/model source hashes')
    args=parser.parse_args()
    (ROOT/'runs').mkdir(exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='autonomous-tx-rtl-',dir=ROOT/'runs'))
    print(out,flush=True)
    vroot=args.verilator_root.resolve()
    suffix='.exe' if os.name=='nt' else ''
    vbin=vroot/'bin'/('verilator_bin'+suffix)
    inc=vroot/'include'
    inputs=[*sorted((ROOT/'src').glob('*.v')),*sorted((ROOT/'experiments/serial_rx').glob('*.py')),
        ROOT/'experiments/variable_packet/byte_rtl_tb.sv',ROOT/'experiments/variable_packet/byte_spi_tb.sv',
        ROOT/'experiments/programmable_serial/engine.py',ROOT/'model/engine.py',ROOT/'experiments/programmable_serial/engine.py',
        *sorted((ROOT/'tools').glob('*.py')),ROOT/'programs/packet_uart_reply.asm',*sorted((ROOT/'experiments/variable_packet').glob('*')),*sorted((ROOT/'experiments/autonomous_tx').glob('*'))]
    inputs=[p for p in inputs if p.is_file()]
    record=dict(result='FAIL',source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        git_status=subprocess.check_output(['git','status','--short'],cwd=ROOT,text=True),
        python=sys.version,platform=platform.platform(),pdk='none; behavioral RTL only',commands=[],
        source_sha256={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs})
    def run(log,argv,*,expected_failure=False):
        argv=list(map(str,argv))
        proc=subprocess.run(argv,cwd=out,env=dict(os.environ,VERILATOR_ROOT=vroot.as_posix()),
            stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        (out/log).write_bytes(proc.stdout)
        record['commands'].append(dict(argv=argv,exit_code=proc.returncode,log=log,
                                       expected_failure=expected_failure))
        text=proc.stdout.decode(errors='replace')
        if not expected_failure and proc.returncode:raise RuntimeError(text[-4000:])
        if expected_failure:
            assert proc.returncode!=0 and 'TX mismatch row 0' in text,text[-2000:]
        return text
    def build(top,sources):
        obj='obj_'+top
        run(top+'-elaborate.log',[vbin,'--cc','--main','--timing','--top-module',top,
            '--Mdir',obj,'-Wno-fatal',*[Path(os.path.relpath(p,out)).as_posix() for p in sources]])
        executable=out/(top+suffix)
        run(top+'-build.log',[args.compiler,'-std=c++20','-O1','-DVL_TIME_CONTEXT',f'-I{obj}',
            f'-I{inc}',f'-I{inc/"vltstd"}',*sorted((out/obj).glob('*.cpp')),
            inc/'verilated.cpp',inc/'verilated_threads.cpp',inc/'verilated_timing.cpp',
            *(['-lws2_32'] if os.name=='nt' else ['-pthread']),'-o',executable])
        return executable
    try:
        run('verilator-version.log',[vbin,'--version'])
        run('compiler-version.log',[args.compiler,'--version'])
        record['directed_only']=args.directed_only
        if args.reuse_vectors:
            prior=args.reuse_vectors.resolve();saved=json.loads((prior/'result.json').read_text())
            for n in ['experiments/autonomous_tx/rtl_vectors.py','experiments/autonomous_tx/model.py','experiments/variable_packet/byte_isa.py','model/engine.py','tools/assembler.py','tools/isa_v2.py','tools/byte_ops.py','tools/tx_ops.py','experiments/serial_rx/packet_assessment.py','experiments/serial_rx/autonomous.py','experiments/serial_rx/study.py','experiments/serial_rx/packet_variants.py','experiments/serial_rx/packet_contract_checks.py','experiments/programmable_serial/engine.py']:
                assert hashlib.sha256((ROOT/n).read_bytes()).hexdigest()==saved['source_sha256'][n],n
            shutil.copyfile(prior/'vectors.txt',out/'vectors.txt')
            record.update(cycles=saved['cycles'],cases=saved['cases'],vectors_reused_from=str(prior))
        else:
            record.update(vectors(out/'vectors.txt'))
        print('Generated',record['cycles'],'compared edges',flush=True)
        baseline=subprocess.check_output(['git','show','26c620e:src/protocol_core.v'],cwd=ROOT).decode().replace('module protocol_core','module baseline_protocol_core',1)
        (out/'baseline_core.v').write_text(baseline)
        rtl=[out/'baseline_core.v',ROOT/'src/protocol_core.v',ROOT/'src/timed_rx.v',ROOT/'src/autonomous_tx.v']
        executable=build('tx_rtl_tb',rtl+[ROOT/'experiments/autonomous_tx/tx_rtl_tb.sv'])
        text=run('model-simulate.log',[executable])
        assert f"PASS autonomous TX RTL {record['cycles']} compared cycles" in text,text[-2000:]
        print(text,flush=True)
        # Prove that a disagreement reaches the runner's failure criterion.
        first=(out/'vectors.txt').open(encoding='ascii').readline().split()
        first[7]=f'{int(first[7],16)^1:x}'
        (out/'negative.txt').write_text(' '.join(first)+'\n',encoding='ascii')
        run('negative-control.log',[executable,'+VECTORS=negative.txt'],expected_failure=True)
        record['negative_control']='PASS: deliberate expected-output mutation rejected'
        from experiments.autonomous_tx.burst_vectors import main as burst_vectors
        burst_vectors()
        extra=json.loads((ROOT/'runs/tx-rtl/burst-vectors.json').read_text())
        text=run('burst-model-simulate.log',[executable,'+VECTORS='+str(ROOT/'runs/tx-rtl/burst-vectors.txt')])
        assert f"PASS autonomous TX RTL {extra['cycles']} compared cycles" in text,text[-2000:]
        record['host_burst_cycles']=extra['cycles']
        record['result']='PASS'
    finally:
        (out/'result.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':main()
