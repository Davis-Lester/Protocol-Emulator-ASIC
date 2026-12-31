"""Bind saved evidence to the specification, program binaries and observed phases."""
from experiments.source_record import matches_source
import json
import sys
from pathlib import Path
from hashlib import sha256
from .run import digest, HERE, ZIP, NET, CELLS
from .challenge import score, compile_image


def verify(model,rtl,gate):
    if not __debug__:
        raise RuntimeError('enable assertions')
    stats=json.loads((model/'stats.json').read_text())
    assert stats['spec']==sha256((HERE/'SPEC.md').read_text().encode()).hexdigest()
    for name,metadata in stats['images'].items():
        words=compile_image((HERE/(name+'.asm')).read_text())
        assert len(words)==metadata['words']<=64
        assert sha256(b''.join(w.to_bytes(3,'big') for w in words)).hexdigest()==metadata['sha256']
    for d in (model,rtl,gate):
        log=json.loads((d/'report.json').read_text())
        assert log['passed'] and all(x[1]==0 for x in log['commands'])
        for n,h in log['outputs'].items():
            assert digest(d/n)==h,n
        for n,h in log['harness'].items():
            assert matches_source(HERE/n, h),n
        for n in ('stats.json','expected.txt','cases.vec','kite.hex','rill.hex','tern.hex'):
            assert (model/n).read_bytes()==(d/n).read_bytes()
        for name in stats['images']:
            packed=bytes.fromhex((d/(name+'.hex')).read_text())
            assert sha256(packed).hexdigest()==stats['images'][name]['sha256']
        checked=score(d,stats,model=d==model)
        assert json.loads(json.dumps(checked))==log['checks']
        if d==gate:
            assert (log['archive'],log['netlist'],log['cells'])==(ZIP,NET,CELLS)
        if d!=model:
            assert log['cycles']==742605
            assert (d/'trace.txt').read_bytes()==(rtl/'trace.txt').read_bytes()
            assert (d/'phases.txt').read_bytes()==(rtl/'phases.txt').read_bytes()
            assert (d/'trace.txt').read_text()==(model/'expected.txt').read_text()
    phases=[line.split() for line in (rtl/'phases.txt').read_text().splitlines()]
    assert len(phases)==36
    for i,launch in enumerate(stats['launches']):
        a,b=phases[2*i:2*i+2]
        assert a[:2]==['LAUNCH',str(i+1)] and b[:2]==['EXIT',str(i+1)]
        assert int(b[2])-int(a[2])==launch['duration']
    gaps=[int(phases[i+1][2])-int(phases[i][2]) for i in [31,33]]
    assert gaps==[45775,34560]
    print('PASS model, RTL and gate records',checked,'switch gaps',gaps)


if __name__=='__main__':
    verify(*map(Path,sys.argv[1:]))
