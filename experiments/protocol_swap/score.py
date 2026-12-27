"""Compare normalized post-acceptance pin events with the executable models."""
from .replay import (samples, wire, play, capture, code, validate, sent_period,
                     nec, nec_edges, stats, forward, tx, spi, bad, valid, QueuedEngine)
from experiments.seven.oracle import check
from bisect import bisect_right
from functools import lru_cache


@lru_cache(None)
def uart_model(lead, duration):
    e = QueuedEngine()
    e.configure(spi)
    e.configure_tx(tx)
    e.configure_receiver(engine_owner=True, bit_ticks=435)
    e.recovery_timeout = 7500
    e.load_program(forward)
    e.start()
    signal = [1]*lead
    for packet, idle in [(bad, 10000), (valid, 60000)]:
        for byte in packet:
            for bit in [0,*((byte>>j)&1 for j in range(8)),1]:
                signal.extend([bit]*435)
        signal.extend([1]*idle)
    assert len(signal) <= duration
    signal.extend([1]*(duration-len(signal)))
    prev = (e.uio_oe, e.uio_out & e.uio_oe)
    changes = [(0,*prev)]
    for i,bit in enumerate(signal,1):
        r = e.tick(bit<<2 | (prev[1]&16)<<1)
        assert r.running and not r.fault
        state = (r.uio_oe, r.uio_out & r.uio_oe)
        if state != prev:
            changes.append((i,*state))
        prev = state
    assert not e.completed and not e.pending and not e.worker
    return changes


def packet(pins, inputs, popped, duration):
    lead = 277  # 16 reply bits plus CS tail, measured from START acceptance
    ingress = lead + 26100 + 10000
    assert inputs == [(lead,int.from_bytes(bad,'big')), (ingress,int.from_bytes(valid,'big'))]
    assert duration == ingress + 26100 + 60000 + 251
    assert pins[-1] == (duration,0,0)
    data = pins[:-1]
    assert all(oe == 0x5a for _,oe,_ in data)
    times = [t for t,_,_ in data]
    assert times[0] == 0 and data[0][2] == 0x42
    def level(t, bit):
        return (data[bisect_right(times,t)-1][2]>>bit)&1
    def changes(bit):
        return [t for t in times[1:] if level(t,bit)!=level(t-1,bit)]
    # The bad packet and the valid packet through its last data bit are silent.
    assert times[1] >= ingress+59*435
    first = changes(1)[0]
    reply = bytes([0x5a])+valid[1:]
    expect = [1]*first
    for b in reply:
        for bit in [0,*((b>>j)&1 for j in range(8)),1]:
            expect.extend([bit]*435)
    end = len(expect)
    assert end <= ingress+26100+60000
    expect.extend([1]*(duration-end))
    assert all(level(t,1)==v for t,v in enumerate(expect))
    begin, finish = changes(6)
    edges = changes(3)
    assert edges == [begin+1280*k for k in range(1,17)] and edges[-1]==finish
    assert not level(begin,6) and level(finish,6)
    assert all(t in [begin,*edges[1::2]] for t in changes(4))
    rises = edges[::2]
    value = sum(level(t,4)<<(7-j) for j,t in enumerate(rises))
    assert value == valid[3] and popped == [(finish,value)]
    assert all(first<=t<end for t in rises)
    assert data == uart_model(lead,duration-1)
    return dict(reply=reply.hex(), spi=value, overlap=len(rises), first_uart=first,
                spi_cs=[begin,finish], uart_end=end, valid_ingress=ingress)


def score(events):
    def rows(tag,phase):
        return [v for key,p,v in events if key==tag and p==phase]
    assert all(1<=p<=4 for _,p,_ in events)
    assert [p for k,p,v in events if k=='START']==[1,2,3,4]
    assert [p for k,p,v in events if k=='STOP']==[1,2,3,4]
    assert [p for k,p,v in events if k=='POP']==[3]
    assert [p for k,p,v in events if k=='INPUT']==[3,3]
    result = dict(swaps=[], phases=[])
    last = None
    for p in range(1,5):
        [(start,load_row)] = rows('START',p)
        [(stop,stop_row)] = rows('STOP',p)
        assert rows('ACK',p)==[(start+277,)]
        assert stop_row-load_row == (4 if p==3 else 2)
        if last is not None:
            assert start>last
            result['swaps'].append(start-last)
        last = stop
        duration = stop-start
        pins = [(t-start,oe,v) for t,oe,v in rows('PIN',p)]
        assert all(0<=t<=duration for t,_,_ in pins)
        assert all(a[0]<b[0] for a,b in zip(pins,pins[1:]))
        phase = dict(start=start,stop=stop,changes=len(pins))
        if p in samples:
            values = samples[p]
            data = wire(values)
            offset = 13*len(data)
            assert duration == 2550+sum(map(sent_period,values))+offset+251
            engine = play(code,data)
            drive,edges = capture(engine,duration-1)
            assert engine.running and not engine.fault
            assert pins == [(drive+1,1,1),*((t+1,1,v) for t,v in edges),(duration,0,0)]
            validate('sent',values,[(t-1-offset,v) for t,_,v in pins[1:-1]])
            phase.update(sent=values,drive=drive+1,edges=len(edges))
        elif p==2:
            assert duration == stats['cycles']+64+251
            assert pins[-1] == (stats['cycles'],0,0)
            assert all(oe==1 for _,oe,_ in pins[:-1])
            edges = [(t-1,v if oe else 1) for t,oe,v in pins]
            assert edges == nec_edges
            check('nec',dict(edges=edges),nec)
            phase.update(nec=nec,edges=len(edges))
        else:
            phase.update(packet(pins,[(t-start,v) for t,v in rows('INPUT',p)],
                                [(t-start,v) for t,v in rows('POP',p)],duration))
        result['phases'].append(phase)
    return result


def audit(out):
    events=[]
    for line in (out/'trace.txt').read_text().splitlines():
        key,p,*fields=line.split()
        events.append((key,int(p),tuple(map(int,fields))))
    result=score(events)
    controls={}
    for name,p,index,field,mask in [('sent_edge',1,1,0,1),('nec_width',2,3,0,1),
                                     ('bad_packet_launch',3,1,0,32768),('uart_bit',3,3,2,2),
                                     ('spi_clock',3,4,2,8),('stale_drive',4,-1,1,1)]:
        altered=events.copy()
        i=[i for i,(k,n,v) in enumerate(events) if k=='PIN' and p==n][index]
        k,n,v=events[i]
        changed=list(v)
        changed[field]^=mask
        altered[i]=(k,n,tuple(changed))
        try:
            score(altered)
        except (AssertionError,ValueError):
            controls[name]=True
        else:
            raise AssertionError(name)
    result['negative_controls']=controls
    return result
