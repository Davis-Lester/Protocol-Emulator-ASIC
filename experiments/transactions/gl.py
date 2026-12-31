"""Functional simulation of the qualified storage submission, no RTL design files."""
import re
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import zipfile
from hashlib import sha256

from experiments.full_crc.gl import TOP, ZIP, NET, CELLS
from .rtl import vectors, HERE, ROOT, image
from .gap import generate
from . import swap
from .score_rtl import digest, observe, score_cases

# Canonical LF hashes of both the archived RTL pin events and the model replay.
TRACES = {
    'swap': '7505ff777dc0fd3eb51264878ea5a7fa15b11f46c44c46f34ba8bf36c1f941df',
    'main': '1b6f4800303a5fdcf0c5a175f0eb94fa7a60a3a09c6b1a3b0c067c3c8f9d45b8',
    'gap': 'ec14a8390545394ca59e0201a3024f5b2c3b277bb7d79e7b53d46b47653a29e8',
}
VECTORS = {
    'swap': '3dd1f9c52b6fd20893732ca3a7e3d1c73f989c22e5193b9350472ebc694d66c1',
    'main': '3ca2ca0d505b1e7460f22629a36c94a99920255c12ee2a764c0ebe704921878d',
    'gap': '62a9715f681d31d26408ffccc3bdbc803ec704b9a88a1d50d0173f4a407c8e4c',
}


def sha(data):
    return sha256(data).hexdigest()


def hardware():
    manifest=(ROOT/'scripts/store_inputs.json').read_text().encode()
    assert sha(manifest)=='7e923eaa9b9b6164ddb777f5872eafa8de89ae6dc8b798a160dc17230ecae284'
    files=json.loads(manifest)
    for name,h in files.items():
        assert sha((ROOT/name).read_bytes().replace(b'\r\n',b'\n'))==h,name
    return files


def bench(gap):
    s=(HERE/'transaction_tb.sv').read_text()
    wires=[]
    for key,width in [('command',8),('engine.word_count',7),('engine.loop_count',8),
                      ('engine.q_pending',4),('engine.q_completed',4),('engine.atx_count',6)]:
        bus=','.join(f'dut.\\{key}[{i}] ' for i in reversed(range(width)))
        wires.append(f'wire [{width-1}:0] {key.split(".")[-1]}={{{bus}}};')
    for key in ('atx_busy','byte_return_valid','q_busy'):
        wires.append(f'wire {key}=dut.\\engine.{key} ;')
    s=s.replace('dut.engine.','').replace('dut.command','command')
    # In this mapped host, the transition to REPLY marks command acceptance.
    s=s.replace('  reg [15:0] previous;',r'''
  wire replying=~|{dut.\host.phase[1] ,dut.\host.phase[2] ,dut.\host.phase[3] };
  reg prior_reply;
  '''+'\n  '.join(wires)+'\n  reg [15:0] previous;')
    s=s.replace('if(watch && dut.request) begin',
                'prior_reply=replying;\n    #1;\n    if(watch && dut.active && !prior_reply && replying) begin')
    s=s.replace('cycle-origin+1!=cutoff','cycle-origin!=cutoff').replace('"H %0d",cycle-origin+1','"H %0d",cycle-origin')
    s=s.replace('    #1;\n    if(watch) begin','    if(watch) begin')
    if gap:
        s=s.replace('        default:', '        4: clocks(n);\n        default:')
    return s


def audit(out,suite,cases,words):
    text=(out/'events.txt').read_text()
    assert sha(text.encode())==TRACES[suite], 'pin trace differs from qualified comparison'
    blocks=[]
    for line in text.splitlines():
        key,*rest=line.split()
        if key=='B':
            assert int(rest[0])==len(blocks)
            blocks.append(dict(P=[],E=[],H=[]))
        else:
            blocks[-1][key].append(tuple(map(int,rest)))
    assert len(blocks)==len(cases)
    if suite=='swap':
        swap.check(out,cases)
    elif suite=='main':
        score_cases(out,cases,blocks,words)
    else:
        for c,b in zip(cases,blocks,strict=True):
            _,spi=observe(c,b)
            if c['first'] and spi:
                assert b['P'][0][0]>=(c['split']+21)*160+c['gap']
    print('PASS gate comparison',suite,len(blocks),flush=True)


