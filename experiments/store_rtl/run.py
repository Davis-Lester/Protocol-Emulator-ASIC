"""Run identical top-level SPI vectors and score actual pin transitions."""
import hashlib, json, re, subprocess, tempfile
from pathlib import Path
from .vectors import Frames, validate, pixels, image
from .variants import variant

root=Path(__file__).resolve().parents[2]
(root/'runs').mkdir(exist_ok=True)
out=Path(tempfile.mkdtemp(dir=root/'runs',prefix='store-pins-'))
print(out,flush=True)
here=Path(__file__).resolve().parent
result=dict(commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
            commands=[],variants={},pdk='none',status='FAIL',images={})
def run(file,*cmd):
    p=subprocess.run(list(map(str,cmd)),cwd=out,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=240)
    (out/file).write_bytes(p.stdout)
    result['commands'].append(dict(argv=list(map(str,cmd)),exit=p.returncode,log=file))
    if p.returncode:
        raise RuntimeError(p.stdout[-1200:])
    return p.stdout.decode(errors='replace')


def score(mode,f,text):
    passed=re.search(r'PASS (\d+) rows (\d+) requests (\d+) byte checks (\d+) cycles',text)
    assert passed and int(passed[1])==len(f.rows) and 'Fatal:' not in text,text[-1050:]
    counts=list(map(int,passed.groups()))
    trace={}
    current=None
    for line in text.splitlines():
        a=line.removeprefix('# ').split()
        if not a:
            continue
        if a[0]=='START':
            current=int(a[1])
            if current in f.windows:
                trace[current]=[]
        if a[0]=='EDGE' and current in f.windows:
            trace[current].append(tuple(map(int,a[1:])))
        if a[0]=='END':
            current=None
    assert trace.keys()==f.windows.keys()
    windows=[]
    for row,(kind,data) in f.windows.items():
        edges=trace[row]
        validate(kind,data,edges)
        bad=list(data)
        bad[0]^=1
        incorrect=edges.copy()
        incorrect[1]=(incorrect[1][0]+1,incorrect[1][1])
        for values,wave in [(bad,edges),(data,incorrect)]:
            try:
                validate(kind,values,wave)
            except AssertionError:
                pass
            else:
                raise AssertionError('missed negative control')
        windows.append(dict(kind=kind,row=row,edges=len(edges),first=edges[0][0],
                            hash=hashlib.sha256(str(edges).encode()).hexdigest()))
    commands={int(row):int(t) for row,t in re.findall(r'CMD (\d+) (\d+) [a-f0-9]+ 00',text)}
    done={int(row):int(t) for row,t in re.findall(r'DONE (\d+) (\d+)',text)}
    delays=[]
    for row,h in f.cadence:
        times=[commands[r] for r in range(row,row+7)]
        assert [b-a for a,b in zip(times,times[1:])]==[130*h]*4+[66*h,82*h]
        tail=3 if mode=='serial' else 0
        assert all(done[r]==commands[r]+tail for r in range(row+1,row+5))
        delays.append([h,tail,times[5]-done[row+4]])
    print(mode,counts,delays,flush=True)
    return dict(counts=counts,windows=windows,delays=delays)


try:
    if not __debug__:
        raise RuntimeError('pin verification requires Python assertions')
    for name,code in [('sent',image('sent')),('ws',pixels(False)),('staged',pixels(True))]:
        result['images'][name]=[len(code),hashlib.sha256(b''.join(w.to_bytes(3,'big') for w in code)).hexdigest()]
    assert result['images']['sent']==[59,'c05c937ce9d6ebafac515ec0288845431f5f3ebdf5ff5d42e7828058250e41f6']
    assert result['images']['ws']==[23,'9f5bb52b485f80ccf25a64cb7de8d571de6eeb6763d7e9f16afa929612eb0fb1']
    result['version']=run('version.log','vsim','-version')
    run('lib.log','vlib','work')
    files=[root/'src'/(n+'.v') for n in 'protocol_emulator protocol_spi queued_transfer timed_rx autonomous_tx'.split()]
    files.append(here/'store_tb.sv')
    result['sources']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files+list(here.glob('*.py'))}
    for mode in ('parallel','serial','off'):
        f=Frames(mode!='off')
        f.build(mode!='off')
        vec='\n'.join(f.rows)+'\n'
        (out/'frames.vec').write_text(vec)
        (out/(mode+'.vec')).write_text(vec)
        core=out/(mode+'.v')
        core.write_text(variant((root/'src/protocol_core.v').read_text(),mode))
        run(mode+'-compile.log','vlog','-sv',core,*files)
        text=run(mode+'.log','vsim','-c','-do','onerror {quit -code 1}; run -all; quit -f','-onfinish','exit',
                 '-gENABLE='+str(int(mode!='off')),'-gSERIAL='+str(int(mode=='serial')),'store_tb')
        result['variants'][mode]=score(mode,f,text)
    a,b,c=result['variants'].values()
    assert a['windows']==b['windows'] and len(a['windows'])==28
    assert (out/'parallel.vec').read_bytes()==(out/'serial.vec').read_bytes()
    direct=[w['hash'] for w in a['windows'] if w['kind']=='direct']
    sent=[w['hash'] for w in a['windows'] if w['kind']=='sent']
    assert direct[0]==direct[1]!=direct[2]
    assert sent[0]==sent[1]==sent[2]!=sent[3]
    # Discovery and disabled-command probes occupy different rows.
    assert [w['hash'] for w in a['windows'][:2]] == [w['hash'] for w in c['windows']]
    # Each of reset and deselection cuts the serial tail at 1, 2 and 3 writes.
    # Parallel already wrote all four lanes. The twelve canceled lanes must
    # disappear from the write count, with identical external traffic.
    ar,aq,aw,at=a['counts']
    assert b['counts']==[ar,aq,aw-2*(3+2+1),at] and aw>12
    result['status']='PASS'
finally:
    result['hashes']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file()}
    (out/'result.json').write_text(json.dumps(result,indent=2))
