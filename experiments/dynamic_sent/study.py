"""SENT on RC1, no queue or timed peripheral enabled."""
from pathlib import Path
from hashlib import sha256
from tools.assembler import assemble, disassemble
from experiments.full_duplex_isa.model import QueuedEngine
from experiments.seven.oracle import check

ROOT=Path(__file__).parent


def digits(v):
    assert 0<=v<1<<24
    return [(v>>i)&15 for i in range(20,-1,-4)]


def encode(mode,v):
    if mode=='full':
        return v.to_bytes(3,'big')
    assert mode=='compact' and 0<=v<4096
    table=[0,13,7,10,14,3,9,4,1,12,6,11,15,2,8,5]
    c=5
    for n in digits(v):
        c=table[c]^n
    return ((v<<4)|table[c]).to_bytes(2,'big')


def image(mode):
    src=(ROOT/(mode+'.asm')).read_text()
    w=assemble(src,isa=2)
    assert w==assemble(disassemble(w,isa=2),isa=2)
    return w


def run(mode,preload,writes=None,*,fast=False,feedback=True,limit=150000):
    writes=dict(writes or {})
    words=image(mode)
    e=QueuedEngine()
    e.load_program(words)
    e.write_tx_burst(preload)
    e.start()
    prev=255
    edges=[]
    gets=[]
    t=retired=0
    while t<limit:
        if t in writes:
            e.write_tx_burst(writes.pop(t))
        row=e.tick(prev if feedback else 255)
        level=row.uio_out | (255^row.uio_oe)
        if (level^prev)&1:
            edges.append((t,level&1))
        prev=level
        if row.fault:
            break
        assert row.uio_oe==(0 if not t else 15 if mode=='full' else 3)
        retired+=row.retired
        if row.word>>20==8:
            if row.retired:
                gets.append(t)
            elif not writes and not e.tx_fifo:
                break
        t+=1
        # Constant DELAY interiors only. Preserve synchronizer settling,
        # every FIFO write and the actual final instruction retirement.
        if fast and row.word>>20==3 and not row.retired and e._remaining>4:
            skip=min(e._remaining-3,min(writes,default=limit)-t)
            e.cycle+=skip
            e._remaining-=skip
            t+=skip
    assert t<limit
    return dict(edges=edges,gets=gets,cycles=t+1,fault=int(row.fault),retired=retired,
                left=len(e.tx_fifo),waiting=bool(e.running and not row.retired))


def validate(result,values):
    assert result['waiting'] and not result['fault'] and not result['left']
    edges=result['edges']
    assert len(edges)==20*len(values)
    periods=[]
    for i,v in enumerate(values):
        frame=edges[20*i:20*i+20]
        assert [b for _,b in frame]==[0,1]*10
        check('sent',{'edges':frame},digits(v))
        periods.append(frame[-2][0]-frame[0][0]+3600)
        if i:
            assert frame[0][0]-edges[20*i-2][0]==3600
    return periods
