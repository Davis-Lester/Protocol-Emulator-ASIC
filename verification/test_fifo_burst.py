"""Check burst acceptance, commit ordering, and interruption at byte boundaries."""

import unittest

from model.engine import Engine
from model.fifo_spi import FifoSPI
from tools.swd_host import EngineSPI


class BurstTests(unittest.TestCase):
    def setUp(self):
        self.engine = Engine()
        self.spi = FifoSPI(self.engine)
        self.host = EngineSPI(self.exchange, timeout=1)

    def exchange(self, frame):
        self.spi.tick()
        result = bytearray()
        for byte in frame:
            for _ in range(159):
                self.spi.tick(cs_n=False)
            reply, _ = self.spi.tick(cs_n=False, mosi=byte)
            result.append(reply)
        self.spi.tick()
        return bytes(result)

    def test_partial_write_then_reject_overflow(self):
        self.host.command(7, b"A")
        self.exchange(bytes((0x0a, 4)) + b"BCD")
        self.assertEqual(bytes(self.engine.tx_fifo), b"A")
        with self.assertRaisesRegex(OSError, "status 5"):
            self.host.write_tx_burst(b"BCDE")
        self.assertEqual(bytes(self.engine.tx_fifo), b"A")
        self.host.write_tx_burst(b"BCD")
        self.assertEqual(bytes(self.engine.tx_fifo), b"ABCD")

    def test_read_snapshot_and_interrupted_response(self):
        self.engine.rx_fifo.extend(b"ABCD")
        self.assertEqual(self.exchange(bytes((0x0b, 1, 2, 0))), bytes(4))
        self.assertEqual(self.host.read_rx_burst(1), b"C")
        with self.assertRaisesRegex(OSError, "status 6"):
            self.host.read_rx_burst(2)
        self.assertEqual(self.host.command(8, read=1), b"D")
        self.assertFalse(self.engine.rx_fifo)

    def test_acceptance_edge_pop_can_use_new_data(self):
        self.engine.load_program([0x800000, 0])
        self.engine.start()
        self.host.write_tx_burst(b"ABCD")
        self.assertEqual(self.engine.tx_shift, ord("A"))
        self.assertEqual(bytes(self.engine.tx_fifo), b"BCD")

    def test_full_rx_can_push_on_burst_read_edge(self):
        self.engine.load_program([0xb00000, 0])
        self.engine.rx_fifo.extend(b"ABCD")
        self.engine.start()
        self.assertEqual(self.host.read_rx_burst(4), b"ABCD")
        self.assertEqual(bytes(self.engine.rx_fifo), bytes(1))

    def test_reset_drops_staged_request_and_requires_cs_high(self):
        self.spi.tick()
        for byte in (0x0a, 2, 0xaa):
            self.spi.tick(cs_n=False, mosi=byte)
        self.spi.tick(cs_n=False, reset=True)
        for byte in (0xbb, 0x07, 1, 0xcc):
            self.spi.tick(cs_n=False, mosi=byte)
        self.assertFalse(self.engine.tx_fifo)
        self.host.write_tx_burst(b"D")
        self.assertEqual(bytes(self.engine.tx_fifo), b"D")
