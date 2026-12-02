"""Make transaction and pin vectors for RTL replay from the cycle model."""

import itertools

from model.engine import Fault

from .benchmark import run_jtag, run_spi, run_swd
from .engine import SerialEngine, SerialWord, branch_rx
from .images import v1


def reply(data):
    return int.from_bytes(bytes((0, len(data))) + bytes(data).ljust(6, b"\x00"), "big")


class VectorEngine(SerialEngine):
    """Record SPI command acceptance edges and subsequent execution edges."""

    def __init__(self, rows, half_period=10, fifo_timeout=64):
        super().__init__(half_period, fifo_timeout)
        self.rows = rows
        self._ticking = False
        self._pins = 0
        self.tick(reset=True)
        self.control(0x0D, 4, half_period << 16 | fifo_timeout)

    def record(self, reset, pins, command=0, length=0, payload=0, response=0):
        state = (self.uio_out, self.uio_oe, int(self.running), self.trap_code or self.fault,
                 self.pc, len(self.tx_fifo), len(self.rx_fifo), self.rx_parity)
        fields = (int(reset), pins, command, length, payload, response, *state)
        self.rows.append(" ".join(f"{x:x}" for x in fields))

    def control(self, command, length=0, payload=0, *, action=None):
        super().tick(self._pins)
        if action is not None:
            action()
        self.record(False, self._pins, command, length, payload)

    def load_program(self, words):
        self.control(2, 1, len(words), action=lambda: self.begin_load(len(words)))
        for word in words:
            self.control(3, 3, word, action=lambda: self.write_word(word))
        self.control(4, action=self.commit_load)

    def start(self):
        self.control(6, action=super().start)
        # Benchmark time is relative to the accepted START, as for the base model.
        self.cycle = 0

    def tick(self, pins=0, *, reset=False, ena=True, stop=False, tx_write=None, rx_read=False):
        if sum((stop, tx_write is not None, rx_read)) > 1:
            raise ValueError("one host command per core clock")
        self._ticking = True
        try:
            row = super().tick(pins, reset=reset, ena=ena, stop=stop, tx_write=tx_write, rx_read=rx_read)
        finally:
            self._ticking = False
        self._pins = pins
        if tx_write is not None:
            self.record(False, pins, 7, 1, tx_write, (5 << 56) if row.host_error else 0)
        elif rx_read:
            self.record(False, pins, 8, response=reply((row.host_rx,)) if row.host_rx is not None else 6 << 56)
        else:
            self.record(reset or not ena, pins, int(stop))
        return row

    def read_rx_burst(self, count):
        data = super().read_rx_burst(count)
        if not self._ticking:
            super().tick(self._pins)
            self.record(False, self._pins, 0x0B, 1, count, reply(data))
        return data


def make_vectors(path):
    rows = []
    for mode in range(4):
        run_spi(mode, True, VectorEngine(rows))
    run_jtag(True, VectorEngine(rows))
    for ack, bad_parity in [(ack, False) for ack in range(8)] + [(1, True)]:
        run_swd(ack, bad_parity, True, engine=VectorEngine(rows))

    # Each sampled bit differs from both neighboring input ticks. Use the
    # fastest modeled half-period and exhaustively vary order, phase and width.
    for cpol, cpha, msb, width in itertools.product((False, True), (False, True), (False, True), range(1, 9)):
        engine = VectorEngine(rows, half_period=3)
        transfer = SerialWord(3, width, tx=1, rx=2, msb=msb, cpol=cpol, cpha=cpha).encode()
        engine.load_program([v1("OE 11, 11"), transfer, v1("HALT")])
        engine.start()
        engine.tick()
        engine.tick(tx_write=0xA6)
        samples = {3 * (2 * i + 1 + cpha): (0x6B >> i) & 1 for i in range(width)}
        for time in range(1, 6 * width + 2 * cpha + 1):
            data = samples.get(time, 1 - samples.get(time - 1, samples.get(time + 1, 1)))
            engine.tick(data << 2)
        engine.tick(rx_read=True)

    # Fill RX, then free a slot on the same edge the packed transfer consumes TX.
    # A pop on the publication edge must return the oldest pre-existing entry.
    packed = SerialWord(3, 2, tx=1, rx=2, cpha=True).encode()
    fill = [v1("PUT_RX 0")] * 4
    engine = VectorEngine(rows, half_period=3, fifo_timeout=3)
    engine.load_program([*fill, packed, v1("HALT")])
    engine.start()
    engine.run(4)
    engine.tick(tx_write=3)
    engine.tick()
    engine.tick(rx_read=True)
    engine.run(13, pins=4)
    engine.tick(4, rx_read=True)
    assert engine.read_rx_burst(3) == bytes((0, 0, 3))

    for start_tx, expected in ((None, Fault.TX_TIMEOUT), (3, Fault.RX_TIMEOUT)):
        engine = VectorEngine(rows, fifo_timeout=2)
        engine.load_program([*fill, packed])
        engine.start()
        engine.tick(tx_write=start_tx)
        engine.run(7)
        assert engine.fault == expected

    for offset, reset in itertools.product(range(14), (False, True)):
        engine = VectorEngine(rows, half_period=3)
        engine.load_program([v1("OE 10, 10"), packed, v1("HALT")])
        engine.start()
        engine.tick()
        engine.tick(tx_write=3)
        if offset:
            engine.run(offset)
        engine.tick(reset=reset, stop=not reset)
        engine.tick(rx_read=True)

    for word in (0xE00002, 0xE00003, 0xE6C011, branch_rx(1, 255)):
        engine = VectorEngine(rows)
        engine.load_program([word])
        engine.start()
        engine.tick()
        assert engine.fault in (Fault.ILLEGAL_INSTRUCTION, Fault.PC_RANGE)

    path.write_text("\n".join(rows) + "\n", encoding="ascii")
    return len(rows)
