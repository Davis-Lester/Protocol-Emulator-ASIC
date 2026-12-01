import unittest
from unittest.mock import Mock, call

from tools.usb_hid_host import write_report


class UsbHidHostTests(unittest.TestCase):
    def test_stage_then_commit_in_separate_frames(self):
        exchange = Mock(return_value=bytes(8))
        write_report(exchange, b"ABCDEFGH")
        self.assertEqual(exchange.call_args_list, [
            call(b"\x40\x04ABCD\0\0"),
            call(b"\x41\x04EFGH\0\0"),
        ])

    def test_bad_report_never_touches_the_bus(self):
        exchange = Mock()
        for report in (b"", b"123456789"):
            with self.assertRaises(ValueError):
                write_report(exchange, report)
        with self.assertRaises(TypeError):
            write_report(exchange, 8)
        exchange.assert_not_called()

    def test_bad_stage_response_prevents_commit(self):
        for reply in (bytes(7), bytes(6) + b"\x02\x00", bytes(7) + b"\x01"):
            with self.subTest(reply=reply):
                exchange = Mock(return_value=reply)
                with self.assertRaises(OSError):
                    write_report(exchange, b"ABCDEFGH")
                exchange.assert_called_once()

    def test_failed_commit_is_reported_and_retry_restages(self):
        exchange = Mock(side_effect=[bytes(8), bytes(6) + b"\x03\x00", bytes(8), bytes(8)])
        with self.assertRaisesRegex(OSError, r"0x41.*status 3"):
            write_report(exchange, b"ABCDEFGH")
        write_report(exchange, b"12345678")
        self.assertEqual(exchange.call_args_list[2:], [
            call(b"\x40\x041234\0\0"),
            call(b"\x41\x045678\0\0"),
        ])
