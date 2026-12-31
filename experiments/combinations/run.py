"""Run generated legal images through real host pins on RTL or archived gates."""
import argparse
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import json, re, subprocess, sys, tempfile
from experiments.full_crc.gl import TOP, NET, CELLS
from .generate import GL, generate

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
MAIN='51979229600'
ZIP='aeda5f79090600c3f36d02f354f014d5bd4af40852a0a48a9b0037ebfecec0c8'


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def compare(actual,expected,stats):
    for i in range(max(len(actual),len(expected))):
        a=actual[i] if i<len(actual) else None
        b=expected[i] if i<len(expected) else None
        if a!=b:
            idx=(b or a)[0]
            raise AssertionError((i,a,b,stats['launches'][idx-1]))


def score(out,stats):
    def read(name):
        return [tuple(map(int,x.split())) for x in (out/name).read_text().splitlines()]
    actual=read('trace.txt')
    expected=read('expected.txt')
    compare(actual,expected,stats)
    for bit in (0,8,16):
        wrong=expected.copy()
        n=next(i for i,(_,_,s) in enumerate(wrong) if s&256)
        k,t,s=wrong[n]
        wrong[n]=(k,t,s^(1<<bit))
        try:
            compare(actual,wrong,stats)
        except AssertionError:
            continue
        raise AssertionError('missed comparator mutation')
    return len(actual)


def run(args):
    if not __debug__:
        raise RuntimeError('assertions required')
    gates=args.archive is not None
    ids=args.ids if args.ids else GL if gates else list(range(64))
    assert len(set(ids))==len(ids) and all(0<=i<64 for i in ids)
    (ROOT/'runs').mkdir(exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='mix-'+('gl-' if gates else 'rtl-'),dir=ROOT/'runs'))
    print(out,flush=True)
    manifest=(ROOT/'scripts/store_inputs.json').read_text().encode()
    assert sha256(manifest).hexdigest()=='7e923eaa9b9b6164ddb777f5872eafa8de89ae6dc8b798a160dc17230ecae284'
    files=json.loads(manifest)
    for name,h in files.items():
        assert sha256((ROOT/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h
    report=dict(source=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
                inputs=files,python=sys.version,invocation=sys.argv,pdk='none, RTL',
                harness={p.name:digest(p) for p in [*HERE.glob('*.py'),HERE/'bench.sv']},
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
        stats=generate(out,ids)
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
        log=execute('sim','vsim','-c','-onfinish','exit','-do','onerror {quit -code 1}; run -all; quit -f','combinations_tb')
        m=re.search(r'PASS combinations (\d+) launches (\d+) commands (\d+) cycles',log)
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
        report.update(cycles=cycles,warnings=len(warnings),changes=score(out,stats),controls=3,passed=True)
        print('PASS exact trace, three mutations rejected',stats['distinct'],len(stats['ops']),len(stats['pairs']))
    finally:
        report['outputs']={p.name:digest(p) for p in out.iterdir() if p.suffix in ('.log','.json','.txt','.vec')}
        (out/'report.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--archive',type=Path)
    parser.add_argument('--models',type=Path)
    parser.add_argument('--ids',type=int,nargs='+')
    run(parser.parse_args())
