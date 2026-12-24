"""Wire oracles read output transitions only. No assembler or engine imports."""
from bisect import bisect_right


def bits(data, msb=False):
    return [(v>>i)&1 for v in data for i in (range(7,-1,-1) if msb else range(8))]


def check(k,r,expected):
    edges=r['edges']
    tx,lines=zip(*edges)
    def level(t,mask=1):
        i=bisect_right(tx,t)-1
        return int(bool((lines[i] if i>=0 else 255)&mask))
    def transitions(mask=1):
        return [t for t in tx if level(t,mask)!=level(t-1,mask)]
    x=transitions()
    if k=='ws2812':
        # Release to pull-up after the latch interval is outside the pixel.
        assert len(x)==50 and x[0]==0 and x[1]>=14001 and x[-1]-x[-2]>14000
        assert x[1:-1:2]==[x[1]+63*i for i in range(24)]
        assert [b-a for a,b in zip(x[1:-1:2],x[2::2])]==[46 if v else 16 for v in bits(expected,True)]
    elif k=='lin':
        assert x[:3]==[2,36458,39063] and len(expected)==4
        pid,*rest=expected
        b=bits([pid])
        assert b[6]==b[0]^b[1]^b[2]^b[4] and b[7]==1^b[1]^b[3]^b[4]^b[5]
        assert sum(expected)%255==0
        wanted=x[:2]
        for i,v in enumerate([85,*expected]):
            last=1
            for j,val in enumerate([0,*bits([v]),1]):
                if last!=val:
                    wanted.append(39063+i*26044+j*2604)
                last=val
        assert x==wanted and r['cycles']-x[-1]>=2604
    elif k=='dali':
        half=[]
        for bit in [1,*bits(expected,True)]:
            half.extend([1-bit,bit])
        last=1
        wanted=[]
        for i,v in enumerate(half+[1]):
            if v!=last:
                wanted.append(2+i*20833)
            last=v
        assert len(x)==len(wanted) and max(abs(a-b) for a,b in zip(x,wanted))<=6
        assert level(r['cycles']-1) and r['cycles']-wanted[0]>=38*20833
    elif k=='nec':
        a,ai,c,ci=expected
        assert ai==255-a and ci==255-c
        assert x[:4]==[0,1,450002,675003] and len(x)==70
        starts=x[3:-1:2]
        assert all(b-a==28125 for a,b in zip(starts,x[4::2]))
        for i,bit in enumerate(bits(expected)):
            assert abs(starts[i+1]-starts[i]-(112500 if bit else 56250))<=5
    elif k=='ps2':
        clk=transitions(4)
        assert len(clk)==22
        assert all(1999<=b-a<=2005 for a,b in zip(clk,clk[1:]))
        data=transitions(8)
        assert all(abs(t-u)>=500 for t in clk for u in data)
        seq=[level(t,8) for t in clk[::2]]
        assert seq==[0,*bits(expected[:1]),expected[1],1] and sum(seq[1:-1])%2==1
    elif k=='onewire':
        assert x[1]-x[0]==25000
        if expected is None:
            assert len(x)==2 and r['trap']==65 and not r['rx']
            return
        assert len(x)==36 and x[2]-x[1]>=24000
        assert [b-a for a,b in zip(x[2::2],x[3::2])]==[300 if v else 3000 for v in bits([204,180])+[1]]
        assert all(3500<=b-a<=3504 for a,b in zip(x[2::2],x[4::2]))
        assert r['rx']==[expected]
    elif k=='sent':
        starts=x[::2]
        assert len(x)==20 and all(b-a==750 for a,b in zip(starts,x[1::2]))
        durations=[b-a for a,b in zip(starts,starts[1:])]
        assert durations[0]==8400 and all(v%150==0 for v in durations)
        n=[v//150-12 for v in durations[1:]]
        assert n[:-1]==[0,*expected]
        # Bitwise polynomial remainder against host table generation.
        rem=5
        for v in n[1:-1]+[0]:
            for bit in range(3,-1,-1):
                rem=(rem<<1 | (v>>bit&1))^(0x1d if rem&8 else 0)
        assert n[-1]==rem
    else:
        raise ValueError(k)
