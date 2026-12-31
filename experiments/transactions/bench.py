"""Transaction-only simulation runner and independent serial pin decoder."""
from bisect import bisect_right
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import time

ROOT=Path(__file__).resolve().parents[2]
IMAGES={56:'crc16_forward_drain.asm',64:'crc16_transaction.asm'}


def decode(pins,tx,h):
    times=[t for t,v in pins]
    assert times==sorted(set(times))
    def bit(t,n):
        return pins[bisect_right(times,t)-1][1]>>n&1
    def edges(n):
        return [t for t in times[1:] if bit(t,n)!=bit(t-1,n)]
    assert pins[0][1]==(66 if h else 2)
    uart=[]
    te=edges(1)
    j=0
    while j<len(te):
        start=te[j]
        end=start+10*tx
        bits=[bit(start+i*tx+tx//2,1) for i in range(10)]
        assert bits[0]==0 and bits[-1]==1
        nxt=bisect_right(te,end-1)
        assert te[j:nxt]==[start+i*tx for i in range(10) if bits[i]!=bits[i-1]]
        uart.append((start,sum(x<<k for k,x in enumerate(bits[1:9]))))
        j=nxt
    cs=edges(6)
    assert len(cs)%2==0
    spi=[]
    clock=[]
    for a,b in zip(cs[::2],cs[1::2]):
        assert h and b-a==16*h
        clock.extend(range(a+h,b+1,h))
        spi.append((a,sum(bit(a+(2*i+1)*h,4)<<(7-i) for i in range(8))))
    assert edges(3)==clock
    assert set(edges(4))<=set(clock[1::2]+cs[::2])
    return uart,spi


def simulate(out,cases,rows,bench,options):
    print(out,len(cases),len(rows),flush=True)
    (out/'bench.vec').write_text('\n'.join(rows)+'\n')
    (out/'cases.json').write_text(json.dumps(cases,indent=2))
    paths=[ROOT/'src'/(n+'.v') for n in 'protocol_emulator protocol_core protocol_spi queued_transfer timed_rx autonomous_tx'.split()]
    paths.append(bench)
    report=dict(**options,source=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
                pdk='none, RTL',commands=[],passed=False)
    def run(name,*args):
        with (out/(name+'.log')).open('wb') as fp:
            p=subprocess.run(args,cwd=out,stdout=fp,stderr=subprocess.STDOUT,timeout=480)
        report['commands'].append([name,p.returncode,*args])
        text=(out/(name+'.log')).read_text(errors='replace')
        if p.returncode or '** Fatal:' in text or '** Error:' in text:
            raise RuntimeError(text[-800:])
        return text
    try:
        report['version']=run('version','vsim','-version')
        run('library','vlib','work')
        run('compile','vlog','-sv',*map(str,paths))
        text=run('sim','vsim','-c','-onfinish','exit','-do','onerror {quit -code 1}; run -all; quit -f','limits_tb')
        assert 'PASS limits %d rows'%len(rows) in text and 'Errors: 0, Warnings: 0' in text
        report['passed']=True
        print(text[-360:])
    finally:
        report['files']={p.name:sha256(p.read_bytes()).hexdigest() for p in
                         paths+[ROOT/'programs'/IMAGES[w] for w in {c['words'] for c in cases}]
                         +[Path(__file__),out/'bench.vec',out/'cases.json',out/'events.txt'] if p.exists()}
        (out/'report.json').write_text(json.dumps(report,indent=2))
