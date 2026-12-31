"""Run with python -m experiments.transactions.study, no simulator or PDK required."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from .link import DEADLINE, ROOT, Link, Sender, expected_ack, request, transact, wave


def check_log(seq,p,rows):
    assert b''.join(r['spi'] for r in rows)==p
    for r in rows:
        assert r['ack'] in (b'',expected_ack(seq,p))
        if r['spi']:
            assert r['last_spi'] < r['first'] and r['ack']
        assert not r['ack'] or r['done']-r['wire']<=DEADLINE


def measure(results):
    s=Sender()
    link=Link()
    profile=[]
    old=Link("forward_drain")
    for length in range(1,17):
        p=bytes((length*31+j*13)%256 for j in range(length))
        base=old.run(wave(request(1,p)),tail=4000,listen=True,ack_bytes=length+5)
        assert base['spi']==p and base['ack']==b'\x5a'+request(1,p)[1:]
        for seq in (1,2):
            assert s.seq==seq
            ok,rows=transact(link,s,p)
            assert ok and len(rows)==1
            check_log(seq,p,rows)
            x=rows[0]
            duplicate=link.run(wave(request(seq,p)),listen=True)
            assert not duplicate['spi'] and duplicate['ack']==x['ack']
            profile.append(dict(length=length,seq=seq,base=base['clocks'],wire=x['wire'],first=x['first'],
                                done=x['done'],clocks=x['clocks'],retry=duplicate['clocks']))
    results['profile']=profile
    print('32 length/sequence pairs plus repeats',profile[0],profile[-1],flush=True)
    patterns=[(),('request_loss',),('ack_loss',),('bad_ack',),('bad_request',),
              ('ack_loss','ack_loss'),('bad_request','ack_loss'),('request_loss','bad_ack')]
    # Change length and fault pattern independently across this single session.
    total=attempts=payload=0
    rows_out=[]
    for i in range(128):
        p=bytes((29*i+67*j+7)%256 for j in range(1+(7*i)%16))
        seq=s.seq
        faults=patterns[(i//16+i)%8]
        ok,rows=transact(link,s,p,faults)
        assert ok and len(rows)==len(faults)+1
        check_log(seq,p,rows)
        payload+=len(p)
        total+=sum(x['clocks'] for x in rows)
        attempts+=len(rows)
        rows_out.append([seq,p.hex(),faults,[r['spi'].hex() for r in rows]])
    results.update(script=rows_out,attempts=attempts,payload=payload,clocks=total)
    print('fault stream',attempts,payload,total,flush=True)


def boundaries(results):
    link=Link()
    p=bytes(range(16))
    raw=request(1,p)
    def quiet(frame,stop=None):
        r=link.attempt(frame,bad_stop=stop)
        assert not r['ack'] and not r['spi'] and r['state']==2,(frame,r)
    quiet(request(2,p))
    quiet(request(3,p))
    quiet(request(1,b''))
    quiet(request(1,p+b'x'))
    for cut in range(1,len(raw)):
        quiet(raw[:cut])
    for i in range(len(raw)):
        quiet(raw,i)
    for i in range(8*len(raw)):
        bad=bytearray(raw)
        bad[i//8]^=1<<(i%8)
        quiet(bad)
    r=link.attempt(raw)
    check_log(1,p,[r])
    for i in range(24):
        s=Sender()
        s.begin(p)
        ack=bytearray(r['ack'])
        ack[i//8]^=1<<(i%8)
        assert not s.receive(ack) and s.transmit()==raw
    print('malformed, truncation, stop, bit mutations and recovery passed',flush=True)
    results['rejections']=dict(header=4,truncated=20,stop=21,request_bits=168,ack_bits=24)
    conflict=link.attempt(request(1,b'new'))
    assert not conflict['spi'] and conflict['ack']==expected_ack(1,b'new')
    # After 1,2 the stale first frame is indistinguishable from a new 1.
    check_log(2,b'B',[link.attempt(request(2,b'B'))])
    assert link.attempt(raw)['spi']==p
    link.engine.stop()
    link.boot()
    assert link.attempt(raw)['spi']==p
    s=Sender()
    success,log=transact(Link(),s,p,('ack_loss',)*3)
    assert not success and s.transmit()==raw
    check_log(1,p,log)
    try:
        s.begin(b'new')
    except ValueError:
        pass
    else:
        raise AssertionError('overwrote pending data')
    # Same request twice on the unmodified 56-word control, same profile.
    old=Link('forward_drain')
    for _ in range(2):
        x=old.attempt(raw,tail=4000)
        assert x['spi']==p and x['ack']==b'\x5a'+raw[1:]
    # Duplicate and stale ACK must not complete the next request.
    sender=Sender()
    sender.begin(p)
    assert sender.receive(r['ack']) and not sender.receive(r['ack'])
    sender.begin(p)
    assert not sender.receive(r['ack'])
    assert sender.receive(expected_ack(2,p))
    sender.begin(b'different')
    assert not sender.receive(r['ack'])
    # A mutation in an attempted duplicate must not destroy receiver history.
    saved=Link()
    check_log(1,p,[saved.attempt(raw)])
    quiet_retry=saved.attempt(raw[:-1]+bytes([raw[-1]^1]))
    assert not quiet_retry['spi'] and not quiet_retry['ack']
    retry=saved.attempt(raw)
    assert retry['ack']==r['ack'] and not retry['spi']
    results['control']=dict(original_spi=32,transaction_spi=16,conflict_false_ack=True,
                            stale_replayed=True,restart_replayed=True,unknown_after=3)
    # Bound the fixed sender timeout against changes in the SPI divider.
    results['divider']={}
    for half in (3,4,5,8):
        test=Link(half=half)
        timings=[]
        for seq in (1,2):
            x=test.attempt(request(seq,p),tail=4000)
            assert x['spi']==p and x['ack']==expected_ack(seq,p)
            timings.append(x['done']-x['wire'])
        results['divider'][half]=max(timings)
        assert (max(timings)<=DEADLINE)==(half==3)
    print('divider',results['divider'],flush=True)


def main():
    if not __debug__:
        raise RuntimeError('Run without -O')
    (ROOT/'runs').mkdir(exist_ok=True)
    out=Path(tempfile.mkdtemp(dir=ROOT/'runs',prefix='transactions-'))
    print(out,flush=True)
    report=dict(base=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
                python=sys.version,command='python -m experiments.transactions.study',
                passed=False,sha256={})
    start=time.monotonic()
    try:
        measure(report)
        boundaries(report)
        report['passed']=True
        print('PASS transaction model including expected counterexamples')
    finally:
        paths=[ROOT/'programs'/f'crc16_{name}.asm' for name in ('transaction','forward_drain')]
        for mod in list(sys.modules.values()):
            if getattr(mod,'__file__',None):
                p=Path(mod.__file__).resolve()
                if p.is_relative_to(ROOT) and p.suffix=='.py':
                    paths.append(p)
        report['sha256']={str(p.relative_to(ROOT)):sha256(p.read_bytes()).hexdigest() for p in paths}
        report['seconds']=time.monotonic()-start
        (out/'results.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
