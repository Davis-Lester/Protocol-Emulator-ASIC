"""Drive the unmodified transaction image on the default ASIC top."""
from hashlib import sha256
from pathlib import Path
import tempfile

from experiments.store_rtl.vectors import Frames
from .bench import simulate
from .link import ROOT, image, Config, Profile, request, DEADLINE

HERE = Path(__file__).resolve().parent


def vectors():
    f = Frames(True)
    cases = []
    first = True

    def start(reload=False):
        nonlocal first
        if reload:
            f.version = 1
            f.install(image())
        c = f.command
        c(9)
        c(18, (288).to_bytes(2,'big'))
        c(17, b'\x01')
        c(14, b'\x00\x10\xf5')
        for op, block in [(19,Config(bit_ticks=16).pack()),(24,Profile(half_period=3).pack())]:
            for i in range(3):
                c(op+i,block[4*i:4*i+4])
        c(6)
        first = True

    def emit(name, raw, p=b'', seq=0, forward=False, bad=-1, tail=DEADLINE,
             cut=0, kind=0, fault='', transaction=-1):
        nonlocal first
        cases.append(dict(words=64, name=name, raw=raw.hex(), payload=p.hex(), seq=seq,
                          forward=forward, bad=bad, tail=tail, cut=cut, kind=kind,
                          first=first, fault=fault, transaction=transaction))
        first=False
        f.add(1,len(cases)-1,kind,cut)
        for j,v in enumerate(raw):
            f.add(2,0,int(j==bad),v)
        f.add(3,tail)

    p=bytes(range(16))
    raw=request(1,p)
    start(True)
    for frame in [request(2,p),request(3,p),request(1,b''),request(1,p+b'x')]:
        emit('header',frame)
    for i in range(1,len(raw)):
        emit('cut',raw[:i])
    for i in range(len(raw)):
        emit('stop',raw,bad=i)
    for i in range(8*len(raw)):
        corrupted=bytearray(raw)
        corrupted[i//8]^=1<<(i%8)
        emit('bit',corrupted)
    for length in range(1,17):
        data=bytes((length*31+j*13)%256 for j in range(length))
        for seq in (1,2):
            frame=request(seq,data)
            emit('valid',frame,data,seq,True)
            emit('duplicate',frame,data,seq)

    # Replay the model's deterministic channel script. The offline sender
    # checks each decision against actual pin ACKs before accepting the run.
    patterns=[(),('request_loss',),('ack_loss',),('bad_ack',),('bad_request',),
              ('ack_loss','ack_loss'),('bad_request','ack_loss'),('request_loss','bad_ack')]
    for i in range(128):
        data=bytes((29*i+67*j+7)%256 for j in range(1+(7*i)%16))
        seq=1+i%2
        committed=False
        for fault in (*patterns[(i//16+i)%8],'ok'):
            frame=request(seq,data)
            if fault=='bad_request':
                frame=frame[:-1]+bytes([frame[-1]^1])
            lost=fault=='request_loss'
            valid=fault not in ('bad_request','request_loss')
            tail=DEADLINE
            if lost:
                tail+=160*len(frame)
            if fault=='ok':
                tail=485 if committed else 53*len(data)+486+seq
            emit('script',b'' if lost else frame,data,seq if valid else 0,
                 valid and not committed,tail=tail,fault=fault,transaction=i)
            committed |= valid

    for _ in range(3):
        emit('exhaust',raw,p,1,_==0)
    emit('invalid_retry',raw[:-1]+bytes([raw[-1]^1]))
    emit('retry',raw,p,1)
    emit('conflict',request(1,b'new'),b'new',1)
    emit('advance',request(2,b'B'),b'B',2,True)
    emit('stale',raw,p,1,True)
    f.command(1)
    start()
    emit('restart',raw,p,1,True)
    f.command(1)
    for kind in (1,2,3):
        for cut in (3364,3377,3400,3770,4185,4212,4300):
            start()
            emit('interrupt',raw,cut=cut,kind=kind)
            start(kind>=2)
            emit('replay',raw,p,1,True)
            emit('repeat',raw,p,1)
            f.command(1)
    return cases, f.rows


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    (ROOT/'runs').mkdir(exist_ok=True)
    out=Path(tempfile.mkdtemp(dir=ROOT/'runs',prefix='transaction-rtl-'))
    simulate(out,*vectors(),HERE/'transaction_tb.sv',
             dict(generator=sha256(Path(__file__).read_bytes()).hexdigest()))
