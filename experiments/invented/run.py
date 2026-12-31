"""Run generated legal images through real host pins on RTL or archived gates."""
import argparse
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import json, re, subprocess, sys, tempfile
from experiments.full_crc.gl import TOP, NET, CELLS
from .challenge import generate, score

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
MAIN='51979229600'
ZIP='aeda5f79090600c3f36d02f354f014d5bd4af40852a0a48a9b0037ebfecec0c8'


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def run(args):
    if not __debug__:
        raise RuntimeError('assertions required')
    gates=args.archive is not None
    (ROOT/'runs').mkdir(exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='wire-'+('model-' if args.model else 'gl-' if gates else 'rtl-'),dir=ROOT/'runs'))
    print(out,flush=True)
    manifest=(ROOT/'scripts/store_inputs.json').read_text().encode()
    assert sha256(manifest).hexdigest()=='7e923eaa9b9b6164ddb777f5872eafa8de89ae6dc8b798a160dc17230ecae284'
    files=json.loads(manifest)
    for name,h in files.items():
        assert sha256((ROOT/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h
    report=dict(source=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
                inputs=files,python=sys.version,invocation=sys.argv,pdk='none, RTL',
                harness={p.name:digest(p) for p in [*HERE.glob('*.py'),*HERE.glob('*.asm'),HERE/'SPEC.md',HERE/'bench.sv']},
                passed=False,commands=[])
    def execute(name,*cmd):
        log=out/(name+'.log')
        with log.open('wb') as fp:
            p=subprocess.run(cmd,cwd=out,stdout=fp,stderr=subprocess.STDOUT,timeout=600)
        report['commands'].append([name,p.returncode,*cmd])
        text=log.read_text(errors='replace')
        if p.returncode or '** Fatal:' in text or '** Error:' in text:
            raise RuntimeError(text[-800:])
        return text
    try:
        stats=generate(out)
        if args.model:
            report.update(checks=score(out,stats,model=True),passed=True)
            print('PASS model',report['checks'])
            return
        paths=[ROOT/n for n in files if n.endswith('.v')]
        if gates:
            assert digest(args.archive)==ZIP
            with ZipFile(args.archive) as z:
                source=json.loads(z.read('tt_submission/commit_id.json'))
                assert source['workflow_url'].endswith('/'+MAIN)
                assert source['commit']=='38cb31e6b459d493d30bfd337c1a469901118155'
                for name,h in files.items():
                    assert sha256(z.read(name).replace(b'\r\n',b'\n')).hexdigest()==h
                (out/TOP).write_bytes(z.read('tt_submission/'+TOP))
                report.update(pdk=json.loads(z.read('tt_submission/pdk.json')),archive=ZIP,
                              layout=source,netlist=NET,cells=CELLS)
            assert digest(out/TOP)==NET
            paths=[]
            for key,h in CELLS.items():
                path=args.models.resolve()/f'sg13cmos5l_{key}.v'
                assert digest(path)==h
                paths.append(path)
            paths.append(out/TOP)
        report['version']=execute('version','vsim','-version')
        execute('library','vlib','work')
        compile_log=execute('compile','vlog','-sv','+define+SIM','+define+FUNCTIONAL',*map(str,paths),str(HERE/'bench.sv'))
        assert 'Errors: 0, Warnings: 0' in compile_log
        log=execute('sim','vsim','-c','-onfinish','exit','-do','onerror {quit -code 1}; run -all; quit -f','invented_tb')
        m=re.search(r'PASS invented (\d+) launches (\d+) commands (\d+) cycles',log)
        assert m and 'Errors: 0,' in log,log[-650:]
        launches,commands,cycles=map(int,m.groups())
        assert launches==len(stats['launches']) and commands==stats['commands']
        warnings=[l for l in log.splitlines() if '** Warning:' in l]
        if warnings:
            assert gates and len(warnings)==32
            loads=set(re.findall(r"Too few port connections for '(clkload\d+)'",log))
            assert loads=={'clkload'+str(i) for i in range(16)}
            assert sum("Missing connection for port 'X'" in l for l in warnings)==16
        print(m[0],flush=True)
        report.update(cycles=cycles,warnings=len(warnings),checks=score(out,stats),passed=True)
        print('PASS exact trace',report['checks'])
    finally:
        report['outputs']={p.name:digest(p) for p in out.iterdir() if p.suffix in ('.log','.json','.txt','.vec')}
        (out/'report.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--archive',type=Path)
    parser.add_argument('--models',type=Path)
    parser.add_argument('--model',action='store_true')
    run(parser.parse_args())
