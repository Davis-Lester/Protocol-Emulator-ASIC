"""Decode the P0 trace with the original independent SENT bitwise CRC oracle."""
import json
from model.engine import Fault, HostError
from .study import ROOT, digits, encode, image, run, sha256, validate


def period(v):
    # Host schedule constructed upfront, with no reads of DUT state.
    crc=5
    for n in digits(v)+[0]:
        for i in range(3,-1,-1):
            crc=(crc*2+(n>>i&1))^(29 if crc>=8 else 0)
    return 150*(176+sum(digits(v))+crc)


def stream(mode,values,fast):
    packets=[encode(mode,v) for v in values]
    writes={}
    if mode=='compact':
        preload=b''.join(packets)
    else:
        preload=packets[0]
        start=2850
        for prev,packet in zip(values,packets[1:]):
            writes[start+20000]=packet
            start+=period(prev)
    r=run(mode,preload,writes,fast=fast,limit=sum(map(period,values))+10000)
    assert validate(r,values)==list(map(period,values))
    assert r['edges'][0][0]==2850
    return r


def report(exact):
    results={}
    for mode,values in [('full',[0x123456,0xffffff,0,0xabcdef]),('compact',[0x123,0xabc])]:
        trace=stream(mode,values,True)
        if exact:
            assert trace==stream(mode,values,False)
        w=image(mode)
        results[mode]=dict(words=len(w),sha256=sha256(b''.join(v.to_bytes(3,'big') for v in w)).hexdigest(),
                           samples=values,periods=list(map(period,values)),gets=trace['gets'],
                           retired=trace['retired'],cycles=trace['cycles'],
                           crc=[(trace['edges'][i+18][0]-trace['edges'][i+16][0])//150-12
                                for i in range(0,len(trace['edges']),20)])
    values=[0x123456,0xffffff,0,0xabcdef]
    for pos in range(6):
        for v in range(16):
            values.append(v<<(pos*4))
    values+= [((i*0x9e3779)^0x7555ab)&0xffffff for i in range(256)]
    r=stream('full',values,True)
    durations=list(map(period,values))
    results['train']=dict(frames=len(values),duration=sum(durations),
                          minimum=min(durations),maximum=max(durations),
                          min_refill_margin=min(durations[:-1])-20004,
                          tightest_space=min(2850+sum(durations[:i])+20000-r['gets'][3*i+1]
                                             for i in range(len(values)-1)))
    for i in range(16):
        stream('compact',[i*0x111,4095-i*0x111],True)
    return results


if __name__=='__main__':
    assert __debug__
    print(json.dumps(report(True),indent=2))
