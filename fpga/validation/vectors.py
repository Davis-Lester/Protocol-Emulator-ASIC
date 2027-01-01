"""Build F5 stimulus and immutable public-pin expectations from reviewed runs."""
from array import array
from collections import defaultdict
from hashlib import sha256
from itertools import groupby
from pathlib import Path
from json import loads

BASE='cd0ee558502e92863050afbb81aa2e70c6501ccb'
SOURCES={
 'wire':('invented-wire/runs/wire-gl-0ibj3jh_', 'cases.vec trace.txt phases.txt',
 '95aa7c37e7315f3596f5f6555df088512939888ef038f2ecc0785bf1ab9d4f6c d15358919ac5650ffa670a3335ed63de8cfcaea7cf50ddb76a69a104b79426b5 f63b1844967de82b9379f5e37eeb3b44d14fb8a1a82c53e9ec63f419d82c1688'),
 'mix':('program-combinations/runs/mix-rtl-xml3ny61','cases.vec trace.txt stats.json',
 'c5ac58e7be038620890363303f22c75eb15e2246cddc8c08478c3511d45406be c94b8cc7518567c1ee6c7ae6b85e5a7280abfc6f4326185d4d20890c6bcd754e ba1e24f3fec7b6e9d72932ce92fd74d0c29ed240009901e8d9893d6eeeeb5830'),
 'policy':('transaction-integration/runs/transaction-gl-swap-5176wawr','bench.vec events.txt',
 '86cd4b0d2177dc8244e0282178221cbaed5d34fa712b47a297b2c87bde20da93 ae5635e78e82fe53ce543b43bafaf2c2c6a183873c08d84c58903ec7dd0c1b25'),
 'main':('transaction-gl/runs/transaction-gl-main-8mxck60i','bench.vec events.txt',
 'c6fa240846f9d4b15a1580616d75946228c2293440cca5fb244e5f9f70b5af57 a4430f0c6e016a8f186ed73e46ef56747d4edc3cf4c4db88632bf762244ee14d'),
 'gap':('transaction-gl/runs/transaction-gl-gap-773kznwl','bench.vec events.txt',
 '74658ebc6891b76019d351120e9b3248b07e1d9f591a5ca042efad598e99a377 a88c21e2f1b7eeaa5ea75acddac89f32c897f2ec19715dfefe9d0eff76a2077b')}


def read(ref,key):
    path,names,hashes=SOURCES[key]
    values=[]
    # Verify the captured bytes before text mode normalizes line endings.
    for n,h in zip(names.split(),hashes.split(),strict=True):
        p=ref/path/n
        assert sha256(p.read_bytes()).hexdigest()==h,(key,n)
        values.append(p.read_text())
    rows=[]
    for line in values[0].splitlines():
        a,b,c,d,e,f=line.split()
        rows.append((int(a),int(b),int(c),int(d),int(e,16),int(f,16)))
    return rows,*values[1:]


class Batch:
    def __init__(self,name,peer=255):
        self.name=name
        self.words=array('H')
        self.events=[]
        self.peer=peer
        self.start=None
        self.emit(14)

    def emit(self,n,value=None):
        assert n>=0
        self.words.extend(array('H',[4|(self.peer<<4) if value is None else value])*n)

    def host(self,row,transaction=False):
        _,h,n,req,data,reply=row
        op=data>>(n-8)
        accept=len(self.words)+(2*req-1)*h+3
        if op in (6,38):
            self.start=accept
            if transaction:
                self.events.append((accept,0x15a42))
        if op==1 and transaction and self.events and self.events[-1][1]:
            self.events.append((accept,0))
        for j in reversed(range(n)):
            lo=(self.peer<<4)|(((data>>j)&1)<<1)
            self.emit(h,lo)
            self.emit(h,lo|1|(((reply>>j)&1)<<3))
        self.emit(h,self.peer<<4)
        self.emit(h)

    def tokens(self):
        words=[]
        for v,run in groupby(self.words):
            n=sum(1 for _ in run)
            while n:
                size=min(n,65535)
                words.append(size<<16|v)
                n-=size
        words.append(0)
        return words


