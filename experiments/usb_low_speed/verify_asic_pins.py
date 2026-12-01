"""Verify the ASIC's USB pins with independently timed host packets."""

import argparse
from contextlib import contextmanager
import ctypes as ct
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from model.usb_low_speed import Line
from tools.usb_hid_host import write_report
from verification.test_usb_hid_control import DATA0, DATA1, HidTransactions
from verification.test_usb_low_speed import HOST_BIT, SUBTICKS, Host, data_packet, token, wire


class Pins:
    def __init__(self, library):
        self.lib = library
        self.handle = library.pins_create()
        self.now = 0
        self.cycle = 1
        self.clock = self.reset_n = 0
        self.enable = 1
        self.ui = 0x0c  # USB strap and SPI deselect.
        self.uio = 0x20  # Low-speed J.
        self.eval_at(0)

    def close(self):
        self.lib.pins_destroy(self.handle)

    def eval_at(self, time):
        self.now = time
        self.outputs = self.lib.pins_eval(
            self.handle, time, self.clock, self.reset_n, self.enable, self.ui, self.uio,
        )

    def before_rise(self, time):
        if not self.now <= time <= self.cycle * SUBTICKS:
            raise ValueError("Pin event outside current clock interval")
        fall = self.cycle * SUBTICKS - SUBTICKS // 2
        if self.clock and fall <= time:
            self.clock = 0
            self.eval_at(fall)

    def set_line_at(self, line, time):
        self.before_rise(time)
        # J, K, SE0 and SE1 correspond to {VP,VM} = 01,10,00,11.
        self.uio = (0x20, 0x10, 0, 0x30)[line]
        self.eval_at(time)

    def step(self, count=1):
        for _ in range(count):
            time = self.cycle * SUBTICKS
            self.before_rise(time)
            self.clock = 1
            self.eval_at(time)
            self.cycle += 1

    def boot(self, phase):
        self.step(10)
        if self.outputs != 0:
            raise AssertionError("ASIC drove outputs during reset")
        time = self.now + phase
        self.before_rise(time)
        self.reset_n = 1
        self.eval_at(time)
        self.step(10)
        if self.outputs != 0x204746:
            raise AssertionError(f"Unexpected USB mode or idle pins {self.outputs:06x}")
        self.ui = 4
        self.eval_at(self.now)

    def exchange(self, frame):
        self.ui = 0
        self.step(10)
        samples = bytearray()
        for byte in frame:
            reply = 0
            for bit in range(7, -1, -1):
                self.ui = ((byte >> bit) & 1) << 1
                self.step(10)
                reply = (reply << 1) | ((self.outputs >> 16) & 1)
                self.ui |= 1
                self.step(10)
            samples.append(reply)
        self.ui = 4
        self.step(10)
        return bytes(samples)

    def sample(self):
        self.step()
        if self.outputs & 0xff40 != 0x4740:
            raise AssertionError(f"USB pad enables or SOFTCON changed: {self.outputs:06x}")
        if self.outputs & 4:
            return None
        vp, vm = self.outputs & 1, (self.outputs >> 1) & 1
        return Line(vp | ((vp == vm) << 1))


class AsyncHost(Host):
    def __init__(self, pins, phase, ppm, jitter):
        self.pins = pins
        self.phase = phase
        self.period = round(HOST_BIT * (1 + ppm / 1_000_000))
        self.jitter = jitter

    @property
    def cycle(self):
        return self.pins.cycle

    def tick(self, line=Line.J):
        self.pins.set_line_at(line, self.pins.now)
        return self.pins.sample()

    def silent_until(self, time):
        while self.cycle * SUBTICKS < time:
            if self.pins.sample() is not None:
                raise AssertionError("Unexpected USB reply or bus contention")

    def send(self, raw, *, stuffing=True, eop_ticks=None):
        symbols = wire(raw, stuffing=stuffing)
        start = self.cycle * SUBTICKS + self.phase
        edges = [start] + [start + i * self.period + (i % 3 - 1) * self.jitter
                           for i in range(1, len(symbols) + 1)]
        if eop_ticks is not None:
            edges[-2] = edges[-4] + eop_ticks * SUBTICKS
            edges[-3] = (edges[-4] + edges[-2]) // 2
            edges[-1] = edges[-2] + self.period
        for symbol, time in zip(symbols, edges):
            self.silent_until(time)
            self.pins.set_line_at(symbol, time)
        self.silent_until(edges[-1])
        return edges[-2]

    def bus_reset(self, ticks):
        start = self.cycle * SUBTICKS + self.phase
        self.silent_until(start)
        self.pins.set_line_at(Line.SE0, start)
        end = start + ticks * SUBTICKS
        self.silent_until(end)
        self.pins.set_line_at(Line.J, end)
        self.idle(48)


