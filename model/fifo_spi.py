"""FIFO SPI reference model at byte-completion boundaries.

Drive one system edge per tick. Pass mosi only on the edge where the final
bit of a byte is accepted. Clock and synchronizer details belong in pin tests.
"""

from collections import deque


class FifoSPI:
    def __init__(self, engine):
        self.engine = engine
        self.armed = False
        self.request = bytearray()
        self.reply = None

    def tick(self, pins=0, *, cs_n=True, mosi=None, reset=False, ena=True):
        """Return (MISO byte or None, engine trace) for this system edge."""
        miso = None
        if reset or not ena:
            self.armed = False
        if reset or not ena or cs_n:
            self.request.clear()
            self.reply = None
            if ena and not reset and cs_n and not self.engine.needs_reset:
                self.armed = True
        elif self.armed and mosi is not None:
            if self.reply is not None:
                miso = self.reply.popleft() if self.reply else 0
            else:
                miso = 0
                self.request.append(mosi)
                if len(self.request) >= 2 and len(self.request) == 2 + self.request[1]:
                    self.reply = deque(self._accept(self.request[0], self.request[2:]))
        trace = self.engine.tick(pins, reset=reset, ena=ena)
        return miso, trace

    def _accept(self, command, payload):
        size = len(payload)
        if command in (7, 0x0a):
            valid_size = size == 1 if command == 7 else 1 <= size <= 4
            if not valid_size:
                return b"\x02\x00"
            if len(self.engine.tx_fifo) + size > 4:
                return b"\x05\x00"
            self.engine.write_tx_burst(payload)
            return b"\x00\x00"
        if command in (8, 0x0b):
            if size != (0 if command == 8 else 1):
                return b"\x02\x00"
            count = 1 if command == 8 else payload[0]
            if not 1 <= count <= 4:
                return b"\x04\x00"
            if len(self.engine.rx_fifo) < count:
                return b"\x06\x00"
            return bytes((0, count)) + self.engine.read_rx_burst(count)
        return b"\x01\x00"