def pin_runs(ref,key):
    rows,text,extra=read(ref,key)
    changes=defaultdict(list)
    for line in text.splitlines():
        i,t,s=map(int,line.split())
        changes[i].append((t,s))
    if key=='wire':
        parts=[(1,rows)]
        starts=[int(x.split()[-1]) for x in extra.splitlines() if x.startswith('LAUNCH')]
    else:
        offsets=[i for i,r in enumerate(rows) if r[0]==4]+[len(rows)]
        parts=[(i+1,rows[a:b]) for i,(a,b) in enumerate(zip(offsets,offsets[1:]))
               if loads(extra)['launches'][i]['abort']!='deselect']
        assert len(parts)==80
    for first in range(0,len(parts),8):
        b=Batch('invented' if key=='wire' else 'mix-%02d'%(first//8),0)
        fresh=True
        for num,part in parts[first:first+8]:
            probe=True
            for row in part:
                tag,h,n,k,data,expected=row
                if tag==0:
                    if probe:
                        assert data==0xc0000000000 and expected in (0x201ff,0x202ff)
                        row=(*row[:5],0x201ff if fresh else 0x202ff)
                        probe=False
                        fresh=False
                    b.host(row)
                    if data>>(n-8) in (6,38):
                        if key=='wire':
                            assert b.start==starts[num-1]
                        for t,s in changes[num]:
                            b.events.append((b.start+t,s))
                        num+=1
                elif tag==1:
                    b.emit(b.start+n-len(b.words))
                elif tag==4:
                    b.peer=data
                    b.emit(8)
                elif tag==5:
                    b.peer=data
                    b.emit(n,4|(data<<4)|(0x4000 if k==81 else 0))
                else:
                    assert tag==2 and b.events[-1]==(len(b.words)+1,0)
                    # Synchronous FPGA fixture masks outputs at assertion before the cut edge.
                    b.emit(1)
                    b.emit(11,0x2004)
                    b.emit(10)
                    fresh=True
        b.emit(16)
        if key=='wire':
            assert len(b.events)==7205 and len(b.words)==742605
        yield b


def transactions(ref,key):
    rows,text=read(ref,key)
    changes=defaultdict(list)
    duration={}
    for line in text.splitlines():
        kind,*args=line.split()
        if kind=='B':
            i=int(args[0])
        elif kind=='P':
            t,oe,v=map(int,args)
            changes[i].append((t,(65536 if oe else 0)|(oe<<8)|v))
        elif kind=='E':
            duration[i]=int(args[0])
    if key=='main':
        # Cut only at complete stop-and-wait pairs. Each new session starts with seq 01.
        pos={r[2]:i for i,r in enumerate(rows) if r[0]==1}
        init=rows[:pos[0]]
        assert len(init)==82
        stop=(0,8,32,16,0x1000000,0)
        groups=[]
        for a,z in [(0,106),(106,213),(213,277),(277,349),(349,421),(421,493),(493,565)]:
            groups.append((f'tx-{a}-{z-1}',init+rows[pos[a]:pos[z]]+[stop]))
        groups.append(('tx-565-594',init+rows[pos[565]:pos[594]+23]+[stop]))
        for a in range(595,616,3):
            groups.append((f'reset-{a}',init+rows[pos[a]:pos[a+2]+23]+[stop]))
    else:
        groups=[(key,rows)]
    for name,group in groups:
        b=Batch(name)
        for row in group:
            tag,h,n,k,data,expected=row
            if tag==0:
                b.host(row,True)
            elif tag==1:
                origin=len(b.words)
                window=n
                cut=data
                interrupt=k
            elif tag==2:
                for bit in [0,*((data>>j)&1 for j in range(8)),1-k]:
                    b.emit(16,4|((251|(bit<<2))<<4))
            elif tag==4:
                b.emit(n)
            elif tag==3:
                b.emit(n)
                assert len(b.words)-origin==duration[window]
                for t,s in changes[window]:
                    b.events.append((origin+t,s))
                if interrupt==1:
                    cmd=Batch('stop')
                    cmd.host(stop)
                    for j,w in enumerate(cmd.words[14:]):
                        idx=origin+cut-251+j
                        b.words[idx]=(b.words[idx]&0xff0)|(w&15)
                elif interrupt==2:
                    for idx in range(origin+cut,len(b.words)):
                        b.words[idx]|=0x2000
                    b.emit(6,0x2004)
                    b.emit(8)
                else:
                    assert not interrupt
            else:
                assert tag==5
        if key=='policy':
            assert len(b.words)==270302
        yield b


def generate(ref):
    header=['struct Event {unsigned cycle,state;};',
            'struct Test {const char* name; unsigned cycles,samples,n,m; const unsigned* stream; const Event* events;};']
    table=[]
    summary=[]
    for key in ('wire','policy','main','gap','mix'):
        for b in (pin_runs if key in ('wire','mix') else transactions)(ref,key):
            i=len(table)
            stream=b.tokens()
            samples=sum(bool(v&1) and not (u&1) for u,v in zip([0]+stream,stream))
            assert len(stream)<65536 and 0<len(b.events)<8192 and samples<65536
            assert b.events[-1][1]==0 and len(b.words)<4194304
            assert all(t<u and s!=v for (t,s),(u,v) in zip(b.events,b.events[1:]))
            assert all(not (v&8) or v&1 for v in stream)
            header.append(f'constexpr unsigned s{i}[]={{')
            header.extend(','.join(map(str,stream[j:j+16]))+',' for j in range(0,len(stream),16))
            header.append('};')
            header.append(f'constexpr Event e{i}[]={{')
            header.extend(','.join('{%d,%d}'%e for e in b.events[j:j+10])+',' for j in range(0,len(b.events),10))
            header.append('};')
            table.append('{"%s",%d,%d,%d,%d,s%d,e%d}'%(b.name,len(b.words),samples,len(stream),len(b.events),i,i))
            summary.append(dict(name=b.name,cycles=len(b.words),samples=samples,tokens=len(stream),events=len(b.events)))
    header.append('constexpr Test tests[]={'+',\n'.join(table)+'};')
    assert len(summary)==28
    return '\n'.join(header)+'\n',dict(signature='F5',base=BASE,caps='FF',sources=SOURCES,batches=summary)