class AsicUsbTests(HidTransactions, unittest.TestCase):
    @contextmanager
    def trial(self, phase, ppm=0):
        pins = Pins(self.library)
        try:
            pins.boot(phase)
            self.host = AsyncHost(pins, phase, ppm, SUBTICKS // 2)
            self.address = 0
            yield pins
        finally:
            pins.close()

    def read_device_header(self):
        self.setup(0x80, 6, 0x0100, length=8)
        self.expect_read([bytes.fromhex("12 01 00 02 00 00 00 08")])

    def test_host_clock_and_phase_sweep(self):
        report = bytes.fromhex("ff f7 ff 00 55 80 7f 00")
        for ppm in (-15000, -7500, 0, 7500, 15000):
            for phase in range(1, SUBTICKS, 16):
                with self.subTest(ppm=ppm, phase=phase), self.trial(phase, ppm) as pins:
                    self.read_device_header()
                    self.set_address()
                    write_report(pins.exchange, report)
                    self.set_configuration()
                    self.expect_in(data_packet(DATA0, report), endpoint=1, ack=True)

    def test_usb_bus_reset_phase(self):
        for phase in range(1, SUBTICKS, 16):
            with self.subTest(phase=phase), self.trial(phase):
                self.set_address()
                self.setup(0, 5, 22)
                self.expect_in(data_packet(DATA1, b""))
                self.host.bus_reset(240_000 if phase == 1 else 100)
                self.host.send(token(0x69, self.address))
                self.host.idle(130)
                self.address = 0
                self.read_device_header()

    def test_malformed_setup_recovery(self):
        payload = struct.pack("<BBHHH", 0x80, 6, 0x0100, 0, 8)
        good = data_packet(DATA0, payload)
        setup_token = token(0x2d)
        cases = (
            ("PID", setup_token, data_packet(0xD3, payload), {}),
            ("CRC5", setup_token[:-1] + bytes((setup_token[-1] ^ 8,)), good, {}),
            ("CRC16", setup_token, good[:-1] + bytes((good[-1] ^ 8,)), {}),
            ("bit stuffing", setup_token, data_packet(DATA0, b"\xff" * 8), {"stuffing": False}),
            ("truncated", setup_token, good[:-1], {}),
            ("short EOP", setup_token, good, {"eop_ticks": 8}),
            ("SYNC", setup_token, b"\x00" + good[1:], {}),
        )
        for label, request, packet, options in cases:
            with self.subTest(packet=label), self.trial(97, 15000):
                self.host.send(request)
                self.host.idle(48)
                self.host.send(packet, **options)
                self.host.idle(130)
                self.read_device_header()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path, help="Compiled ASIC pin simulation library")
    args = parser.parse_args()
    lib = ct.CDLL(str(args.library.resolve()))
    lib.pins_create.argtypes = []
    lib.pins_create.restype = ct.c_void_p
    lib.pins_destroy.argtypes = [ct.c_void_p]
    lib.pins_destroy.restype = None
    lib.pins_eval.argtypes = [ct.c_void_p, ct.c_uint64] + [ct.c_uint8] * 5
    lib.pins_eval.restype = ct.c_uint32
    AsicUsbTests.library = lib
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(AsicUsbTests)
    return int(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
