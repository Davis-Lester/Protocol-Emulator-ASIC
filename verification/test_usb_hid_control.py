"""Exercise HID enumeration at the USB wire, including lost handshakes."""

import struct
import unittest

from model.usb_hid_control import HidControl
from model.usb_low_speed import Device, Line
from verification.test_usb_low_speed import Host, data_packet, token


ACK = bytes.fromhex("80 d2")
NAK = bytes.fromhex("80 5a")
STALL = bytes.fromhex("80 1e")
DATA0, DATA1 = 0xC3, 0x4B


class SimulatedHid:
    def __init__(self):
        self.link = Device()
        self.control = HidControl(self.link, vendor_id=0x1234, product_id=0x5678)

    def tick(self, line):
        previous = self.link.last_reception
        driven = self.link.tick(line)
        current = self.link.last_reception
        if current is not previous and current.error == "bus reset":
            self.control.bus_reset()
        self.control.service()
        return driven


class HidTransactions:
    def send_out(self, pid, data_pid, payload, reply=ACK):
        self.host.send(token(pid, self.address))
        self.host.idle(48)
        eop = self.host.send(data_packet(data_pid, payload))
        self.host.receive(self, reply, eop)
        self.host.idle(48)

    def setup(self, kind, request, value, index=0, length=0):
        self.send_out(0x2D, DATA0, struct.pack("<BBHHH", kind, request, value, index, length))

    def expect_in(self, reply, endpoint=0, ack=False):
        eop = self.host.send(token(0x69, self.address, endpoint))
        self.host.receive(self, reply, eop)
        self.host.idle(48)
        if ack:
            self.host.send(ACK)
            self.host.idle(48)

    def expect_read(self, packets, *, drop_final_ack=False):
        pid = DATA1
        for index, packet in enumerate(packets):
            ack = not drop_final_ack or index != len(packets) - 1
            self.expect_in(data_packet(pid, packet), ack=ack)
            pid = DATA0 if pid == DATA1 else DATA1
        self.send_out(0xE1, DATA1, b"")

    def set_address(self, address=37):
        self.setup(0, 5, address)
        self.expect_in(data_packet(DATA1, b""), ack=True)
        self.address = address

    def set_configuration(self, value=1):
        self.setup(0, 9, value)
        self.expect_in(data_packet(DATA1, b""), ack=True)


