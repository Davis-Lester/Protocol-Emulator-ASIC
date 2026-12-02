"""Opt-in cycle model for packed serial transfers and captured-data branches."""

from dataclasses import dataclass

from model.engine import Engine, Fault

EXTENSION = 0xE00000
SAMPLE_LATENCY = 2  # Existing input synchronizer, measured in engine ticks.
FIFO_DEPTH = 4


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


@dataclass
class Transfer:
    settings: SerialWord
    next_edge: int
    tx_byte: int
    edges: int = 0
    receive_at: int | None = None
    bits_sampled: int = 0
    received: int = 0


class SerialEngine(Engine):
    """Experimental decoder selected by explicitly constructing this model."""

    def __init__(self, half_period=10, fifo_timeout=64):
        super().__init__()
        self.configure_serial(half_period, fifo_timeout)

    def configure_serial(self, half_period, fifo_timeout):
        self._stopped()
        if type(half_period) is not int or not SAMPLE_LATENCY < half_period <= 0xFFFF:
            raise ValueError("half-period must be 3–65535 cycles")
        if type(fifo_timeout) is not int or not 1 <= fifo_timeout <= 0xFFFF:
            raise ValueError("admission timeout must be 1–65535 cycles")
        self.half_period = half_period
        self.fifo_timeout = fifo_timeout

    def reset(self):
        super().reset()
        self._transfer = None
        self.rx_parity = 0
        self.last_rx_edge = None

    def start(self):
        super().start()
        self.rx_parity = 0
        self.last_rx_edge = None

    def stop(self):
        super().stop()
        self._transfer = None

    def clear(self):
        super().clear()
        self.rx_parity = 0
        self.last_rx_edge = None

    def _execute(self, word, pins):
        if word == EXTENSION:
            self.rx_parity = 0
            return super()._execute(word, pins)
        if word >> 20 != 0xE:
            return super()._execute(word, pins)

        operand = word & 0xFFFFF
        if operand & 1:
            if self._transfer is not None:
                return self._advance(pins)
            try:
                settings = SerialWord.decode(operand)
            except ValueError:
                self._fail(Fault.ILLEGAL_INSTRUCTION)
                return False
            return self._admit(settings)

        parity = bool(operand & (1 << 17))
        value, target = (operand >> 9) & 0xFF, (operand >> 3) & 63
        if operand & 7 != 4 or operand >> 18 or (parity and value > 1):
            self._fail(Fault.ILLEGAL_INSTRUCTION)
            return False
        if target >= self.word_count:
            self._fail(Fault.PC_RANGE)
            return False
        if (self.rx_parity if parity else self.rx_shift) == value:
            return self._branch(target)
        self.pc += 1
        return True

    def _set_pin(self, pin, bit):
        self.out = (self.out & ~(1 << pin)) | (int(bit) << pin)

    def _launch(self, transfer, bit_index):
        settings = transfer.settings
        if settings.tx is not None:
            index = 7 - bit_index if settings.msb else bit_index
            self._set_pin(settings.tx, (transfer.tx_byte >> index) & 1)

    def _admit(self, settings):
        needs_tx = settings.tx is not None and not settings.from_latch
        needs_rx_slot = settings.rx is not None and not settings.capture_only
        tx_blocked = needs_tx and not self.tx_fifo
        rx_blocked = needs_rx_slot and len(self.rx_fifo) == FIFO_DEPTH
        if tx_blocked or rx_blocked:
            fault = Fault.TX_TIMEOUT if tx_blocked else Fault.RX_TIMEOUT
            return self._wait(False, self.fifo_timeout, fault)

        self._remaining = None
        tx_byte = self.tx_fifo.popleft() if needs_tx else self.tx_shift
        self._transfer = Transfer(settings, self.cycle + self.half_period, tx_byte)
        # An active transfer with FIFO RX owns one slot. Only this instruction
        # can push RX before it retires, and the host can only remove entries.
        self._set_pin(settings.clock, settings.cpol)
        if not settings.cpha:
            self._launch(self._transfer, 0)
        return False

    def _advance(self, pins):
        transfer = self._transfer
        settings = transfer.settings
        if self.cycle == transfer.receive_at:
            bit = (pins >> settings.rx) & 1
            if settings.msb:
                transfer.received = (transfer.received << 1) | bit
            else:
                transfer.received |= bit << transfer.bits_sampled
            transfer.bits_sampled += 1
            transfer.receive_at = None

        if transfer.edges < 2 * settings.bits and self.cycle == transfer.next_edge:
            leading = transfer.edges % 2 == 0
            self._set_pin(settings.clock, settings.cpol ^ leading)
            if leading != settings.cpha:
                if settings.rx is not None:
                    transfer.receive_at = self.cycle + SAMPLE_LATENCY
            else:
                index = (transfer.edges + 1) // 2
                if index < settings.bits:
                    self._launch(transfer, index)
            transfer.edges += 1
            transfer.next_edge += self.half_period

        if transfer.edges != 2 * settings.bits or transfer.receive_at is not None:
            return False
        if settings.rx is not None:
            self.rx_shift = transfer.received
            self.rx_parity ^= self.rx_shift.bit_count() & 1
            self.last_rx_edge = transfer.next_edge - (1 if settings.cpha else 2) * self.half_period
            if not settings.capture_only:
                self.rx_fifo.append(self.rx_shift)
        self._transfer = None
        self.pc += 1
        return True
