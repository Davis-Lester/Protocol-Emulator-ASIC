"""Bounded alternating-bit transactions, using the unchanged assembler and cycle model."""
from binascii import crc_hqx
from pathlib import Path

from experiments.full_duplex_isa.model import QueuedEngine, Profile
from experiments.autonomous_tx.model import Config
from .bench import decode
from tools.assembler import assemble, disassemble

ROOT = Path(__file__).resolve().parents[2]
B = 16
DEADLINE = 1500  # clocks from the end of a request at B=16, H=3


def image(name='transaction'):
    source = (ROOT/'programs'/f'crc16_{name}.asm').read_text()
    words = assemble(source, isa=2)
    assert len(words) == (64 if name=='transaction' else 56)
    assert assemble(disassemble(words, isa=2), isa=2) == words
    return words


def request(seq, payload):
    body = bytes([seq,len(payload)]) + payload
    return b'\xa5' + body + crc_hqx(body,65535).to_bytes(2,'big')


def expected_ack(seq, payload):
    # Recompute the ACK with a bit loop so a bug in request packing cannot
    # validate itself. The A5 sync byte is outside the protected body.
    crc = 65535
    for v in bytes([seq,len(payload)]) + payload:
        crc ^= v << 8
        for _ in range(8):
            crc = ((crc << 1) ^ (0x1021 if crc & 32768 else 0)) & 65535
    return bytes([80+seq, crc>>8, crc&255])


def wave(data, bad_stop=None):
    for i,v in enumerate(data):
        for level in (0,*[(v>>j)&1 for j in range(8)],int(i!=bad_stop)):
            yield from [level]*B


class Link:
    """Inputs on P2 and P5. All visible responses decoded from driven pins."""
    def __init__(self, name='transaction', half=3):
        e = self.engine = QueuedEngine()
        self.half = half
        e.configure(Profile(half_period=half))
        e.configure_tx(Config(bit_ticks=B))
        e.configure_receiver(engine_owner=True, bit_ticks=B)
        e.recovery_timeout = 18*B
        e.load_program(image(name))
        self.boot()

    def boot(self):
        e = self.engine
        e.start()
        for _ in range(48):
            e.tick(4)
        assert e.uio_oe == 0x5a and e.uio_out & e.uio_oe == 66

    def run(self, levels, tail=DEADLINE, listen=False, ack_bytes=3):
        e = self.engine
        pins = [(0,e.uio_out & e.uio_oe)]
        assert pins[0][1]==66
        levels = list(levels)
        n = len(levels)
        levels.extend([1]*tail)
        finish = None
        for t,level in enumerate(levels,1):
            # Vary MISO independently. Firmware consumes and discards every read.
            r = e.tick((level<<2) | (((t//7)&1)<<5))
            assert r.running and not r.fault and r.uio_oe==0x5a, (t,r)
            out = r.uio_out & r.uio_oe
            if out!=pins[-1][1]:
                pins.append((t,out))
                if listen and finish is None and not out & 2:
                    finish = t + 10*ack_bytes*B
            if t == finish:
                break
        uart,spi = decode(pins,B,self.half)
        assert e.counts()==(0,0,8,0) and not e.receiver.fifo
        assert e.return_pc is None and not e.receiver.overrun and not e.receiver.framing_error
        done = uart[-1][0]+10*B-1 if uart else None
        assert not done or done<=t
        if listen and finish is not None:
            assert len(uart)==ack_bytes and done==t-1
        return dict(ack=bytes(v for _,v in uart), spi=bytes(v for _,v in spi),
                    first=uart[0][0]-1 if uart else None, done=done,
                    last_spi=spi[-1][0]+16*self.half-1 if spi else None,
                    wire=n, clocks=t, state=e.loop_count)

    def attempt(self, data, tail=DEADLINE, bad_stop=None):
        return self.run(wave(data,bad_stop),tail)


class Sender:
    """Keep one immutable request until a matching response or bounded failure."""
    def __init__(self):
        self.seq = 1
        self.pending = None

    def begin(self, data):
        if self.pending is not None or not 1<=len(data)<=16:
            raise ValueError('pending or invalid payload')
        self.pending = bytes(data)

    def transmit(self):
        if self.pending is None:
            raise ValueError('no pending request')
        return request(self.seq,self.pending)

    def receive(self, ack):
        if self.pending is None or ack!=expected_ack(self.seq,self.pending):
            return False
        self.pending = None
        self.seq = 3-self.seq
        return True


def transact(link, sender, payload, faults=(), budget=3):
    '''The sender uses only UART bytes. Fault scripts are test-channel actions.'''
    if link.half!=3 or not 1<=budget<=3:
        raise ValueError('retry policy tested only at SPI H=3, one to three attempts')
    sender.begin(payload)
    log=[]
    for i in range(budget):
        raw=sender.transmit()
        fault=faults[i] if i<len(faults) else 'ok'
        assert fault in ('request_loss','bad_request','ack_loss','bad_ack','ok')
        if fault=='bad_request':
            raw=raw[:-1]+bytes([raw[-1]^1])
        levels=[1]*(len(raw)*10*B) if fault=='request_loss' else wave(raw)
        row=link.run(levels,listen=True)
        log.append(row)
        ack=row['ack']
        if fault=='ack_loss':
            ack=b''
        if fault=='bad_ack':
            ack=bytes([ack[0]^1])+ack[1:]
        if sender.receive(ack):
            return True,log
        remaining=row['wire']+DEADLINE-row['clocks']
        if remaining:
            idle=link.run([],tail=remaining)
            assert not idle['ack'] and not idle['spi']
            row['clocks']+=idle['clocks']
        assert row['clocks']==row['wire']+DEADLINE
    # An exhausted request stays pending. Its outcome may be unknown.
    return False,log
