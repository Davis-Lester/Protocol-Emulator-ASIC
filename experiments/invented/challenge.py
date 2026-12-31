"""Exact model trace plus independent acceptance against the frozen spec."""
from pathlib import Path
from hashlib import sha256
from collections import defaultdict
import json
from random import Random
from experiments.full_crc.study import play
from experiments.minimal_delay.model import compile_image, Minimal
from experiments.store_rtl.vectors import Frames
from . import peer

HERE=Path(__file__).parent


def generate(out):
    digest=sha256((HERE/'SPEC.md').read_text().encode()).hexdigest()
    assert digest=='6e4d77f52563098ea30a1bb072ed9c4c7c6be39e597ebec44d6bd9df42f6e7f5'
    f=Frames(True)
    launches=[]
    changes=[]
    images={}
    values=list(range(256))
    Random(0xDACE2803).shuffle(values)
    for name in ('kite','rill','tern'):
        words=compile_image((HERE/(name+'.asm')).read_text())
        assert len(words)<=64
        binary=b''.join(w.to_bytes(3,'big') for w in words)
        images[name]=dict(words=len(words),sha256=sha256(binary).hexdigest())
        (out/(name+'.hex')).write_text(''.join(f'{w:06x}\n' for w in words))
        f.install(words)
        for j in range(16 if name=='kite' else 1):
            data=bytes(values[16*j:16*j+16]) if name=='kite' else b''
            if data:
                f.host.load(data)
                f.state(2,len(data))
                f.host.play(len(data),cyclic=True)
                engine=play(words,data)
            else:
                engine=Minimal()
                engine.load_program(words)
                engine.start()
                f.command(6)
            index=len(launches)+1
            changes.append((index,0,65536))
            t=0
            def tick(pins=0,stop=False):
                nonlocal t
                t+=1
                r=engine.tick(pins,stop=stop)
                assert not r.fault and t<500000,(name,t,r)
                v=(int(r.running)<<16)|(r.uio_oe<<8)|(r.uio_oe&r.uio_out)
                if v!=changes[-1][-1]:
                    changes.append((index,t,v))
            if data:
                while engine.running:
                    tick()
                f.add(1,t+20,0)
                f.command(1)
                f.state(2,len(data))
            else:
                f.add(1,340,1)
                for _ in range(340):
                    tick()
                for n,oe,pins in getattr(peer,name)()[0]:
                    f.add(5,n,oe,pins)
                    for _ in range(n):
                        tick(pins)
                assert engine.running
                f.command(1)
                for _ in range(250):
                    tick()
                tick(stop=True)
            launches.append(dict(protocol=name,data=data.hex(),duration=t))
    (out/'cases.vec').write_text('\n'.join(f.rows)+'\n')
    (out/'expected.txt').write_text(''.join('%d %d %d\n'%x for x in changes))
    stats=dict(spec=digest,images=images,launches=launches,commands=sum(s.startswith('0 ') for s in f.rows))
    (out/'stats.json').write_text(json.dumps(stats,indent=2))
    return stats


def score(out,stats,model=False):
    records=defaultdict(list)
    expected=(out/'expected.txt').read_text()
    text=expected if model else (out/'trace.txt').read_text()
    for line in text.splitlines():
        i,t,v=map(int,line.split())
        records[i].append((t,v))
    assert set(records)==set(range(1,19))
    controls=[]
    def reject(label,fn,*args):
        try:
            fn(*args)
        except AssertionError:
            controls.append(label)
            return
        raise AssertionError('missed mutation '+label)
    values=[]
    for i in range(1,17):
        rows=records[i]
        data=bytes.fromhex(stats['launches'][i-1]['data'])
        values.extend(data)
        parts=peer.pulses(rows,128)
        peer.kite_check(parts,data)
        assert rows[-1][0]-parts[-1][1]>=12
        if i==1:
            reject('missing',peer.kite_check,parts[:-1],data)
            for k,label in [(0,'digit'),(4,'delimiter'),(8,'check')]:
                bad=parts.copy()
                a,b=bad[k]
                bad[k]=(a,b+(1 if not k else -16 if b-a in [114,73] else 16))
                reject(label,peer.kite_check,bad,data)
    assert sorted(values)==list(range(256))
    _,good,errors=peer.rill()
    pulses=peer.pulses(records[17],8)
    latency=peer.rill_check(pulses,good)
    reject('challenge',peer.rill_check,pulses,[(good[0][0],good[0][1]^1)]+good[1:])
    reject('extra reply',peer.rill_check,pulses+pulses[:3],good)
    _,req,_=peer.tern()
    turn=peer.tern_check(records[18],req)
    wrong=records[18].copy()
    a,v=wrong[1]
    wrong[1]=(a,v^256)
    reject('ownership',peer.tern_check,wrong,req)
    wrong[1]=(a-16,v)
    reject('early',peer.tern_check,wrong,req)
    assert text==expected,'pin record disagrees with cycle model'
    return dict(changes=len(text.splitlines()),kite=len(values),rill=len(good),
                timeouts=len(errors),reply_latency=latency,tern=len(req),
                ack=sum(x in peer.ACK for _,x in req),turnaround=turn,controls=controls)
