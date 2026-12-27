"""Functional replay on the qualified storage netlist. Use the original RTL scoreboard."""
from . import rtl, abort
from pathlib import Path
import tempfile, zipfile, subprocess, json, sys, re, time

TOP = 'tt_um_davis_lester_protocol_emulator.v'
ZIP = '7fd2c9e95b8526bf3caa635f4f69a7def1ce05d9fa3f8c25ac378edbe4961ea0'
NET = 'd8eeb1d9c6d35fd0526058e84ee1f5c96575cbfa689964bfc5e0d799924ba23c'
CELLS = {'udp':'5491a3edf7468792b5222e7abe057e0583a407c01b2086d4fd44a55b6cf88055',
         'stdcell':'485945f1b167daa68354548f46c95bdbff7d931516fc5b4edd47f2e2cd555735'}

def verify_inputs(report, folder, harness):
    """Bind both GL drivers to run 51892101097 without requiring branch history."""
    manifest = rtl.root/'scripts/store_inputs.json'
    raw = manifest.read_bytes().replace(b'\r\n', b'\n')
    assert rtl.digest(raw) == '7e923eaa9b9b6164ddb777f5872eafa8de89ae6dc8b798a160dc17230ecae284'
    for name, expected in json.loads(raw).items():
        data = (rtl.root/name).read_bytes().replace(b'\r\n', b'\n')
        assert rtl.digest(data) == expected, name
        if name.endswith('.v'):
            assert report['sources'][Path(name).name] == expected, name
    for name in harness:
        data = (folder/name).read_bytes()
        recorded = report['sources'][name]
        if recorded == rtl.digest(data):
            continue
        # Original Task 2 report hashed score.py before Git normalized two CRLFs.
        assert name == 'score.py' and recorded == '99c821389717cb3d68a6a2e2bccb0d66575c12d59f164a177b7bbbf92d6917d0', name
        assert rtl.digest(data.replace(b'\r\n', b'\n')) == 'bad718fb2b34d8b013823647df2932355268ec737fa180e6ddc4e854f44a0623'


def adapt():
    s = Path(__file__).with_name('store_tb.sv').read_text()
    wires = []
    for key, width in [('command',8), ('engine.fault_code',8), ('engine.pc',7),
                       ('engine.store_owner',3), ('engine.store_filled',5),
                       ('engine.store_size',5), ('engine.payload',32), ('host.tx_bits',64)] + [
                       (f'engine.byte_storage[{i}]',8) for i in range(16)]:
        name = key.split('.')[-1]
        src = ','.join(f'dut.\\{key}[{i}] ' for i in reversed(range(width)))
        wires.append(f'wire [{width-1}:0] {name} = {{{src}}};' if '[' not in name else
                     f'assign {name} = {{{src}}};')
    s = s.replace('dut.engine.', '').replace('dut.running','running').replace('dut.fault','(|fault_code)')
    s = s.replace('dut.command','command').replace('dut.payload','payload')
    s = s.replace('dut.engine_response','tx_bits')
    s = s.replace('integer cycles=',r'''
  wire [7:0] byte_storage[0:15];
  wire running = dut.\engine.running ;
  wire replying = ~|{dut.\host.phase[1] ,dut.\host.phase[2] ,dut.\host.phase[3] };
  reg prior_reply;
  reg [31:0] sampled_payload;
  ''' + '\n  '.join(wires) + '\n  integer cycles=')
    # The mapped host enters REPLY and latches the response on the acceptance edge.
    s = s.replace('if (dut.request) begin', '''prior_reply=replying;
    sampled_payload=payload;
    #1;
    if (dut.active && !prior_reply && replying) begin''')
    return s.replace('snapshot=payload;', 'snapshot=sampled_payload;')

def replay(archive, models, reference, *groups):
    assert __debug__
    root = rtl.root
    (root/'runs').mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix='gl-crc-',dir=root/'runs'))
    print(out,flush=True)
    paths = [Path(models).resolve()/f'sg13cmos5l_{k}.v' for k in CELLS]
    for path,expected in zip(paths,CELLS.values()):
        assert rtl.digest(path.read_bytes())==expected
    assert rtl.digest(Path(archive).read_bytes())==ZIP
    design=zipfile.ZipFile(archive).read('tt_submission/'+TOP)
    assert rtl.digest(design)==NET
    (out/TOP).write_bytes(design)
    (out/'bench.sv').write_text(adapt())
    ref=Path(reference)
    base=json.loads((ref/'report.json').read_text())
    assert base['pass'] and base['image']==rtl.digest(b''.join(w.to_bytes(3,'big') for w in rtl.code))
    def git(*args):
        return subprocess.check_output(['git',*args],text=True).strip()
    verify_inputs(base, Path(__file__).parent, ('store_tb.sv','abort.py','audit.py','rtl.py','study.py'))
    report=dict(source=git('rev-parse','HEAD'), rtl=base['commit'], image=base['image'],
                archive=ZIP,netlist=NET, pdk='CMOS5L functional', cells=CELLS, commands=[], results={},
                invocation=sys.argv, driver=rtl.digest(Path(__file__).read_bytes()), passed=False)
    def save():
        (out/'report.json').write_text(json.dumps(report,indent=2))
    def run(name,*args):
        t=time.monotonic()
        with (out/(name+'.log')).open('wb') as log:
            p=subprocess.run(args,cwd=out,stdout=log,stderr=subprocess.STDOUT,timeout=3600)
        log=(out/(name+'.log')).read_text(errors='replace')
        report['commands'].append([name,p.returncode,round(time.monotonic()-t,2),*args])
        save()
        if p.returncode or '** Fatal:' in log or '** Error:' in log:
            raise RuntimeError(log[-800:])
        return log
    report['version']=run('version','vsim','-version')
    run('library','vlib','work')
    run('compile','vlog','-sv','+define+FUNCTIONAL','+define+SIM',*map(str,paths),TOP,'bench.sv')
    for g in groups or ['smoke','abort','timing','syndrome','bits']:
        suite=abort if g=='abort' else rtl
        f=suite.make(g)
        vectors='\n'.join(f.rows)+'\n'
        assert vectors==(ref/(g+'.vec')).read_text()
        (out/'frames.vec').write_text(vectors)
        (out/(g+'.vec')).write_text(vectors)
        log=run(g,'vsim','-c','-do','onerror {quit -code 1}; run -all; quit -f','-onfinish','exit','store_tb')
        def events(text):
            return re.findall(r'^# (?:CMD|DONE|START|DRIVE|EDGE|END|REJECT|ABORT|PASS) .*$',text,re.M)
        actual=events(log)
        expected=events((ref/(g+'.log')).read_text())
        assert actual and actual[-1].startswith('# PASS ') and actual==expected, (actual[-3:],expected[-3:])
        result=suite.score(f,log)
        assert result==base['results'][g][1] or json.loads(json.dumps(result))==base['results'][g][1]
        report['results'][g]=[len(actual),actual[-1],result,rtl.digest(log.encode())]
        print(g,report['results'][g],flush=True)
        save()
    report['passed']=True
    save()

if __name__=='__main__':
    replay(*sys.argv[1:])
