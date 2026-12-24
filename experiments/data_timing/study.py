"""Compare identical external payloads and the original independent wire contracts."""
from hashlib import sha256
from pathlib import Path
import json
from experiments.seven import study as old
from experiments.seven.oracle import check
from experiments.dynamic_sent import study as sent
from experiments.dynamic_sent.verify import period
from .extension import Proposed, QueuedEngine, assemble, compile_image

ROOT=Path(__file__).parent
CASES=dict(sent=[0x123456,0xffffff,0,0xabcdef],compact=[0x123,0xabc],
           ws2812=old.DATA['ws2812'],nec=old.DATA['nec'],dali=[254,128])


def program(k,arm):
    if arm=='rc1':
        return sent.image('full' if k=='sent' else k) if k in ('compact','sent') else old.program(k,())
    if arm in ('software','short'):
        return assemble((ROOT/(k+('_rc1.asm' if arm=='software' else '_short.asm'))).read_text(),isa=2)
    return compile_image((ROOT/(k+'.asm')).read_text())


def run(k,arm,values,fast=True,feedback=True,*,custom=None):
    engine=Proposed() if arm=='proposed' else QueuedEngine()
    if custom is None:
        words=program(k,arm)
    else:
        engine,words,transform=custom
    engine.load_program(words)
    writes={}
    bridge=k in ('sent','compact')
    if bridge:
        packets=[sent.encode('full' if k=='sent' else k,v) for v in values]
        preload=packets[0] if k=='sent' else b''.join(packets)
        start=2850
        if k=='sent':
            for prev,packet in zip(values,packets[1:]):
                writes[start+20000]=packet
                start+=period(prev)
    else:
        invert=k=='dali' or (k=='nec' and arm=='software')
        preload=bytes(v^255 if invert else v for v in values)
    engine.write_tx_burst(transform(preload) if custom else preload)
    engine.start()
    t=retired=mask=0
    prev=255
    edges=[]
    reads=[]
    while t<20000000:
        if t in writes:
            engine.write_tx_burst(writes.pop(t))
        r=engine.tick(prev if feedback else 255)
        assert not r.fault,(k,arm,t,r)
        mask|=r.uio_oe
        line=r.uio_out | (255^r.uio_oe)
        if (line^prev)&1:
            edges.append((t,line&1))
        prev=line
        retired+=int(r.retired)
        t+=1
        if not r.running:
            assert not bridge
            break
        if r.word>>20==8:
            if r.retired:
                reads.append(t-1)
            elif not writes and not engine.tx_fifo:
                assert bridge
                break
        # Only skip stable interior cycles of plain delay or timed instruction.
        delay=r.word>>20==3 or (r.word>>20==9 and (r.word>>16)&15)
        if fast and delay and not r.retired and engine._remaining>4:
            skip=min(engine._remaining-3,min(writes,default=20000000)-t)
            engine._remaining-=skip
            engine.cycle+=skip
            t+=skip
    else:
        raise AssertionError('watchdog')
    assert not writes and not engine.tx_fifo
    if bridge:
        result=dict(waiting=True,fault=0,left=0,edges=edges)
        assert sent.validate(result,values)==list(map(period,values))
    else:
        check(k,dict(edges=edges,cycles=t),values)
    return dict(words=len(words),sha256=sha256(b''.join(w.to_bytes(3,'big') for w in words)).hexdigest(),
                cycles=t,retired=retired,oe=mask,reads=reads),edges


def compare(k,values):
    result={}
    for arm in ['rc1','proposed']+(['software'] if k in ('nec','dali') else [])+(['short'] if k=='nec' else []):
        r,edges=run(k,arm,values,feedback=arm!='proposed')
        if arm=='rc1':
            ref=edges
        else:
            assert [v for _,v in ref]==[v for _,v in edges]
            r['max_edge_delta']=max(abs(a-b) for (a,_),(b,_) in zip(ref,edges))
            if arm in ('proposed','short'):
                assert ref==edges,(k,ref[:8],edges[:8])
        result[arm]=r
    return result


if __name__=='__main__':
    for k,v in CASES.items():
        print(k,compare(k,v))
