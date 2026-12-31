"""Same-instance policy demo. Load 56, 64, 56 with no chip reset."""
from pathlib import Path
import tempfile
from .rtl import HERE, ROOT, Frames, simulate, image, request, Config, Profile
from .score_rtl import digest, decode, expected_ack
from .replay import replay

PAYLOAD = bytes(range(16))
ORDER = (56,64,56)


def workload():
    frames=Frames(True)
    cases=[]
    valid=request(1,PAYLOAD)
    bad=valid[:-1]+bytes([valid[-1]^1])
    for words in ORDER:
        frames.install(image('transaction' if words==64 else 'forward_drain'))
        c=frames.command
        c(9)
        c(18,(288).to_bytes(2,'big'))
        c(17,b'\x01')
        c(14,b'\x00\x10\xf5')
        for op,block in [(19,Config(bit_ticks=16).pack()),(24,Profile(half_period=3).pack())]:
            for i in range(3):
                c(op+i,block[4*i:4*i+4])
        c(6)
        for i,raw in enumerate((bad,valid,valid)):
            frames.add(1,len(cases),0,words)
            for v in raw:
                frames.add(2,0,0,v)
            frames.add(3,4000)
            cases.append(dict(words=words,raw=raw.hex(),first=i==0,kind=0,cut=0,bad=-1,tail=4000))
        c(1)
        frames.add(5)
    return cases,frames.rows


def adapt(text):
    assert 'word_count!==64' in text
    return text.replace('word_count!==64','word_count!==data[6:0]').replace(
        '        default:', '''        5: if(!ena || !rst_n || uio_oe!==0 || uo_out[1]!==0)
            $fatal(1,"STOP failed to release");
        default:''')


def check(out,cases):
    lines=(out/'events.txt').read_text().splitlines()
    expected=list(replay(cases))
    (out/'model.txt').write_text('\n'.join(expected)+'\n')
    assert lines==expected
    summary=[]
    for line in lines:
        key,*v=line.split()
        if key=='B':
            idx=int(v[0])
            assert idx==len(summary)
            pins=[(0,66)]
        elif key=='P':
            t,oe,state=map(int,v)
            assert oe==90
            pins.append((t,state))
        else:
            assert key=='E'
            uart,spi=decode(pins,16,3)
            words=cases[idx]['words']
            i=idx%3
            data=bytes(x for _,x in uart)
            sent=bytes(x for _,x in spi)
            ack=expected_ack(1,PAYLOAD)
            if words==56:
                ack=b'\x5a\x01\x10'+PAYLOAD+ack[-2:]
            assert data==(ack if i else b'')
            assert sent==(PAYLOAD if i==1 or (i==2 and words==56) else b'')
            assert i!=1 or words!=64 or uart[0][0]>spi[-1][0]+48
            summary.append((words,i,data.hex(),len(sent)))
    assert len(summary)==9 and summary[:3]==summary[-3:]
    for row in summary:
        print(*row)
    print('PASS policy reload: 32, 16, 32 SPI bytes')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    (ROOT/'runs').mkdir(exist_ok=True)
    out=Path(tempfile.mkdtemp(dir=ROOT/'runs',prefix='policy-rtl-'))
    bench=out/'limits_tb.sv'
    bench.write_text(adapt((HERE/'transaction_tb.sv').read_text()))
    cases,vec=workload()
    simulate(out,cases,vec,bench,dict(generator=digest(Path(__file__))))
    check(out,cases)
