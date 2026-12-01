"""Publish an eight-byte USB HID input report through host SPI."""

from tools.spi_host import command


def write_report(exchange, report):
    """Use an exclusively owned SPI link with USB mode already selected.

    The exchange callback clocks one complete mode-0 frame per call.
    If transfer fails, repeat the whole pair to stage fresh bytes.
    """
    if not isinstance(report, (bytes, bytearray, memoryview)):
        raise TypeError("HID report must be bytes-like")
    report = bytes(report)
    if len(report) != 8:
        raise ValueError("HID report must contain exactly eight bytes")
    command(exchange, 0x40, report[:4])
    command(exchange, 0x41, report[4:])
