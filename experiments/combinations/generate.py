"""Deterministic, bounded instruction-mix tests for the storage ASIC."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from random import Random
import json
from experiments.full_crc.study import CyclicPlayback
from experiments.minimal_delay.model import compile_image
from experiments.full_duplex_isa.model import Profile
from experiments.store_rtl.vectors import Frames

BASE = 0xDACE0000
GL = [*range(12), 20, 25, 30, 35, 48, 53, 58, 63]
FAMILY = ['gpio', 'fold', 'store', 'queue-store']


def program(i):
    r = Random(BASE+i)
    k, j = i%4, i//4
    level = r.randrange(2)
    pins = 0xfb | level << 2
    edge = lambda: r.choice((0, 1, 127, 128, 254, 255, r.randrange(256)))
    p = r.choice([0, 1, 7])
    mask = 1 << p
    out = lambda: f'OUT {mask},{r.randrange(2)*mask}'
    data = r.randbytes([1, 3, 4, 5, 8, 15, 16][j%7]) if k >= 2 else b''
    profile = Profile(mode=j%4, msb=bool((j//4)%2), half_period=[3,4,7,13][(j+j//4)%4]) if k==3 else None
    abort = ['stop','reset','deselect'][j%3] if j<6 else None
    lines = [out(), f'OE {mask},{mask}']
    if abort:
        lines += ['DELAY 540']
    if k == 3:
        n = [1, 4, 8, 10][(j*3+j//4)%4]
        lines += [f'EVENT_TIMEOUT {r.choice([1,2,7,255])}', 'EVENT_WAIT 1',
                  'BR_EVENT 8,expired', out(), 'expired:', 'EVENT_ACK 8',
                  'EVENT_TIMEOUT 0', 'GET_TX 1', f'FOLD {r.choice([0,1,7])}', 'XFER_PUT']
        for _ in range(n-1):
            lines += r.choice([[f'XFER_IMM {edge()}'], ['GET_TX 1','XFER_PUT'],
                               [f'XOR_RX_IMM {edge()}','XFER_RX']])
        lines += ['XFER_COUNT 0','MOV_RX_TX',f'TXBIT {p},0',f'LOOP {n}', 'drain:',
                  'EVENT_WAIT 1','XFER_POP','MOV_RX_TX',f'TXBIT {p},1','DJNZ drain',
                  'XFER_DRAIN','BR_EVENT 4,ready',out(),'ready:']
    elif k == 2:
        lines += [f'LOOP {len(data)+r.randint(1,4)}','wrap:', 'GET_TX 1',
                  f'FOLD {r.choice([0,1,2,31])}', f'TXBIT {p},{j%2}',
                  'DJNZ wrap', 'CRC_INIT 1', 'CRC_FEED 1', 'CRC_STEP', f'CRC_TX {j%2}']
    elif k == 1:
        lines += [f'LOAD_TX {255 if j==7 else edge()}', 'CALL sub',
                  'MOV_RX_TX', f'TXBIT {p},1', 'CALL sub']
    else:
        lines += [f'WAIT 2,{level},1', f'LOOP {r.choice([1,2,3,255])}', 'loop:',
                  'RXBIT 2,1', out(), 'DJNZ loop', f'BRPIN 2,{j%2},skip',
                  f'DELAY {65535 if j==6 else r.randint(1,12)}','skip:']
        if j==6:
            lines += ['DELAY 65535']
    if abort and k != 3:
        lines += ['DELAY 130']
    # Permute independent legal operations, including pin release and reacquisition.
    options = [out(),f'LOAD_TX {edge()}',f'XOR_RX_IMM {edge()}',f'RXBIT 2,{j%2}',
               'MOV_RX_TX', 'CLEAR_RX', f'TXBIT {p},{j%2}', 'DELAY 1',
               f'FOLD {r.choice([0,1,2,17,255])}', 'CRC_FEED_IMM '+str(edge()),
               f'OE {mask},0',f'OE {mask},{mask}',f'DELAY {r.randint(1,31)}']
    r.shuffle(options)
    lines += options[:r.randint(4,10)]
    lines += [f'OE {mask},0', f'LOAD_TX {edge()}', f'OE {mask},{mask}', f'TXBIT {p},1',
              f'BRRX {edge()},tail', 'DELAY 2', 'tail:', f'OUT {mask},{mask}', 'DELAY 1']
    if j==15:
        lines += ['JMP final']
        lines += ['DELAY 1']*(63-sum(not x.endswith(':') for x in lines))
        lines += ['final:']
    lines += ['HALT']
    if k==1:
        sub = ['sub:',f'FOLD {65535 if j==7 else r.choice([0,1,3,8,127])}',out(),'RET']
        if j==15:
            lines[lines.index('JMP final')+1:lines.index('JMP final')+4]=sub
        else:
            lines += sub
    asm='\n'.join(lines)+'\n'
    words=compile_image(asm)
    names=[s.split()[0] for s in lines if not s.endswith(':')]
    assert len(names)==len(words)<=64
    return dict(seed=BASE+i,index=i,family=FAMILY[k],asm=asm,words=words,names=names,
                pins=pins,data=data.hex(),profile=profile.pack().hex() if profile else '',
                abort=abort,cut=560+r.randrange(25))


def oracle(case,abort):
    e=CyclicPlayback()
    if case['profile']:
        e.configure(Profile.unpack(bytes.fromhex(case['profile'])))
    e.load_program(case['words'])
    for _ in range(3):
        e.tick(case['pins'])
    e.start()
    data=bytes.fromhex(case['data'])
    if data:
        e.size=e.valid_count=e.saved_length=e.remaining=len(data)
        e.storage[:len(data)]=data
    def state():
        return int(e.running)<<16 | e.uio_oe<<8 | (e.uio_out & e.uio_oe)
    changes=[(0,state())]
    ops=[]
    for t in range(1,160001):
        if abort and t==case['cut']:
            assert e.running
            row=e.tick(case['pins'],stop=abort=='stop',reset=abort=='reset',ena=abort!='deselect')
        else:
            row=e.tick(case['pins'])
        assert not row.fault,(case['index'],row)
        if row.retired:
            ops.append(case['names'][row.pc_before])
        s=state()
        if s!=changes[-1][1]:
            changes.append((t,s))
        if not e.running:
            assert s==0 and (abort or ops[-1]=='HALT')
            return changes,ops
    raise AssertionError('cycle bound')


def generate(out,ids):
    f=Frames(True)
    cases=[]; expected=[]; launches=[]; counts=Counter(); pairs=Counter()
    for i in ids:
        case=program(i)
        cases.append(case)
        for abort in ([case['abort'],None] if case['abort'] else [None]):
            changes,ops=oracle(case,abort)
            counts.update(ops)
            pairs.update(a+'->'+b for a,b in zip(ops,ops[1:]))
            duration=changes[-1][0]
            launches.append(dict(index=i,abort=abort,duration=duration))
            expected.extend((len(launches),t,s) for t,s in changes)
            f.add(4,data=case['pins'])
            f.install(case['words'])
            if case['profile']:
                block=bytes.fromhex(case['profile'])
                for j in range(3):
                    f.command(24+j,block[4*j:4*j+4])
            if case['data']:
                data=bytes.fromhex(case['data'])
                f.host.load(data)
                f.state(2,len(data))
                f.host.play(len(data),cyclic=True)
            else:
                f.command(6)
            if abort in ('reset','deselect'):
                f.add(1,duration-1,1)
                f.add(2 if abort=='reset' else 3)
                f.version=1
            else:
                if abort:
                    f.add(1,duration-251,1)
                else:
                    f.add(1,max(300,duration+3))
                f.command(1)
                if case['data']:
                    f.state(2,len(data))
                if case['profile']:
                    f.command(27)
    assert len({tuple(c['words']) for c in cases})==len(ids)
    stats=dict(ids=ids,distinct=len(cases),sizes=[len(c['words']) for c in cases],
               launches=launches,commands=sum(x.startswith('0 ') for x in f.rows),
               run_clocks=sum(x['duration'] for x in launches),ops=counts,pairs=pairs,
               changes=len(expected))
    for name,obj in [('cases',cases),('stats',stats)]:
        (out/(name+'.json')).write_text(json.dumps(obj,indent=2))
    (out/'cases.vec').write_text('\n'.join(f.rows)+'\n')
    (out/'expected.txt').write_text(''.join('%d %d %d\n'%x for x in expected))
    return stats
