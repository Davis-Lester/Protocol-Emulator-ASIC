"""Replay identical UART and abort stimuli against the unmodified cycle model."""
from pathlib import Path
import json
import sys
from .rtl import vectors
from .link import Link, wave


def replay(cases):
    for idx,c in enumerate(cases):
        if c['first']:
            e=Link('forward_drain' if c['words']==56 else 'transaction').engine
        yield f'B {idx}'
        prev=(90,66)
        kind=c['kind']
        levels=list(wave(bytes.fromhex(c['raw']),c['bad']))+[1]*c['tail']
        if c.get("gap"):
            offset=160*c["split"]
            levels[offset:offset]=[1]*c["gap"]
        for t,level in enumerate(levels,1):
            hit=t==c['cut']
            if hit and kind==1:
                yield f'H {t}'
            r=e.tick((level<<2)|(((t//7)&1)<<5),stop=hit and kind==1,
                     reset=hit and kind==2,ena=not (kind==3 and t>=c['cut']))
            state=(r.uio_oe,r.uio_out & r.uio_oe)
            if state!=prev:
                yield 'P %d %d %d'%(t,*state)
                prev=state
            assert not r.fault
        yield f'E {len(levels)} {e.loop_count}'


if __name__=='__main__':
    folder=Path(sys.argv[1])
    cases,_=vectors()
    assert cases==json.loads((folder/'cases.json').read_text())
    with (folder/'model.txt').open('w') as f:
        for row in replay(cases):
            print(row,file=f)
    print('model replay complete',len(cases))
