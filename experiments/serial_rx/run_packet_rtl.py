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

from experiments.serial_rx.packet_rtl_vectors import vectors
from tools.assembler import assemble,hex_text

ROOT=Path(__file__).resolve().parents[2]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verilator-root',type=Path,default=Path('C:/msys64/ucrt64/share/verilator'))
    parser.add_argument('--compiler',default='g++')
    args=parser.parse_args()
    (ROOT/'runs').mkdir(exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='packet-rtl-',dir=ROOT/'runs'))
    print(out,flush=True)
    vroot=args.verilator_root.resolve()
    suffix='.exe' if os.name=='nt' else ''
    vbin=vroot/'bin'/('verilator_bin'+suffix)
    inc=vroot/'include'
    inputs=[*sorted((ROOT/'src').glob('*.v')),*sorted((ROOT/'experiments/serial_rx').glob('*.py')),
        ROOT/'experiments/serial_rx/packet_rtl_tb.sv',ROOT/'experiments/serial_rx/packet_spi_tb.sv',
        ROOT/'experiments/programmable_serial/engine.py',ROOT/'model/engine.py',
        *sorted((ROOT/'tools').glob('*.py')),ROOT/'programs/packet_uart_reply.asm']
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
            assert proc.returncode!=0 and 'packet mismatch row 0' in text,text[-2000:]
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
        record.update(vectors(out/'vectors.txt'))
        print('Generated',record['cycles'],'compared edges',flush=True)
        rtl=[ROOT/'src/protocol_core.v',ROOT/'src/timed_rx.v']
        executable=build('packet_rtl_tb',rtl+[ROOT/'experiments/serial_rx/packet_rtl_tb.sv'])
        text=run('packet-model-simulate.log',[executable])
        assert f"PASS packet RTL {record['cycles']} compared cycles" in text,text[-2000:]
        print(text,flush=True)
        # Prove that a disagreement reaches the runner's failure criterion.
        first=(out/'vectors.txt').open(encoding='ascii').readline().split()
        first[7]=f'{int(first[7],16)^1:x}'
        (out/'negative.txt').write_text(' '.join(first)+'\n',encoding='ascii')
        run('negative-control.log',[executable,'+VECTORS=negative.txt'],expected_failure=True)
        record['negative_control']='PASS: deliberate expected-output mutation rejected'
        words=assemble((ROOT/'programs/packet_uart_reply.asm').read_text(encoding='utf-8'),isa=2)
        (out/'packet.hex').write_text(hex_text(words),encoding='ascii')
        board_sources=[p for p in sorted((ROOT/'src').glob('*.v')) if p.name!='project.v']
        executable=build('packet_spi_tb',board_sources+[ROOT/'experiments/serial_rx/packet_spi_tb.sv'])
        text=run('packet-spi-simulate.log',[executable])
        assert 'PASS packet SPI loading' in text,text[-2000:]
        print(text,flush=True)
        record['result']='PASS'
    finally:
        (out/'result.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':main()
