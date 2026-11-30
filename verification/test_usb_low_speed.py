"""Independent low-speed USB wire fixture and transaction checks."""

from itertools import accumulate
import unittest

from model.usb_low_speed import Device, Line, Receiver, crc16, crc5


# Time is measured in 1/256 of the receiver clock period in the fixture.
SUBTICKS = 256
HOST_BIT = 16 * SUBTICKS


def bits_of(value, count):
    return [(value >> bit) & 1 for bit in range(count)]


def wire_crc(bits, order, normal_poly):
    """Reference CRC using the nonreflected polynomial and MSB feedback."""
    mask = (1 << order) - 1
    reg = mask
    for bit in bits:
        feedback = (reg >> (order - 1)) ^ bit
        reg = (reg << 1) & mask
        if feedback:
            reg ^= normal_poly
    return sum(value << i for i, value in enumerate(reversed_bits(reg ^ mask, order)))


def reversed_bits(value, count):
    return [(value >> bit) & 1 for bit in range(count - 1, -1, -1)]


def token(pid_byte, address=0, endpoint=0):
    fields = address | endpoint << 7
    checksum = wire_crc(bits_of(fields, 11), 5, 0x05)
    return bytes((0x80, pid_byte)) + (fields | checksum << 11).to_bytes(2, "little")


def data_packet(pid_byte, payload):
    bits = [bit for byte in payload for bit in bits_of(byte, 8)]
    checksum = wire_crc(bits, 16, 0x8005)
    return bytes((0x80, pid_byte)) + payload + checksum.to_bytes(2, "little")


def wire(raw, stuffing=True):
    bits = [bit for byte in raw for bit in bits_of(byte, 8)]
    if stuffing:
        symbols = []
        start = 0
        for end in range(6, len(bits) + 1):
            if end - start >= 6 and bits[end - 6:end] == [1] * 6:
                symbols.extend(bits[start:end])
                symbols.append(0)
                start = end
        bits = symbols + bits[start:]
    parity = accumulate(1 - bit for bit in bits)
    return [Line.K if n % 2 else Line.J for n in parity] + [Line.SE0, Line.SE0, Line.J]


class Host:
    def __init__(self, device):
        self.device = device
        self.cycle = 0

    def tick(self, line=Line.J):
        driven = self.device.tick(line)
        self.cycle += 1
        return driven

    def idle(self, ticks):
        for _ in range(ticks):
            if self.tick() is not None:
                raise AssertionError("unexpected reply")

    def send(self, raw, phase=0, ppm=0, jitter=0, *, stuffing=True,
             eop_ticks=None, drop_last_data_symbol=False):
        symbols = wire(raw, stuffing=stuffing)
        if drop_last_data_symbol:
            del symbols[-4]
        # Cycle-independent host clock with bounded deterministic edge jitter.
        period = HOST_BIT * (1_000_000 + ppm) // 1_000_000
        start = self.cycle * SUBTICKS + phase
        boundaries = [start + i * period + (i % 3 - 1) * jitter
                      for i in range(len(symbols) + 1)]
        if eop_ticks is not None:
            boundaries[-2] = boundaries[-4] + eop_ticks * SUBTICKS
            boundaries[-3] = (boundaries[-4] + boundaries[-2]) // 2
            boundaries[-1] = boundaries[-2] + period
        boundaries[0] = start
        while self.cycle * SUBTICKS < start:
            if self.tick() is not None:
                raise AssertionError("reply before host launch")
        for symbol, end in zip(symbols, boundaries[1:]):
            while self.cycle * SUBTICKS < end:
                if self.tick(symbol) is not None:
                    raise AssertionError("device drove during host packet")
        return boundaries[-2]

    def receive(self, testcase, raw, eop):
        """Compare every driven tick against independently serialized response."""
        expected = [line for line in wire(raw) for _ in range(16)]
        for _ in range(120):
            launch = self.cycle
            first = self.tick()
            if first is not None:
                break
        else:
            testcase.fail("device response timeout")
        testcase.assertEqual([first] + [self.tick() for _ in expected[1:]], expected)
        testcase.assertIsNone(self.tick(), "device failed to release the bus")
        latency = launch * SUBTICKS - eop
        testcase.assertGreaterEqual(latency, 3 * HOST_BIT)
        testcase.assertLessEqual(latency, 5 * HOST_BIT)
        return latency / SUBTICKS


