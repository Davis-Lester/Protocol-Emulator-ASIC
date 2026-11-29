"""Exercise the SPI host's command sequencing and recovery from target and transport errors."""
import unittest
from unittest.mock import Mock

from tools.swd import SWDError, SWDWait
from tools.swd_host import EngineSPI, read_id, spi_frame


class ScriptedSPI:
    """Reply to complete command frames and delay HALT by one status poll."""
    def __init__(self, acks, *, swj=False):
        self.acks = iter(acks)
        self.swj = swj
        self.running = self.finishing = False
        self.loads = []
        self.commands = []
        self.prefix = []
        self.samples = []
        self.rx = []
        self.starts = 0

    def __call__(self, frame):
        op, size = frame[:2]
        data = frame[2:2 + size]
        response = b""
        self.commands.append(op)
        if op == 0:
            flags = 8 | int(self.running) | (4 if self.rx else 0)
            response = bytes([1, flags, 0, 0, 0, len(self.rx)])
            if self.finishing:
                self.running = self.finishing = False
        elif op == 2:
            assert not self.running
            self.loads.append(data[0])
        elif op == 6:
            assert not self.running and not self.rx
            self.starts += 1
            self.running = True
            ack = next(self.acks)
            self.samples = [(ack >> bit) & 1 for bit in range(3)]
            if ack not in (2, 4):
                value = 0x2BA01477
                self.samples.extend((value >> bit) & 1 for bit in range(32))
                self.samples.append(value.bit_count() % 2)
            if self.swj and self.starts == 1:
                self.prefix = list(map(int, "0111100111100111"))
        elif op == 7:
            assert self.running
            if self.prefix:
                assert data[0] == self.prefix.pop(0)
            elif data == b"\x01":
                self.rx.append(self.samples.pop(0))
            else:
                assert data == b"\x00" and not self.samples
                self.finishing = True
        elif op == 8:
            response = bytes([self.rx.pop(0)])
        elif op == 1:
            self.running = False
        elif op == 9:
            assert not self.running
            self.rx.clear()
        assert frame[2 + size:] == bytes(2 + len(response))
        return bytes(2 + size) + bytes([0, len(response)]) + response


class SWDHostTests(unittest.TestCase):
    def test_swj_wait_twice_then_id(self):
        bus = ScriptedSPI([2, 2, 1], swj=True)
        self.assertEqual(read_id(bus, select_swj=True, wait_retries=2), 0x2BA01477)
        self.assertEqual(bus.loads, [64, 50])
        self.assertEqual(bus.starts, 3)
        self.assertFalse(bus.running)

    def test_wait_budget(self):
        for retries in (0, 2):
            with self.subTest(retries=retries):
                bus = ScriptedSPI([2] * (retries + 1))
                with self.assertRaisesRegex(SWDWait, f"WAIT after {retries + 1} attempt"):
                    read_id(bus, wait_retries=retries)
                self.assertEqual(bus.starts, retries + 1)
                self.assertEqual(bus.loads, [50])
                self.assertFalse(bus.running)

    def test_fault_and_bad_ack_end_retry_sequence(self):
        for ack, message in ((4, "FAULT"), (7, "Invalid ACK")):
            bus = ScriptedSPI([2, ack])
            with self.assertRaisesRegex(SWDError, message):
                read_id(bus, wait_retries=3)
            self.assertEqual(bus.starts, 2)
            self.assertFalse(bus.running)

    def test_initial_busy_or_bad_reply_stops_before_load(self):
        for response in (bytes(2), bytes(10), bytes([0,0,0,6,1,9,0,0,0,0])):
            exchange = Mock(return_value=response)
            with self.assertRaises(OSError):
                read_id(exchange)
            self.assertEqual(exchange.call_count, 1)

    def test_stalled_fifo_and_cleanup(self):
        bus = ScriptedSPI([1])
        def stalled(frame):
            response = bus(frame)
            if frame[0] == 0 and bus.running:
                return bytes([0,0,0,6,1,1,0,12,4,0])
            return response
        with self.assertRaises(TimeoutError):
            read_id(stalled, wait_retries=2, timeout=1e-9)
        self.assertEqual(bus.commands[-2:], [1, 9])
        self.assertEqual(bus.starts, 1)

    def test_engine_fault_aborts_polling(self):
        exchange = Mock(return_value=bytes([0,0,0,6,1,2,7,12,0,0]))
        with self.assertRaisesRegex(OSError, "fault 7 at PC 12"):
            EngineSPI(exchange, 2).wait(4)

    def test_mode_zero_framing_and_miso_sampling(self):
        observed = []
        reply = "1001100101011010"
        def exchange_gpio(wave):
            previous = 8
            samples = bytearray()
            level = 0
            self.assertEqual((wave[0], wave[-1]), (8, 8))
            for pins in wave:
                samples.append(level << 2)
                if pins & 8:
                    self.assertEqual(pins & 1, 0)
                if pins & 1 and not previous & 1:
                    self.assertFalse(pins & 8)
                    self.assertEqual(pins & 2, previous & 2)
                    level = int(reply[len(observed)])
                    observed.append((pins >> 1) & 1)
                previous = pins
            return samples
        self.assertEqual(spi_frame(exchange_gpio, bytes.fromhex("c52a")), bytes.fromhex("995a"))
        self.assertEqual(observed, list(map(int, "1100010100101010")))
