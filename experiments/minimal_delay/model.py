"""One private encoding. No changes to the frozen decoder or assembler."""
from pathlib import Path
from experiments.full_duplex_isa.model import QueuedEngine
from tools.assembler import assemble

ROOT = Path(__file__).parent
TAG = 0x940000  # previous BITTIME MSB,FOLD only


def compile_image(source):
    lines, patches = [], {}
    pc = 0
    for raw in source.splitlines():
        line = raw.partition(';')[0].strip()
        if line.startswith('FOLD '):
            extra = int(line.split(' ', 1)[1])
            if not 0 <= extra <= 65535:
                raise ValueError(line)
            patches[pc] = TAG | extra
            line = 'HALT'
        lines.append(line)
        if line and not line.endswith(':'):
            pc += 1
    words = assemble('\n'.join(lines), isa=2)
    for i, word in patches.items():
        words[i] = word
    return words


class Minimal(QueuedEngine):
    def _execute(self, word, pins):
        if word >> 16 != TAG >> 16:
            return super()._execute(word, pins)
        if self._remaining is None:
            bit = self.tx_shift >> 7
            self.tx_shift = (self.tx_shift << 1) & 255
            self.rx_shift = ((self.rx_shift << 1) | bit) & 255
            self._remaining = 1 + ((word & 65535) if bit else 0)
        self._remaining -= 1
        if self._remaining:
            return False
        self._remaining = None
        self.pc += 1
        return True


def image(k):
    return compile_image((ROOT / (k + '.asm')).read_text())


def reverse(v):
    return int(f'{v:08b}'[::-1], 2)
