"""Cross-check real pin records plus a separate SPI oracle for the queue grammar."""
from experiments.source_record import matches_source
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from .run import digest, HERE, ZIP, NET, CELLS
from .generate import program


def spi_bytes(case):
    # The straight-line producer ends at XFER_COUNT, before the first POP.
    data=bytes.fromhex(case['data'])
    result=[]
    cursor=tx=rx=0
    for line in case['asm'].splitlines():
        op,*args=line.split()
        if op=='XFER_COUNT':
            return result
        if op=='GET_TX':
            tx=data[cursor%len(data)]
            cursor+=1
        elif op=='FOLD':
            rx=((rx<<1)|(tx>>7))&255
            tx=(tx<<1)&255
        elif op=='XOR_RX_IMM':
            rx^=int(args[0])
        elif op=='XFER_IMM':
            result.append(int(args[0]))
        elif op=='XFER_PUT':
            result.append(tx)
        elif op=='XFER_RX':
            result.append(rx)
    raise AssertionError('missing queue producer')


def decode(case,rows,abort):
    profile=bytes.fromhex(case['profile'])
    half=int.from_bytes(profile[4:6],'little')
    mode=profile[3]&3
    msb=bool(profile[3]&4)
    idle=mode>>1
    prev_cs=1
    prev_clk=idle
    start=None
    frames=[]
    for t,s in rows:
        if not s:
            break
        assert (s>>8)&0x78==0x58
        cs,clk,val=(s>>6)&1,(s>>3)&1,(s>>4)&1
        if prev_cs and not cs:
            assert clk==idle
            start=t
            edges=[]
            bits=[]
        if clk!=prev_clk:
            assert start is not None
            edges.append(t)
            assert t==start+half*len(edges)
            if (clk!=idle)!=bool(mode&1):
                bits.append(val)
        if cs and not prev_cs:
            assert len(edges)==16 and len(bits)==8 and clk==idle
            assert t==start+16*half+(2 if mode&1 else 0)
            frames.append(int(''.join(map(str,bits if msb else reversed(bits))),2))
            start=None
        prev_cs,prev_clk=cs,clk
    want=spi_bytes(case)
    assert frames==(want[:len(frames)] if abort else want)
    assert abort or start is None
    return len(frames),start is not None


def audit(folder, gate=False):
    read=lambda n:json.loads((folder/(n+'.json')).read_text())
    stats=read('stats')
    report=read('report')
    if gate:
        assert (report['archive'], report['netlist'], report['cells']) == (ZIP, NET, CELLS)
    assert report['passed'] and all(cmd[1]==0 for cmd in report['commands'])
    for n,h in report['outputs'].items():
        assert digest(folder/n)==h
    for n,h in report['harness'].items():
        assert matches_source(HERE/n, h)
    cases={c['index']:c for c in read('cases')}
    assert list(cases)==stats['ids']
    assert all(c==program(i) for i,c in cases.items())
    data=defaultdict(list)
    assert (folder/'trace.txt').read_bytes()==(folder/'expected.txt').read_bytes()
    for line in (folder/'trace.txt').read_text().splitlines():
        launch,t,s=map(int,line.split())
        data[launch].append((t,s))
    grouped={}
    counts=Counter()
    for i,l in enumerate(stats['launches'],1):
        idx=l['index']
        c=cases[idx]
        abort=l['abort']
        rows=data[i]
        assert rows[0][0]==0 and rows[-1]==(l['duration'],0)
        if abort:
            assert rows[-1][0]==c['cut']
            assert stats['launches'][i]['index']==idx and not stats['launches'][i]['abort']
        counts[abort or 'halt']+=1
        grouped[idx,abort]=(c,rows)
        if c['profile']:
            n,partial=decode(c,rows,abort)
            counts['spi_frames']+=n
            counts['partial']+=int(partial)
    assert len(grouped)==len(data)==len(stats['launches'])
    print(folder,dict(counts),min(stats['sizes']),max(stats['sizes']),
          'retired',sum(stats['ops'].values()),'ops',len(stats['ops']),
          'pairs',len(stats['pairs']),'trace',digest(folder/'trace.txt'))
    return grouped


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    rtl=audit(Path(sys.argv[1]))
    if len(sys.argv)>2:
        gate=audit(Path(sys.argv[2]), gate=True)
        assert all(rtl[key]==value for key,value in gate.items())
        print('PASS matched RTL/gate launches',len(gate))
