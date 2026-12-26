"""Private SPI host codec. No physical transport or production opcodes added."""
from dataclasses import dataclass
from tools.spi_host import command

CAPS, CONFIG = 0x0c, 0x0d
STORAGE = 1 << 7
REQUIRED = STORAGE | 0x40 | 0x0f  # FOLD and the byte/packet dependency chain
BLOCK, BEGIN, COMMIT, PLAY, STATE = 0x20, 0x24, 0x25, 0x26, 0x27
CYCLIC = 0x80


def playback(n, *, cyclic=False):
    if type(n) is not int or not 1 <= n <= 16 or type(cyclic) is not bool:
        raise ValueError('invalid size or mode')
    return bytes([n | (CYCLIC if cyclic else 0)])


def upload(data):
    if not isinstance(data, bytes) or not 1 <= len(data) <= 16:
        raise ValueError('expected 1..16 bytes')
    return [(BEGIN, bytes([len(data)]))] + [
        (BLOCK+i//4, data[i:i+4].ljust(4, b'\x00'))
        for i in range(0, len(data), 4)] + [(COMMIT, b'')]


@dataclass(frozen=True)
class State:
    owner: int
    length: int
    filled: int

    @classmethod
    def decode(cls, raw):
        owner, n, filled = raw
        if owner == 0 and n == filled == 0:
            return cls(owner, n, filled)
        if 1 <= n <= 16 and 1 <= owner <= 4:
            if filled == n or (owner == 1 and filled < n and filled % 4 == 0):
                return cls(owner, n, filled)
        raise OSError('noncanonical storage status')


class Host:
    """An exclusive session. Re-probe after reset, deselection or device change."""
    def __init__(self, exchange):
        self.exchange = exchange
        self.selected = False

    def probe(self):
        self.selected = False
        version, flags = command(self.exchange, CAPS, read=2)
        if version not in (1, 2) or flags & REQUIRED != REQUIRED:
            raise OSError('missing storage, FOLD or byte capability')
        self.selected = version == 2
        return version, flags

    def _send(self, op, data=b'', read=0):
        if not self.selected:
            raise OSError('probe and select v2 first')
        return command(self.exchange, op, data, read)

    def install(self, words):
        image = tuple(words)
        if not 1 <= len(image) <= 64 or any(type(w) is not int or not 0 <= w < 1<<24 for w in image):
            raise ValueError('expected 1..64 24-bit words')
        self.probe()
        self.selected = False
        command(self.exchange, 1)  # STOP
        command(self.exchange, 9)  # CLEAR
        command(self.exchange, CONFIG, bytes.fromhex('000a0040'))
        self.probe()
        self._send(2, bytes([len(image)]))
        for word in image:
            self._send(3, word.to_bytes(3, 'big'))
        self._send(4)

    def load(self, data):
        for op, block in upload(data):
            self._send(op, block)

    def play(self, n, *, cyclic=False):
        self._send(PLAY, playback(n, cyclic=cyclic))

    def status(self):
        return State.decode(self._send(STATE, read=3))

    def stop(self):
        self._send(1)

    def clear(self):
        self._send(9)

    def start_sent(self, samples):
        """For the installed 59-word image only. One to five 24-bit samples."""
        items = tuple(samples)
        if not 1 <= len(items) <= 5 or any(type(x) is not int or not 0 <= x < 2**24 for x in items):
            raise ValueError('expected 1..5 unsigned 24-bit samples')
        data = b''.join(x.to_bytes(3, 'big') for x in items)
        self.load(data)
        self.play(len(data), cyclic=True)