class HidControlTests(HidTransactions, unittest.TestCase):
    def make_device(self):
        return SimulatedHid()

    def setUp(self):
        self.device = self.make_device()
        self.host = Host(self.device)
        self.address = 0
        self.host.idle(16)

    def test_enumerates_and_polls_hid_report(self):
        self.setup(0x80, 6, 0x0100, length=8)
        self.expect_read([bytes.fromhex("12 01 00 02 00 00 00 08")])
        self.set_address()
        self.setup(0x80, 6, 0x0100, length=18)
        self.expect_read([
            bytes.fromhex("12 01 00 02 00 00 00 08"),
            bytes.fromhex("34 12 78 56 00 01 00 00"),
            bytes.fromhex("00 01"),
        ])
        self.setup(0x80, 6, 0x0200, length=9)
        self.expect_read([bytes.fromhex("09 02 22 00 01 01 00 80"), bytes((50,))])
        config = bytes.fromhex(
            "09 02 22 00 01 01 00 80 32 09 04 00 00 01 03 00 00 00"
            " 09 21 11 01 00 01 22 15 00 07 05 81 03 08 00 0a"
        )
        self.setup(0x80, 6, 0x0200, length=255)
        self.expect_read([config[i:i + 8] for i in range(0, len(config), 8)])
        self.setup(0x80, 8, 0, length=1)
        self.expect_read([b"\0"])
        self.host.send(token(0x69, self.address, 1))
        self.host.idle(130)
        self.set_configuration()
        self.setup(0x80, 8, 0, length=1)
        self.expect_read([b"\1"])
        self.setup(0x81, 6, 0x2100, length=9)
        self.expect_read([bytes.fromhex("09 21 11 01 00 01 22 15"), b"\0"])
        self.setup(0x81, 6, 0x2200, length=255)
        report_descriptor = bytes.fromhex(
            "06 00 ff 09 01 a1 01 09 02 15 00 26 ff 00 75 08 95 08 81 02 c0"
        )
        self.expect_read([report_descriptor[i:i + 8] for i in range(0, 21, 8)])

        self.expect_in(data_packet(DATA0, bytes(8)), endpoint=1, ack=True)
        self.expect_in(NAK, endpoint=1)
        self.device.control.set_report(b"ABCDEFGH")
        self.expect_in(data_packet(DATA1, b"ABCDEFGH"), endpoint=1)
        self.device.control.set_report(b"12345678")
        self.expect_in(data_packet(DATA1, b"ABCDEFGH"), endpoint=1, ack=True)
        self.expect_in(data_packet(DATA0, b"12345678"), endpoint=1, ack=True)

    def test_address_changes_only_after_ack_and_setup_can_preempt(self):
        self.setup(0, 5, 22)
        self.expect_in(data_packet(DATA1, b""))
        self.host.send(token(0x69, 22))
        self.host.idle(130)
        self.expect_in(data_packet(DATA1, b""))
        self.setup(0x80, 6, 0x0100, length=8)
        self.expect_read([bytes.fromhex("12 01 00 02 00 00 00 08")])
        self.assertEqual(self.device.link.address, 0)
        self.set_address()
        self.host.send(token(0x69, 0))
        self.host.idle(130)
        self.setup(0x80, 8, 0, length=1)
        self.expect_read([b"\0"])

    def test_stall_recovery_and_interrupt_halt(self):
        self.set_address()
        self.set_configuration()
        self.expect_in(data_packet(DATA0, bytes(8)), endpoint=1, ack=True)
        self.setup(0x80, 6, 0x9900, length=6)
        self.expect_in(STALL)
        self.send_out(0xE1, DATA1, b"", reply=STALL)

        self.device.control.set_report(b"abcdefgh")
        self.expect_in(data_packet(DATA1, b"abcdefgh"), endpoint=1)
        self.setup(2, 3, 0, index=0x81)
        self.expect_in(data_packet(DATA1, b""), ack=True)
        self.expect_in(STALL, endpoint=1)
        self.setup(0x82, 0, 0, index=0x81, length=2)
        self.expect_read([b"\1\0"])
        self.device.control.set_report(b"87654321")
        self.setup(2, 1, 0, index=0x81)
        self.expect_in(data_packet(DATA1, b""), ack=True)
        self.expect_in(data_packet(DATA0, b"87654321"), endpoint=1, ack=True)
        self.setup(0x81, 10, 0, length=1)
        self.expect_read([b"\0"])
        self.setup(1, 11, 0)
        self.expect_in(data_packet(DATA1, b""), ack=True)
        self.expect_in(data_packet(DATA0, b"87654321"), endpoint=1, ack=True)

    def test_control_zlp_and_lost_final_data_ack(self):
        self.set_address()
        self.set_configuration()
        self.device.control.set_report(b"12345678")
        self.setup(0xA1, 1, 0x0100, length=16)
        self.send_out(0xE1, DATA1, b"", reply=NAK)
        self.expect_read([b"12345678", b""], drop_final_ack=True)
        self.send_out(0xE1, DATA1, b"")  # Repeat status OUT after a lost ACK.
        self.expect_in(NAK)
        self.setup(0xA1, 1, 0x0100, length=8)
        self.send_out(0xE1, DATA1, b"", reply=NAK)
        self.expect_read([b"12345678"])
        self.setup(0xA1, 1, 0x0100, length=8)
        self.expect_in(data_packet(DATA1, b"12345678"), ack=True)
        self.send_out(0xE1, DATA1, b"bad", reply=STALL)
        self.expect_in(STALL)
        self.setup(0xA1, 1, 0x0100, length=8)
        self.expect_read([b"12345678"])

    def test_hid_idle_and_reset(self):
        self.set_address()
        self.set_configuration()
        self.expect_in(data_packet(DATA0, bytes(8)), endpoint=1, ack=True)
        self.setup(0x21, 10, 0x0100)
        self.expect_in(data_packet(DATA1, b""), ack=True)
        self.setup(0xA1, 2, 0, length=1)
        self.expect_read([b"\1"])
        self.host.idle(48_000)
        self.expect_in(NAK, endpoint=1)
        self.host.idle(48_000)
        self.expect_in(data_packet(DATA1, bytes(8)), endpoint=1, ack=True)

        # Reset during an unacknowledged EP0 status packet.
        self.set_configuration(0)
        self.setup(0, 5, 22)
        self.expect_in(data_packet(DATA1, b""))
        for _ in range(100):
            self.assertIsNone(self.host.tick(Line.SE0))
        self.host.idle(48)
        self.assertEqual(self.device.link.address, 0)
        self.assertEqual(self.device.control.idle_rate, 0)
        self.address = 0
        self.host.send(token(0x69, 0, 1))
        self.host.idle(130)
        self.setup(0x80, 6, 0x0100, length=8)
        self.expect_read([bytes.fromhex("12 01 00 02 00 00 00 08")])