class USBLowSpeedTests(unittest.TestCase):
    def test_crc_golden_values(self):
        self.assertEqual(crc5(0), 0x02)
        self.assertEqual(crc16(b"123456789"), 0xB4C8)
        self.assertEqual(token(0x2D), bytes.fromhex("80 2d 00 10"))
        self.assertEqual(data_packet(0xC3, b""), bytes.fromhex("80 c3 00 00"))

    def test_sample_phase_drift_and_turnaround(self):
        # All sixteen subcycle phases at five host rates. The test data
        # forces stuffing across byte boundaries.
        payload = bytes.fromhex("ff f7 ff 00 55 80 7f 00")
        for ppm in (-15000, -7500, 0, 7500, 15000):
            for phase in range(0, SUBTICKS, 16):
                with self.subTest(ppm=ppm, phase=phase):
                    device = Device(37)
                    host = Host(device)
                    host.idle(16)
                    host.send(token(0xE1, 37), phase, ppm, SUBTICKS // 2)
                    host.idle(48)
                    eop = host.send(data_packet(0xC3, payload), phase, ppm, SUBTICKS // 2)
                    host.receive(self, bytes.fromhex("80 d2"), eop)
                    self.assertEqual(device.take_out(), payload)
                    host.idle(48)
                    eop = host.send(token(0x69, 37, 1), phase, ppm, SUBTICKS // 2)
                    host.receive(self, bytes.fromhex("80 5a"), eop)

    def test_reject_bad_packets_without_committing(self):
        payload = b"ABCDEFGH"
        good = data_packet(0xC3, payload)
        malformed = (
            (data_packet(0xD3, payload), {}, "pid"),
            (good[:-1] + bytes((good[-1] ^ 8,)), {}, "crc16"),
            (data_packet(0xC3, b"\xff" * 8), {"stuffing": False}, "stuff"),
            (good[:-1], {}, "crc16"),
            (good, {"eop_ticks": 8}, "eop"),
            (data_packet(0xC3, b"x" * 9), {}, "packet length"),
            (bytes((0,)) + good[1:], {}, "sync"),
        )
        for raw, params, error in malformed:
            with self.subTest(error=error):
                device = Device()
                host = Host(device)
                host.idle(16)
                host.send(token(0xE1))
                host.idle(48)
                host.send(raw, **params)
                host.idle(130)
                self.assertIsNone(device.take_out())
                self.assertEqual(device.last_reception.error, error)
                # The following good transaction still accepts DATA0.
                host.send(token(0xE1))
                host.idle(48)
                host.receive(self, b"\x80\xd2", host.send(good))
                self.assertEqual(device.take_out(), payload)

    def test_stuffed_zero_required_before_eop(self):
        # The sixth logical one in the final run is the last CRC bit.
        packet = bytes.fromhex("80 c3 02 38 fe fd")
        self.assertEqual(packet, data_packet(0xC3, bytes.fromhex("02 38")))
        device = Device()
        host = Host(device)
        host.idle(16)
        host.send(token(0xE1))
        host.idle(48)
        host.send(packet, drop_last_data_symbol=True)
        host.idle(130)
        self.assertEqual(device.last_reception.error, "stuff")
        self.assertIsNone(device.take_out())
        host.send(token(0xE1))
        host.idle(48)
        host.receive(self, bytes.fromhex("80 d2"), host.send(packet, eop_ticks=17))
        self.assertEqual(device.take_out(), bytes.fromhex("02 38"))

    def test_bad_token_crc_wrong_address_and_late_data_are_silent(self):
        device = Device(37)
        host = Host(device)
        host.idle(16)
        good = token(0xE1, 37)
        for raw, pause in ((good[:-1] + bytes((good[-1] ^ 8,)), 48),
                           (token(0xE1, 38), 48), (good, 320)):
            host.send(raw)
            host.idle(pause)
            host.send(data_packet(0xC3, b"A"))
            host.idle(130)
            self.assertIsNone(device.take_out())

    def test_out_duplicate_and_backpressure(self):
        device = Device()
        host = Host(device)
        host.idle(16)

        def transfer(pid, payload, reply):
            host.send(token(0xE1))
            host.idle(48)
            host.receive(self, bytes((0x80, reply)), host.send(data_packet(pid, payload)))
            host.idle(48)

        transfer(0xC3, b"A", 0xD2)
        transfer(0xC3, b"A", 0xD2)  # Lost ACK. Re-ACK without a second slot.
        transfer(0x4B, b"B", 0x5A)  # New data waits for room.
        self.assertEqual(device.take_out(), b"A")
        transfer(0xC3, b"A", 0xD2)
        self.assertIsNone(device.take_out())
        transfer(0x4B, b"B", 0xD2)
        self.assertEqual(device.take_out(), b"B")
        self.assertIsNone(device.take_out())

    def test_in_retransmission_and_ack_window(self):
        device = Device()
        host = Host(device)
        payload = bytearray.fromhex("00 ff 12 34 56 78 9a bc")
        original = bytes(payload)
        self.assertTrue(device.queue_in(1, payload))
        payload[0] = 0xff
        self.assertFalse(device.queue_in(1, b"B"))
        host.idle(16)
        for _ in range(2):
            host.receive(self, data_packet(0xC3, original), host.send(token(0x69, endpoint=1)))
            host.idle(320)
            host.send(b"\x80\xd2")  # Too late for this transaction.
            self.assertFalse(device.queue_in(1, b"B"))
            host.idle(48)
        host.receive(self, data_packet(0xC3, original), host.send(token(0x69, endpoint=1)))
        host.idle(48)
        host.send(b"\x80\xd2")
        self.assertTrue(device.queue_in(1, b"B"))
        host.idle(48)
        host.receive(self, data_packet(0x4B, b"B"), host.send(token(0x69, endpoint=1)))
        host.idle(48)
        host.send(b"\x80\xd2")
        host.idle(48)
        host.receive(self, b"\x80\x5a", host.send(token(0x69, endpoint=1)))

    def test_setup_replaces_control_state_and_bus_reset_discards_slots(self):
        device = Device(37)
        host = Host(device)
        host.idle(16)
        self.assertTrue(device.queue_in(0, b"stale"))
        for setup in (b"12345678", b"87654321"):
            host.send(token(0x2D, 37))
            host.idle(48)
            host.receive(self, b"\x80\xd2", host.send(data_packet(0xC3, setup)))
            host.idle(48)
        self.assertEqual(device.take_setup(), b"87654321")
        self.assertTrue(device.queue_in(0, b""))
        host.receive(self, data_packet(0x4B, b""), host.send(token(0x69, 37)))
        for _ in range(100):
            self.assertIsNone(host.tick(Line.SE0))
        host.idle(48)
        self.assertEqual(device.address, 0)
        self.assertIsNone(device.take_setup())
        host.receive(self, b"\x80\x5a", host.send(token(0x69)))

    def test_keepalive_is_not_a_packet_or_reset(self):
        receiver = Receiver()
        trace = [Line.J] * 16 + [Line.SE0] * 32 + [Line.J] * 48
        self.assertTrue(all(receiver.tick(symbol) is None for symbol in trace))
