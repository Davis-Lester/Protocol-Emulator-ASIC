"""Versioned assembly and host result-handling regressions."""

import unittest

from experiments.programmable_serial.images import jtag_image, spi_image, swd_image
from tools.assembler import AssemblyError, assemble, disassemble
from tools.serial_host import load, read_result, start


class Wire:
    def __init__(self, steps):
        self.steps = iter(steps)

    def __call__(self, frame):
        opcode, payload, response_status, reply = next(self.steps)
        expected = bytes((opcode, len(payload))) + payload
        if frame[:len(expected)] != expected:
            raise AssertionError(f"Expected SPI request {expected.hex()}, got {frame.hex()}")
        data = expected + bytes((response_status, len(reply))) + reply
        return data.ljust(len(frame), b"\0")


class V2Tests(unittest.TestCase):
    def test_round_trip_preserves_images_already_checked_against_rtl(self):
        images = [*(spi_image(mode) for mode in range(4)), jtag_image(32), swd_image()]
        for image in images:
            self.assertEqual(assemble(disassemble(image, isa=2), isa=2), image)

    def test_label_and_legacy_decoder_guard(self):
        source = "BRRX 1, done\nTRAP 2\ndone: HALT"
        self.assertEqual(assemble(source, isa=2), [0xe00214, 0xf00002, 0])
        with self.assertRaises(AssemblyError):
            assemble(source)
        for source in ("BRPARITY 2, 0", "BRRX 1, 1", "SERIAL P3, P3, -, 1, MSB, 0, FIFO, FIFO"):
            with self.assertRaises(AssemblyError):
                assemble(source, isa=2)
        with self.assertRaises(AssemblyError):
            disassemble([0xe40004], isa=2)

    def test_capability_config_load_and_result_wire_order(self):
        wire = Wire([
            (12, b"", 0, b"\x01\x01"), (1, b"", 0, b""), (9, b"", 0, b""),
            (13, b"\x00\x0a\x00\x40", 0, b""), (12, b"", 0, b"\x02\x01"),
            (5, b"\x04", 0, b""), (2, b"\x01", 0, b""), (3, bytes(3), 0, b""),
            (4, b"", 0, b""), (6, b"", 0, b""),
            (0, b"", 0, b"\x02\x09\0\0\0\0"),
            (0, b"", 0, b"\x02\x0c\0\0\0\x04"),
            (11, b"\x04", 0, b"ABCD"),
        ])
        load(wire, [0], half_period=10, fifo_timeout=64, open_drain=4)
        start(wire)
        self.assertEqual(read_result(wire, 4), b"ABCD")

    def test_parity_trap_blocks_tentative_read_and_legacy_rejects_v2_load(self):
        wire = Wire([(0, b"", 0, b"\x02\x0e\x25\0\0\x04")])
        with self.assertRaisesRegex(OSError, "0x25"):
            read_result(wire, 4)
        wire = Wire([(12, b"", 1, b"")])
        with self.assertRaises(OSError):
            load(wire, [0], half_period=10, fifo_timeout=64)
