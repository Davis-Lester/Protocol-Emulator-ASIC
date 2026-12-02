"""Exercise the RMII helper at the SPI exchange boundary."""

import unittest
from unittest.mock import Mock

from tools import rmii_host


def reply(frame, payload=b"", status=0):
    start = 2 + frame[1]
    return bytes(start) + bytes((status, len(payload))) + payload


class RmiiHostTest(unittest.TestCase):
    def test_stage_in_bursts_then_commit_separately(self):
        exchange = Mock(side_effect=reply)
        rmii_host.stage_frame(exchange, bytes(range(15)))
        self.assertEqual(
            [call.args[0] for call in exchange.call_args_list],
            [b"\x63\x00\x00\x00",
             b"\x61\x04\x00\x01\x02\x03\x00\x00",
             b"\x61\x04\x04\x05\x06\x07\x00\x00",
             b"\x61\x04\x08\x09\x0a\x0b\x00\x00",
             b"\x61\x03\x0c\x0d\x0e\x00\x00"],
        )
        rmii_host.commit_tx(exchange)
        exchange.assert_called_with(b"\x62\x00\x00\x00")

    def test_invalid_frame_does_not_touch_slot(self):
        exchange = Mock()
        for size in (13, 125):
            with self.assertRaises(ValueError):
                rmii_host.stage_frame(exchange, bytes(size))
        exchange.assert_not_called()

    def test_read_can_retry_after_losing_reply(self):
        frame = bytes(range(60))
        index = 31
        drop_reply = True

        def exchange(request):
            nonlocal index, drop_reply
            if request[0] == 0x60:
                return reply(request, bytes((9, 0, 0, len(frame), index)))
            if request[0] == 0x65:
                index = request[2]
                return reply(request)
            self.assertEqual(request[0], 0x64)
            data = frame[index:index + 1]
            index += 1
            if index == 4 and drop_reply:
                drop_reply = False
                return b""
            return reply(request, data)

        with self.assertRaises(OSError):
            rmii_host.read_frame(exchange)
        self.assertEqual(rmii_host.read_frame(exchange), frame)

    def test_empty_slot_and_explicit_release(self):
        exchange = Mock(side_effect=[b"\x00\x00\x00\x05\x01\x07\x00\x00\x00", bytes(4)])
        self.assertIsNone(rmii_host.read_frame(exchange))
        rmii_host.release_rx(exchange)
        exchange.assert_called_with(b"\x66\x00\x00\x00")

    def test_commit_propagates_spi_error_without_retry(self):
        exchange = Mock(side_effect=lambda frame: reply(frame, status=3))
        with self.assertRaisesRegex(OSError, "status 3"):
            rmii_host.commit_tx(exchange)
        exchange.assert_called_once()
