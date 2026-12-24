"""Private 24-bit experiment. Leave the RC1 assembler and model unchanged."""
from experiments.full_duplex_isa.model import QueuedEngine
from model.engine import Fault
from tools.assembler import assemble


def encode(line):
    op, direction, action, *args = line.replace(',', ' ').split()
    if op != 'BITTIME' or direction not in ('MSB','LSB'):
        raise ValueError(line)
    msb = int(direction == 'MSB')
    if action in ('SHIFT','FOLD'):
        extra, = map(int,args)
        if not 0 <= extra <= 65535:
            raise ValueError(line)
        mode = 1 + msb + 2*int(action == 'FOLD')
        return 0x900000 | (mode<<16) | extra
    pin, polarity, ticks = args
    ticks = int(ticks)
    if (action not in ('KEEP','DRIVE') or polarity not in ('POS','NEG')
            or pin not in tuple('P'+str(i) for i in range(8)) or not 1<=ticks<=8192):
        raise ValueError(line)
    mode = 8 + msb + 2*int(action=='DRIVE') + 4*int(polarity=='NEG')
    return 0x900000 | (mode<<16) | ((ticks-1)<<3) | int(pin[1])


def compile_image(source):
    lines,patches=[],{}
    pc=0
    for raw in source.splitlines():
        line=raw.split(';')[0].strip()
        if line.startswith('BITTIME '):
            patches[pc]=encode(line)
            line='HALT'
        lines.append(line)
        if line and not line.endswith(':'):
            pc+=1
    words=assemble('\n'.join(lines),isa=2)
    for i,w in patches.items():
        words[i]=w
    return words


class Proposed(QueuedEngine):
    def _execute(self,word,pins):
        mode=(word>>16)&15
        if word>>20!=9 or mode not in (1,2,3,4,8,9,10,11,12,13,14,15):
            return super()._execute(word,pins)
        drive=mode>=8
        if self._remaining is None:
            msb=mode&1 if drive else not mode&1
            b=(self.tx_shift>>(7 if msb else 0))&1
            if drive:
                mask=1<<(word&7)
                if ((self.profile and self.profile.mask&mask) or
                        (self.tx_config and self.tx_config.pin==word&7)):
                    self._fail(Fault.ILLEGAL_INSTRUCTION)
                    return False
                self.out=(self.out&~mask) | (mask if b^bool(mode&4) else 0)
                self._remaining=1+((word>>3)&8191)
            else:
                self._remaining=1+((word&65535) if b else 0)
                if mode in (3,4):
                    self.rx_shift=((self.rx_shift<<1)|b)&255
            if not drive or mode&2:
                self.tx_shift=(self.tx_shift<<1)&255 if msb else self.tx_shift>>1
        self._remaining-=1
        if self._remaining:
            return False
        self._remaining=None
        self.pc+=1
        return True
