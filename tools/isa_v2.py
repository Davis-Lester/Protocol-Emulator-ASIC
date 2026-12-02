"""Encoding of the packed serial and captured-data branch instructions."""

from dataclasses import dataclass

EXTENSION = 0xE00000


@dataclass(frozen=True)
class SerialWord:
    clock: int
    bits: int
    tx: int | None = None
    rx: int | None = None
    msb: bool = False
    cpol: bool = False
    cpha: bool = False
    capture_only: bool = False
    from_latch: bool = False

    def __post_init__(self):
        pins = [pin for pin in (self.clock, self.tx, self.rx) if pin is not None]
        if self.clock is None or any(type(pin) is not int or not 0 <= pin < 8 for pin in pins):
            raise ValueError("serial pins must be P0–P7")
        if len(set(pins)) != len(pins) or len(pins) < 2:
            raise ValueError("enable a data direction and use distinct active pins")
        if type(self.bits) is not int or not 1 <= self.bits <= 8:
            raise ValueError("serial length must be 1–8 bits")
        if (self.capture_only and self.rx is None) or (self.from_latch and self.tx is None):
            raise ValueError("capture and latch flags require their respective direction")

    def encode(self):
        return (
            EXTENSION | (self.clock << 17) | ((self.tx or 0) << 14)
            | ((self.rx or 0) << 11) | ((self.bits - 1) << 8)
            | (int(self.msb) << 7) | (int(self.cpol) << 6) | (int(self.cpha) << 5)
            | (int(self.tx is not None) << 4) | (int(self.rx is not None) << 3)
            | (int(self.from_latch) << 2) | (int(self.capture_only) << 1) | 1
        )

    @classmethod
    def decode(cls, operand):
        tx, rx = (operand >> 14) & 7, (operand >> 11) & 7
        tx_on, rx_on = bool(operand & 16), bool(operand & 8)
        if (tx and not tx_on) or (rx and not rx_on):
            raise ValueError("disabled pin fields must be zero")
        return cls(
            clock=(operand >> 17) & 7, bits=((operand >> 8) & 7) + 1,
            tx=tx if tx_on else None, rx=rx if rx_on else None,
            msb=bool(operand & 128), cpol=bool(operand & 64), cpha=bool(operand & 32),
            capture_only=bool(operand & 2), from_latch=bool(operand & 4),
        )


def branch_rx(target, value, *, parity=False):
    """Branch on equality to the last RX byte or to the running parity bit."""
    if type(target) is not int or not 0 <= target < 64:
        raise ValueError("branch target must be 0–63")
    if type(value) is not int or not 0 <= value < (2 if parity else 256):
        raise ValueError("branch value does not fit")
    return EXTENSION | (int(parity) << 17) | (value << 9) | (target << 3) | 4
