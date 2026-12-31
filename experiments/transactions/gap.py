"""Follow-up for a malformed prefix immediately followed by the same valid request."""
from pathlib import Path
import tempfile
from .rtl import HERE, ROOT, vectors, simulate, request
from .score_rtl import digest, observe
from .replay import replay


def generate():
    _,rows=vectors()
    head=rows[:next(i for i,x in enumerate(rows) if x.startswith('1 '))]
    setup=head[-11:]  # CLEAR, packet/serial configuration and START
    assert setup[0].split()[4]=='9000000' and setup[-1].split()[4]=='6000000'
    vec=head.copy()
    cases=[]
    p=bytes(range(16))
    raw=request(1,p)
    for name,prefix in [('low',raw[:-1]+bytes([raw[-1]^1])),
                        ('high',raw[:-2]+bytes([raw[-2]^1,raw[-1]])),
                        ('stop',raw),('header_only',raw[:3]),('no_low',raw[:-1])]:
        for gap in (0,160,288,320):
            if cases:
                vec.extend(setup)
            delivered=name in ('low','high','stop') or gap>=320 or (name=='no_low' and gap==288)
            for trial in range(2):
                frame=raw if trial else prefix+raw
                ok=trial or delivered
                bad=7 if not trial and name=='stop' else -1
                vec.append(f'1 8 {len(cases)} 0 0 0')
                for j,v in enumerate(frame):
                    if not trial and j==len(prefix):
                        vec.append(f'4 8 {gap} 0 0 0')
                    vec.append(f'2 8 0 {int(j==bad)} {v:x} 0')
                vec.append('3 8 1500 0 0 0')
                cases.append(dict(words=64,name=name,raw=frame.hex(),payload=p.hex(),
                                  bad=bad,tail=1500,kind=0,cut=0,first=not trial,
                                  gap=0 if trial else gap,split=len(prefix),seq=int(ok),
                                  forward=bool(ok and (not trial or not delivered))))
            vec.append('0 8 32 16 1000000 0')
    return cases,vec


def main():
    out=Path(tempfile.mkdtemp(dir=ROOT/'runs',prefix='transaction-gap-'))
    bench=out/'limits_tb.sv'
    s=(HERE/'transaction_tb.sv').read_text()
    bench.write_text(s.replace('        default:', '        4: clocks(n);\n        default:'))
    cases,vec=generate()
    simulate(out,cases,vec,bench,dict(generator=digest(Path(__file__))))
    rows=(out/'events.txt').read_text().splitlines()
    expected=list(replay(cases))
    (out/'model.txt').write_text('\n'.join(expected)+'\n')
    assert rows==expected
    blocks=[]
    for row in rows:
        tag,*args=row.split()
        if tag=='B':
            blocks.append(dict(P=[],E=[],H=[]))
        else:
            blocks[-1][tag].append(tuple(map(int,args)))
    for c,b in zip(cases,blocks,strict=True):
        ack,spi=observe(c,b)
        if c['first']:
            if spi:
                assert b['P'][0][0]>=(c['split']+21)*160+c['gap']
            print(c['name'],c['gap'],ack.hex(),len(spi))
    print('PASS adjacent',len(blocks),'windows')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    main()
