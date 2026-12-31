"""Check provenance, cycle equivalence, independent pin decoding and abort prefixes."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys

from .bench import decode
from .rtl import HERE, vectors
from .link import ROOT, image, expected_ack, Sender


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify(folder):
    meta=json.loads((folder/'report.json').read_text())
    assert meta['passed'] and all(row[1]==0 for row in meta['commands'])
    assert digest(HERE/'rtl.py')==meta['generator']
    for name,h in meta['files'].items():
        path=folder/name
        if name.endswith('.v'):
            path=ROOT/'src'/name
        elif name.endswith('.asm'):
            path=ROOT/'programs'/name
        elif name.endswith('.sv'):
            path=HERE/name
        elif name=='bench.py':
            path=HERE/name
        assert digest(path)==h, path
    cases,vec=vectors()
    assert cases==json.loads((folder/'cases.json').read_text())
    assert vec==(folder/'bench.vec').read_text().splitlines()
    words=sha256(b''.join(w.to_bytes(3,'big') for w in image())).hexdigest()
    assert words=='96cf3c8746cbed6771072f72f10767808da747826a67258290bcbf7fd784559a'
    events=(folder/'events.txt').read_text().splitlines()
    model=(folder/'model.txt').read_text().splitlines()
    for n,(a,b) in enumerate(zip(events,model,strict=True)):
        assert a==b,(n,a,b)
    blocks=[]
    for line in events:
        tag,*args=line.split()
        values=tuple(map(int,args))
        if tag=='B':
            assert values==(len(blocks),)
            blocks.append(dict(P=[],H=[],E=[]))
        else:
            blocks[-1][tag].append(values)
    return cases,blocks,words


def observe(c,block):
    [(duration,state)]=block['E']
    assert duration==160*len(bytes.fromhex(c['raw']))+c['tail']+c.get('gap',0)
    assert block['H']==([(c['cut'],)] if c['kind']==1 else [])
    events=block['P']
    assert all(mask==90 for t,mask,v in events)
    uart,spi=decode([(0,66)]+[(t,v) for t,_,v in events],16,3)
    p=bytes.fromhex(c['payload'])
    ack=bytes(v for _,v in uart)
    sent=bytes(v for _,v in spi)
    assert ack==(expected_ack(c['seq'],p) if c['seq'] else b'')
    assert sent==(p if c['forward'] else b'')
    if uart:
        assert uart[-1][0]+159<=duration
        assert state==(1 if c['seq']==1 else 3)
        assert not spi or spi[-1][0]+48<uart[0][0]
    return ack,sent


def interruption(c,block,complete):
    cut=c['cut']
    assert block['H']==([(cut,)] if c['kind']==1 else [])
    assert block['P']==[x for x in complete['P'] if x[0]<cut]+[(cut,0,0)]
    old=66
    frames=bits=0
    ack_start=None
    for t,mask,v in block['P'][:-1]:
        if not old&64 and v&64:
            assert bits==8
            bits=0
            frames+=1
        if not old&8 and v&8:
            bits+=1
        if not v&2 and ack_start is None:
            ack_start=t
        old=v
    assert not ack_start or cut-ack_start<480
    return dict(kind=c['kind'],cut=cut,frames=frames,partial_bits=bits,
                active=not bool(old&64),ack_clocks=cut-ack_start if ack_start else 0)


def check(folder):
    cases,blocks,words=verify(folder)
    score_cases(folder,cases,blocks,words)


def score_cases(folder,cases,blocks,words):
    sender=Sender()
    script=Counter()
    cuts=[]
    for i,(c,block) in enumerate(zip(cases,blocks,strict=True)):
        if c['kind']:
            assert cases[i+1]['name']=='replay'
            cuts.append(interruption(c,block,blocks[i+1]))
            continue
        ack,sent=observe(c,block)
        if c['name']=='script':
            p=bytes.fromhex(c['payload'])
            if sender.pending is None:
                assert c['transaction']==script['completed']
                sender.begin(p)
            assert sender.pending==p and sender.seq==1+c['transaction']%2
            raw=sender.transmit()
            f=c['fault']
            if f=='request_loss':
                raw=b''
            elif f=='bad_request':
                raw=raw[:-1]+bytes([raw[-1]^1])
            assert raw.hex()==c['raw']
            if f=='ack_loss':
                ack=b''
            elif f=='bad_ack':
                ack=bytes([ack[0]^1])+ack[1:]
            ok=sender.receive(ack)
            assert ok==(f=='ok')
            script['completed']+=ok
            script['spi']+=len(sent)
            script['clocks']+=block['E'][0][0]
            script['attempts']+=1
            script[f]+=1
    assert sender.pending is None and script['completed']==128
    assert (script['attempts'],script['spi'],script['clocks'])==(288,1088,945904)
    assert len(cuts)==21
    assert all([{k:v for k,v in x.items() if k!='kind'} for x in cuts if x['kind']==kind]==
               [{k:v for k,v in x.items() if k!='kind'} for x in cuts[:7]] for kind in (2,3))
    # Mutations must fail the independent scoreboard, even without the model.
    for name,field,value in [('valid','seq',2),('duplicate','forward',True),
                             ('conflict','forward',True),('stale','forward',False)]:
        i=next(i for i,c in enumerate(cases) if c['name']==name)
        try:
            observe(dict(cases[i],**{field:value}),blocks[i])
        except AssertionError:
            continue
        raise AssertionError('undetected mutation '+name)
    results=dict(words_sha256=words,counts=Counter(c['name'] for c in cases),script=script,
                 cuts=cuts,changes=sum(len(b['P']) for b in blocks),windows=len(cases))
    (folder/'results.json').write_text(json.dumps(results,indent=2))
    print('PASS',results['windows'],'windows',results['changes'],'pin changes',script)
    for row in cuts[:7]:
        print(row)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    check(Path(sys.argv[1]))
