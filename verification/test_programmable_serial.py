"""Contract checks for the opt-in packed-serial cycle model."""

import itertools
import unittest

from experiments.programmable_serial.engine import SerialEngine, SerialWord, branch_rx
from experiments.programmable_serial.images import spi_image, v1
from model.engine import Engine, Fault, HostError


def start(words, *, half_period=3, timeout=5):
    engine = SerialEngine(half_period, timeout)
    engine.load_program(words)
    engine.start()
    return engine


class PackedSerialTests(unittest.TestCase):
    def test_spi_waits_with_cs_high_on_empty_tx_and_full_rx(self):
        engine = start(spi_image(3))
        engine.run(2)
        self.assertTrue(all(row.uio_out & 9 == 9 for row in engine.run(10)))
        engine.write_tx_burst((1, 2, 3, 4))
        engine.run(300)
        self.assertEqual(len(engine.rx_fifo), 4)
        engine.write_tx(5)
        engine.run(100, pins=4)
        self.assertEqual((engine.pc, engine.uio_out & 9, len(engine.rx_fifo)), (7, 9, 4))
        self.assertTrue(all(row.uio_out & 9 == 9 for row in engine.run(10)))
        self.assertEqual(engine.tick(rx_read=True).host_rx, 0)
        self.assertEqual(engine.read_rx_burst(4), bytes((0, 0, 0, 255)))

    def test_exact_sample_cycle_all_phase_order_and_length_combinations(self):
        tx_byte = 0xA6
        for cpol, cpha, msb, bits in itertools.product((False, True), (False, True), (False, True), range(1, 9)):
            with self.subTest(cpol=cpol, cpha=cpha, msb=msb, bits=bits):
                spec = SerialWord(3, bits, tx=1, rx=2, msb=msb, cpol=cpol, cpha=cpha)
                self.assertEqual(SerialWord.decode(spec.encode()), spec)
                engine = start([v1("OE 15, 11"), spec.encode(), v1("HALT")])
                engine.write_tx(tx_byte)
                self.assertTrue(engine.tick().retired)
                admit = engine.tick()
                self.assertEqual((admit.tx_count, admit.rx_count, admit.uio_oe), (0, 0, 11))
                self.assertEqual(bool(admit.uio_out & 8), cpol)
                wire_bits = [((0x6B >> index) & 1) for index in range(bits)]
                sample_at = {3 * (2 * i + 1 + int(cpha)): bit for i, bit in enumerate(wire_bits)}
                edges, transmitted, retired_at = [], [], None
                last_clock = cpol
                for time in range(1, 3 * 2 * bits + 2 * int(cpha) + 1):
                    # Opposite levels surrounding the selected tick expose an
                    # off-by-one historical sample, even for repeated bits.
                    data = sample_at.get(time, 1 - sample_at.get(time - 1, sample_at.get(time + 1, 1)))
                    row = engine.tick(data << 2)
                    level = bool(row.uio_out & 8)
                    if level != last_clock:
                        edges.append(time)
                        if time in sample_at:
                            transmitted.append((row.uio_out >> 1) & 1)
                    last_clock = level
                    if row.retired:
                        self.assertIsNone(retired_at)
                        retired_at = time
                    else:
                        self.assertEqual(row.rx_count, 0)
                self.assertEqual(edges, list(range(3, 6 * bits + 1, 3)))
                self.assertEqual(retired_at, 6 * bits + 2 * int(cpha))
                self.assertEqual(engine.last_rx_edge, admit.cycle + max(sample_at))
                self.assertEqual(last_clock, cpol)
                self.assertEqual(transmitted, [(tx_byte >> (7 - i if msb else i)) & 1 for i in range(bits)])
                self.assertEqual(engine.read_rx(), sum(bit << (bits - i - 1 if msb else i)
                                                      for i, bit in enumerate(wire_bits)))
                self.assertEqual(engine.rx_parity, sum(wire_bits) % 2)
                self.assertEqual(engine.tick().uio_oe, 0)

    def test_fifo_admission_rechecks_after_same_edge_host_access(self):
        serial = SerialWord(3, 2, tx=1, rx=2).encode()
        engine = start([v1("LOAD_TX 0x5a"), *[v1("PUT_RX 0")] * 4, serial, v1("HALT")])
        engine.run(5)
        row = engine.tick(tx_write=0x03)
        self.assertEqual((row.pc_before, row.pc_after, row.tx_count, row.rx_count, row.uio_out), (5, 5, 1, 4, 0))
        row = engine.tick(rx_read=True)
        self.assertEqual((row.host_rx, row.tx_count, row.rx_count, row.uio_out), (0, 0, 3, 2))
        engine.run(11, pins=4)
        self.assertEqual(len(engine.rx_fifo), 3)
        row = engine.tick(4, rx_read=True)
        self.assertTrue(row.retired)
        self.assertEqual(row.host_rx, 0)
        self.assertEqual(engine.read_rx_burst(3), bytes((0, 0, 3)))
        self.assertEqual(engine.tx_shift, 0x5A)

    def test_timeouts_leave_tx_and_preexisting_rx_unchanged(self):
        for tx_available in (False, True):
            with self.subTest(tx_available=tx_available):
                serial = SerialWord(3, 1, tx=1, rx=2, cpol=True).encode()
                engine = start([v1("OE 10, 10"), *[v1("PUT_RX 0")] * 4, serial], timeout=3)
                engine.run(5)
                if tx_available:
                    engine.write_tx(0x96)
                rows = engine.run(5)
                self.assertEqual(len(rows), 3)
                self.assertEqual(engine.fault, Fault.RX_TIMEOUT if tx_available else Fault.TX_TIMEOUT)
                self.assertEqual(len(engine.tx_fifo), int(tx_available))
                self.assertEqual(len(engine.rx_fifo), 4)
                self.assertFalse(any(row.uio_out for row in rows))
                self.assertEqual(engine.uio_oe, 0)

    def test_bounded_tx_wait_can_succeed_on_deadline_tick(self):
        engine = start([SerialWord(3, 1, tx=1).encode(), v1("HALT")], timeout=3)
        engine.run(2)
        self.assertEqual(engine.tick(tx_write=1).uio_out, 2)
        engine.run()
        self.assertFalse(engine.fault)

    def test_capture_only_and_latch_bypass_full_fifos(self):
        word = SerialWord(3, 3, tx=1, rx=2, capture_only=True, from_latch=True).encode()
        engine = start([v1("LOAD_TX 0x96"), *[v1("PUT_RX 0")] * 4, word, v1("HALT")])
        engine.write_tx_burst((1, 2, 3, 4))
        engine.run(pins=4)
        self.assertEqual(engine.fault, Fault.NONE)
        self.assertEqual(engine.rx_shift, 7)
        self.assertEqual(engine.rx_parity, 1)
        self.assertEqual(engine.tx_shift, 0x96)
        self.assertEqual(bytes(engine.tx_fifo), b"\x01\x02\x03\x04")
        self.assertEqual(engine.read_rx_burst(4), bytes(4))

    def test_stop_reset_and_deselect_cancel_every_incomplete_position(self):
        modes = ({"stop": True}, {"reset": True}, {"ena": False})
        word = SerialWord(3, 2, tx=1, rx=2, cpha=True).encode()
        words = [v1("OE 10, 10"), word, v1("HALT")]
        for event, offset in itertools.product(modes, range(1, 15)):
            with self.subTest(event=event, offset=offset):
                engine = start(words)
                engine.write_tx(0x96)
                engine.run(1 + offset, pins=4)
                row = engine.tick(4, **event)
                self.assertFalse(row.retired)
                self.assertEqual((row.uio_oe, row.rx_count, row.rx_shift), (0, 0, 0))
                self.assertEqual((len(engine.tx_fifo), engine.rx_parity, engine.last_rx_edge), (0, 0, None))
                if event.get("ena") is False:
                    with self.assertRaises(HostError):
                        engine.load_program(words)
                    self.assertFalse(engine.tick(4).running)
                    engine.tick(reset=True)
                if not engine.program_valid:
                    engine.load_program(words)
                engine.start()
                engine.write_tx(0x02)
                engine.run()
                self.assertEqual(engine.read_rx_burst(1), b"\x00")

    def test_extension_preserves_legacy_and_rejects_bad_operands(self):
        serial = SerialWord(3, 1, tx=1).encode()
        legacy = Engine()
        legacy.load_program([serial])
        legacy.start()
        self.assertEqual(legacy.tick().fault, Fault.ILLEGAL_INSTRUCTION)
        for word in (serial | (3 << 14), serial | (2 << 11), 0xE00003, 0xE00002,
                     branch_rx(0, 1, parity=True) | (1 << 18), 0xE20404):
            with self.subTest(word=hex(word)):
                engine = start([word])
                row = engine.tick()
                self.assertEqual(row.fault, Fault.ILLEGAL_INSTRUCTION)
                self.assertEqual(row.tx_count, 0)
        engine = start([branch_rx(1, 1)])
        self.assertEqual(engine.tick().fault, Fault.PC_RANGE)
        engine = start([v1("CLEAR_RX"), branch_rx(3, 0, parity=True), v1("TRAP 1"), v1("HALT")])
        engine.run()
        self.assertFalse(engine.fault)

    def test_configuration_is_stopped_only_and_bounded(self):
        engine = start([v1("HALT")])
        with self.assertRaises(HostError):
            engine.configure_serial(4, 5)
        engine.tick()
        for half_period, timeout in ((2, 5), (65536, 5), (3, 0), (3, 65536)):
            with self.assertRaises(ValueError):
                engine.configure_serial(half_period, timeout)
        engine.configure_serial(7, 11)
        engine.tick(reset=True)
        self.assertEqual((engine.half_period, engine.fifo_timeout), (7, 11))


if __name__ == "__main__":
    unittest.main()