def check_warnings(log,design):
    # The 16 clock-tree dummy loads have only an input in this fixed netlist.
    loads=set(re.findall(r'sg13cmos5l_buf_8 (clkload\d+) \(\.A\(\w+\)\);',design.decode()))
    assert len(loads)==16
    warnings=[line for line in log.splitlines() if '** Warning:' in line]
    seen=[]
    missing=0
    for line in warnings:
        match=re.search(r"Too few port connections for '(clkload\d+)'",line)
        if match:
            seen.append(match[1])
        elif "(vopt-2718)" in line and "Missing connection for port 'X'" in line:
            missing+=1
        else:
            raise RuntimeError(line)
    assert not warnings or (set(seen)==loads and len(seen)==missing==16)
    return len(warnings)


def run(archive,models,suite):
    if not __debug__ or suite not in TRACES:
        raise ValueError('use main, gap or swap with assertions enabled')
    sources=hardware()
    assert digest(archive)==ZIP
    with zipfile.ZipFile(archive) as z:
        design=z.read('tt_submission/'+TOP)
    assert sha(design)==NET
    paths=[models.resolve()/f'sg13cmos5l_{key}.v' for key in CELLS]
    for path,h in zip(paths,CELLS.values()):
        assert digest(path)==h
    words=sha(b''.join(w.to_bytes(3,'big') for w in image()))
    assert words=='96cf3c8746cbed6771072f72f10767808da747826a67258290bcbf7fd784559a'
    cases,rows={'main':vectors,'gap':generate,'swap':swap.workload}[suite]()
    vec='\n'.join(rows)+'\n'
    assert sha(vec.encode())==VECTORS[suite]
    (ROOT/'runs').mkdir(exist_ok=True)
    out=Path(tempfile.mkdtemp(dir=ROOT/'runs',prefix='transaction-gl-'+suite+'-'))
    print(out,flush=True)
    (out/TOP).write_bytes(design)
    text=bench(suite=='gap')
    (out/'mapped.sv').write_text(swap.adapt(text) if suite=='swap' else text)
    (out/'bench.vec').write_text(vec)
    report=dict(source=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
                archive=ZIP,netlist=NET,inputs=sources,cells=CELLS,pdk='CMOS5L functional',
                words=words,suite=suite,invocation=sys.argv,driver=digest(Path(__file__)),
                commands=[],passed=False)

    def execute(name,*args):
        start=time.monotonic()
        log=out/(name+'.log')
        with log.open('wb') as fp:
            p=subprocess.run(args,cwd=out,stdout=fp,stderr=subprocess.STDOUT,timeout=900)
        report['commands'].append([name,p.returncode,round(time.monotonic()-start,2),*args])
        text=log.read_text(errors='replace')
        if p.returncode or '** Fatal:' in text or '** Error:' in text:
            raise RuntimeError(text[-1200:])
        return text
    try:
        report['version']=execute('version','vsim','-version')
        execute('lib','vlib','work')
        execute('compile','vlog','-sv','+define+FUNCTIONAL','+define+SIM',*map(str,paths),TOP,'mapped.sv')
        log=execute('sim','vsim','-c','-onfinish','exit','-do',
                    'onerror {quit -code 1}; run -all; quit -f','limits_tb')
        assert f'PASS limits {len(rows)} rows' in log and 'Errors: 0,' in log
        report['clock_load_warnings']=check_warnings(log,design)
        audit(out,suite,cases,words)
        report['passed']=True
    finally:
        report['files']={p.name:digest(p) for p in out.iterdir() if p.suffix in ('.log','.txt','.sv','.vec','.json')}
        (out/'report.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
