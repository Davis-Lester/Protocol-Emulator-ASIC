"""Cross-check committed measurements and exercise changed inputs without host service."""
from collections import Counter
from .study import run, ROOT, DATA, program, QueuedEngine, assemble, json, sys
from .oracle import check


def reject(fn):
    try:
        fn()
    except AssertionError:
        return
    raise AssertionError('negative control accepted')


def receiver(trace, corrupt=False):
    rx=QueuedEngine()
    rx.load_program(assemble((ROOT.parents[1]/'programs/ps2_rx.asm').read_text(),isa=2))
    rx.start()
    changes=dict(trace['edges'])
    level=255
    for t in range(trace['cycles']+8):
        level=changes.get(t,level)
        # Invert only the ninth falling edge after start (parity).
        rx.tick(level ^ (8 if corrupt and 39000<=t<41000 else 0))
        if rx.fault:
            break
    if corrupt:
        assert rx.trap_code==0x82 and not rx.rx_fifo
    else:
        assert not rx.fault and list(rx.rx_fifo)==[0x5a]


def assess(full=False):
    result={}
    for k,tx in DATA.items():
        actual=run(k,fast=not full)
        want=dict(dali=[254,128],onewire=1,sent=[1,2,3,4,5,6]).get(k,tx)
        check(k,actual,want)
        edges=actual.pop('edges')
        stats=dict(actual,us=actual['cycles']/50,transitions=len(edges))
        actual['edges']=edges
        if full:
            assert actual==run(k,fast=True)
        # Remove an internal transition and require the wire oracle to fail.
        reject(lambda: check(k,dict(actual,edges=edges[:4]+edges[5:]),want))
        if k=='ps2':
            receiver(actual)
            receiver(actual,True)
        result[k]=stats
    sweeps=Counter()
    for i in range(256):
        a=[i,i^255,(i*73)&255]
        check('ws2812',run('ws2812',tx=a,fast=True),a)
        sweeps['ws2812']+=1
        d=[0xfe,i]
        check('dali',run('dali',tx=[v^255 for v in d],fast=True),d)
        sweeps['dali']+=1
        n=[i,i^255,i^0x55,i^0xaa]
        check('nec',run('nec',tx=n,fast=True),n)
        sweeps['nec']+=1
        total=0x92+i+0x37
        lin=[0x92,i,0x37,255-((total&255)+(total>>8))]
        check('lin',run('lin',tx=lin,fast=True),lin)
        sweeps['lin']+=1
        digits=[i>>4,i&15,0,15,5,10]
        check('sent',run('sent',payload=digits,fast=True),digits)
        sweeps['sent']+=1
    for byte in [0,1,0x55,0xaa,0x7f,0x80,0xfe,255]:
        pair=[byte,1^(byte.bit_count()&1)]
        check('ps2',run('ps2',tx=pair),pair)
        sweeps['ps2']+=1
    check('onewire',run('onewire',power=0),0)
    check('onewire',run('onewire',present=False),None)
    sweeps['onewire']=2
    return dict(images=result,additional_cases=sweeps)


if __name__=='__main__':
    assert __debug__
    print(json.dumps(assess('--full' in sys.argv),indent=2))
