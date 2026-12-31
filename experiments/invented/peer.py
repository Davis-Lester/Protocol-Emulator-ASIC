"""Independent digital peers and receiver checks. No ISA imports."""
from itertools import product
from random import Random

ACK={0xd4:1,0x9b:16,0xbc:17}


def rill():
    # Durations, peer enable mask and peer value, starting after cycle 340.
    segments=[]
    good=[]
    errors=[]
    t=340
    def emit(n,v):
        nonlocal t
        segments.append((n,34,v))
        t+=n
    def request(x,widths):
        for j in range(3):
            emit(widths[2*j],2|((x>>(2-j)&1)<<5))
            if j<2:
                emit(widths[2*j+1],0)
        good.append((t,x))
        emit(360,0)
    for x in range(8):
        for widths in product([19,30],repeat=5):
            request(x,widths)
        for bad in ['stuck1','stuck2','stuck3','missing2','missing3']:
            k=int(bad[-1])
            errors.append((t,bad))
            for i in range(1,k):
                emit(19,34)
                if i+1<k or bad.startswith('stuck'):
                    emit(19,0)
            if bad.startswith('stuck'):
                emit(80,34)
            emit(100,0)
            request(x,[19,30,19,30,19])
    return segments,good,errors


def tern():
    data=list(range(256))
    Random(0xDACE2803).shuffle(data)
    segments=[]
    good=[]
    t=340
    for x in data:
        # Require a working response immediately after each rejected token.
        for word in ([x] if x in ACK else [x,list(ACK)[x%3]]):
            for shift in [6,4,2,0]:
                v=((word>>(shift+1)&1)<<4)|(word>>shift&1)
                segments.append((17,81,64|v))
                t+=17
                if shift:
                    segments.append((35,81,v))
                    t+=35
            good.append((t,word))
            segments.append((160,64,0))
            t+=160
    return segments,good,[]


def pulses(rows,mask):
    assert rows[0]==(0,65536) and rows[-1][1]==0
    assert rows[1][1]==65536+mask*256
    driven=rows[2:-1]
    assert len(driven)%2==0
    result=[]
    for (a,v),(b,w) in zip(driven[::2],driven[1::2]):
        assert v==65536+mask*257 and w==65536+mask*256
        result.append((a,b))
    return result


def digit_value(widths):
    value=0
    for width in widths:
        assert width in (25,41,57,73)
        value=value*4+(width-25)//16
    return value


def kite_check(parts,data):
    assert len(parts)==9*len(data)
    assert parts[0][0]<=128
    for i,x in enumerate(data):
        block=parts[9*i:9*i+9]
        widths=[b-a for a,b in block]
        value=digit_value(widths[:4])
        assert value==x and widths[4]==98+16*(value>>7)
        assert digit_value(widths[5:])==value^0xeb
        assert all(12<=b[0]-a[1]<=48 for a,b in zip(block,block[1:]))
        if i:
            assert block[0][0]-parts[9*i-1][1]>=80


def rill_check(parts,good):
    assert len(parts)==3*len(good)
    delays=[]
    for i,(fall,x) in enumerate(good):
        block=parts[3*i:3*i+3]
        delays.append(block[0][0]-fall)
        assert 5<=delays[-1]<=35,(fall,x,block)
        answer=x^(0x52>>5)
        assert [b-a for a,b in block]==[30+19*((answer>>j)&1) for j in [2,1,0]],(fall,x,block)
        assert all(12<=b[0]-a[1]<=30 for a,b in zip(block,block[1:]))
    return min(delays),max(delays)


def tern_check(rows,requests):
    assert rows[0]==(0,65536) and rows[-1][1]==0
    expected=[(t,ACK[x]) for t,x in requests if x in ACK]
    assert len(rows)==2+3*len(expected)
    delays=[]
    for j,(t,v) in enumerate(expected):
        (a,first),(b,second),(c,released)=rows[1+3*j:4+3*j]
        assert (first,second,released)==(0x11100+v,0x11100+(v^17),65536)
        assert 17<=a-t<=35 and b-a==17 and c-b==35,(a-t,b-a,c-b)
        delays.append(a-t)
    return min(delays),max(delays)
