"""Exercise the MAC against PHY traces and Python's independent CRC."""

import unittest
import zlib

from model.ethernet_rmii import RmiiMac, ethernet_fcs


PREAMBLE = bytes.fromhex("55 55 55 55 55 55 55 d5")
HEADER = bytes.fromhex("02 00 00 00 00 01 02 00 00 00 00 02 88 b5")


def peer_frame(body):
    return body + zlib.crc32(body).to_bytes(4, "little")


def phy_trace(wire_bytes):
    bits = int.from_bytes(wire_bytes, "little")
    return [(bits >> offset) & 3 for offset in range(0, len(wire_bytes) * 8, 2)
            for _ in range(10)]


def drive_rx(mac, trace, error_at=None):
    return [mac.tick(rx_dv=True, rxd=dibit, rx_er=tick == error_at)
            for tick, dibit in enumerate(trace)]


class EthernetRmiiTests(unittest.TestCase):
    def test_fcs_octet_order_and_crc_reference(self):
        self.assertEqual(ethernet_fcs(b"123456789"), bytes.fromhex("26 39 f4 cb"))
        for length in (0, 14, 60, 124, 128):
            body = bytes(range(length))
            self.assertEqual(ethernet_fcs(body), peer_frame(body)[length:])

    def test_tx_padding_symbols_and_exact_interframe_gap(self):
        mac = RmiiMac()
        short = HEADER + b"abc"
        maximum = HEADER + bytes(range(110))
        mac.queue_tx(short)
        self.assertTrue(mac.tx_busy)
        with self.assertRaises(BufferError):
            mac.queue_tx(maximum)
        for frame, length in ((short.ljust(60, b"\x00"), 2880), (maximum, 5440)):
            expected = phy_trace(PREAMBLE + peer_frame(frame))
            self.assertEqual(len(expected), length)
            for dibit in expected:
                pins = mac.tick()
                self.assertTrue(pins.en)
                self.assertEqual(pins.data, dibit)
            self.assertFalse(mac.tx_busy)
            if frame != maximum:
                mac.queue_tx(maximum)
                for _ in range(480):
                    pins = mac.tick()
                    self.assertEqual((pins.en, pins.data), (False, 0))
        self.assertEqual(mac.tx_sent, 2)
        self.assertFalse(mac.tick().en)

    def test_tx_validates_length_and_snapshots_host_memory(self):
        mac = RmiiMac()
        for bad in (HEADER[:-1], bytes(125)):
            with self.assertRaises(ValueError):
                mac.queue_tx(bad)
        with self.assertRaises(TypeError):
            mac.queue_tx(60)
        self.assertFalse(mac.tx_busy)
        frame = bytearray(HEADER + bytes(range(46)))
        expected = phy_trace(PREAMBLE + peer_frame(frame))
        mac.queue_tx(frame)
        frame[:] = bytes(len(frame))
        self.assertEqual([mac.tick().data for _ in expected], expected)

    def test_rx_alignment_at_all_reference_offsets(self):
        for phase in range(10):
            for body_size in (60, 124):
                with self.subTest(phase=phase, body_size=body_size):
                    mac = RmiiMac()
                    for _ in range(phase):
                        mac.tick(rxd=3, rx_er=True)
                    frame = HEADER + bytes(range(body_size - len(HEADER)))
                    # The PHY can expose a shortened preamble in this model.
                    preamble = PREAMBLE[5:] if phase % 2 else PREAMBLE
                    trace = phy_trace(preamble + peer_frame(frame))
                    drive_rx(mac, trace)
                    self.assertFalse(mac.rx_pending)
                    mac.tick()
                    self.assertEqual(mac.take_rx(), frame)
                    self.assertEqual(mac.rx_received, 1)
                    self.assertFalse(mac.rx_drops)

    def test_rx_errors_drop_and_next_frame_recovers(self):
        frame = HEADER + bytes(range(46))
        wire = PREAMBLE + peer_frame(frame)
        valid = phy_trace(wire)
        faults = (
            ("fcs", phy_trace(wire[:-1] + bytes((wire[-1] ^ 1,))), None),
            ("preamble", phy_trace(b"\x00" + wire[1:]), None),
            ("runt", phy_trace(PREAMBLE + peer_frame(frame[:-1])), None),
            ("oversize", phy_trace(PREAMBLE + peer_frame(frame + bytes(65))), None),
            ("alignment", valid[:-1], None),
            ("alignment", valid[:-10], None),
            ("phy_error", valid, 111),  # Error between dibit sample edges.
        )
        for cause, trace, error_tick in faults:
            with self.subTest(cause=cause, trace_length=len(trace)):
                mac = RmiiMac()
                drive_rx(mac, trace, error_tick)
                mac.tick()
                mac.tick()
                self.assertEqual(mac.rx_drops, {cause: 1})
                self.assertIsNone(mac.take_rx())
                drive_rx(mac, valid)
                mac.tick()
                self.assertEqual(mac.take_rx(), frame)

    def test_rx_slot_preserves_pending_frame_under_pressure(self):
        mac = RmiiMac()
        first = HEADER + bytes(46)
        second = HEADER + bytes(range(46))
        trace = phy_trace(PREAMBLE + peer_frame(second))
        drive_rx(mac, phy_trace(PREAMBLE + peer_frame(first)))
        mac.tick()
        self.assertTrue(mac.rx_pending)
        drive_rx(mac, trace[:50])
        self.assertEqual(mac.take_rx(), first)
        drive_rx(mac, trace[50:])
        mac.tick()
        self.assertIsNone(mac.take_rx())
        self.assertEqual(mac.rx_drops, {"no_buffer": 1})
        drive_rx(mac, trace)
        mac.tick()
        self.assertEqual(mac.take_rx(), second)

    def test_tx_and_rx_overlap_with_independent_data(self):
        mac = RmiiMac()
        tx_body = HEADER + bytes(range(46))
        rx_body = HEADER + bytes(reversed(range(46)))
        expected_tx = phy_trace(PREAMBLE + peer_frame(tx_body))
        mac.queue_tx(tx_body)
        first = [mac.tick() for _ in range(7)]
        rest = drive_rx(mac, phy_trace(PREAMBLE + peer_frame(rx_body)))
        actual = first + rest
        self.assertTrue(all(pins.en for pins in actual[:len(expected_tx)]))
        self.assertEqual([pins.data for pins in actual[:len(expected_tx)]], expected_tx)
        self.assertFalse(any(pins.en for pins in actual[len(expected_tx):]))
        mac.tick()
        self.assertEqual(mac.take_rx(), rx_body)
        self.assertEqual((mac.tx_sent, mac.rx_received), (1, 1))

    def test_reset_flushes_active_tx_and_unpublished_rx(self):
        mac = RmiiMac()
        frame = HEADER + bytes(46)
        trace = phy_trace(PREAMBLE + peer_frame(frame))
        mac.queue_tx(frame)
        drive_rx(mac, trace[:500])
        mac.reset()
        self.assertFalse(mac.tick().en)
        self.assertFalse(mac.tx_busy)
        self.assertIsNone(mac.take_rx())
        self.assertEqual((mac.tx_sent, mac.rx_received), (0, 0))
        self.assertFalse(mac.rx_drops)
        drive_rx(mac, trace)
        mac.tick()
        self.assertEqual(mac.take_rx(), frame)
