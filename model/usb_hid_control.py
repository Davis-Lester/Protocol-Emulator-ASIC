"""Low-speed USB control policy for one vendor-defined HID input report."""

from collections import deque
from enum import Enum, auto
from functools import partial
from struct import pack, unpack
from typing import Protocol

from .usb_low_speed import MAX_PAYLOAD


REPORT_DESCRIPTOR = bytes.fromhex(
    "06 00 ff"  # Vendor-defined usage page
    " 09 01 a1 01"  # Application collection
    " 09 02 15 00 26 ff 00"  # Input usage, unsigned 0 through 255
    " 75 08 95 08 81 02 c0"  # Eight bytes of input data
)
HID_DESCRIPTOR = pack("<BBHBBBH", 9, 0x21, 0x0111, 0, 1, 0x22,
                      len(REPORT_DESCRIPTOR))
INTERFACE_DESCRIPTOR = bytes((9, 4, 0, 0, 1, 3, 0, 0, 0))
ENDPOINT_DESCRIPTOR = pack("<BBBBHB", 7, 5, 0x81, 3, MAX_PAYLOAD, 10)
CONFIGURATION_DESCRIPTOR = (
    pack("<BBHBBBBB", 9, 2, 9 + len(INTERFACE_DESCRIPTOR) + len(HID_DESCRIPTOR)
         + len(ENDPOINT_DESCRIPTOR), 1, 1, 0, 0x80, 50)
    + INTERFACE_DESCRIPTOR + HID_DESCRIPTOR + ENDPOINT_DESCRIPTOR
)
IDLE_UNIT_CLOCKS = 96_000  # Four milliseconds at 24 MHz


class Phase(Enum):
    IDLE = auto()
    DATA_IN = auto()
    STATUS_OUT = auto()
    STATUS_IN = auto()


class HidPacketPort(Protocol):
    address: int

    def take_setup(self) -> bytes | None: ...
    def take_out(self) -> bytes | None: ...
    def in_acknowledged(self, endpoint: int) -> bool: ...
    def queue_in(self, endpoint: int, payload: bytes) -> bool: ...
    def stall_control(self) -> None: ...
    def set_control_status_ready(self, ready: bool) -> None: ...
    def complete_control_read(self) -> None: ...
    def configure_interrupt_in(self, enabled: bool) -> None: ...
    def halt_interrupt_in(self, halted: bool) -> None: ...


class HidControl:
    """Service EP0 and publish EP1 reports through the low-speed packet engine."""

    def __init__(self, device: HidPacketPort, *, vendor_id: int, product_id: int):
        self.device = device
        self.device_descriptor = pack(
            "<BBHBBBBHHHBBBB", 18, 1, 0x0200, 0, 0, 0, MAX_PAYLOAD,
            vendor_id, product_id, 0x0100, 0, 0, 0, 1,
        )
        self.cycle = 0
        self.report = bytes(MAX_PAYLOAD)
        self.bus_reset()

    def bus_reset(self) -> None:
        self.device.address = 0
        self.idle_rate = 0
        self._reset_control()
        self._configure(0)

    def set_report(self, report: bytes) -> None:
        if len(report) != MAX_PAYLOAD:
            raise ValueError("HID input report must contain eight bytes")
        self.report = bytes(report)

    def service(self) -> None:
        """Run after each packet-engine clock. Signal bus_reset before service."""
        self.cycle += 1
        setup = self.device.take_setup()
        if setup is not None:
            # SETUP can free an old IN slot without acknowledging its packet.
            self._reset_control()
            self._setup(*unpack("<BBHHH", setup))

        outcome = self.device.take_out()
        if outcome is not None:
            final_in_queued = (self.phase == Phase.DATA_IN
                               and self._control_in_flight and not self._packets)
            if outcome == b"" and (self.phase == Phase.STATUS_OUT or final_in_queued):
                self.device.complete_control_read()
                self._reset_control()
            else:
                self.device.stall_control()
                self._reset_control()

        if self.phase in (Phase.DATA_IN, Phase.STATUS_IN):
            self._service_control_in()

        if self.configuration and not self.endpoint_halted:
            self._service_report()

    def _reset_control(self) -> None:
        self.device.set_control_status_ready(False)
        self.phase = Phase.IDLE
        self._packets = deque()
        self._control_in_flight = False
        self._after_status = None

    def _configure(self, configuration: int) -> None:
        self.configuration = configuration
        self.endpoint_halted = False
        self.device.configure_interrupt_in(bool(configuration))
        self._queued_report = self._last_report = None
        self._last_report_cycle = self.cycle

    def _halt_endpoint(self, halted: bool) -> None:
        self.endpoint_halted = halted
        self.device.halt_interrupt_in(halted)
        self._queued_report = self._last_report = None

    def _set_idle(self, rate: int) -> None:
        self.idle_rate = rate
        self._last_report_cycle = self.cycle

    def _read(self, data: bytes, length: int) -> None:
        payload = data[:length]
        self.phase = Phase.DATA_IN
        self._packets.extend(payload[i:i + MAX_PAYLOAD]
                             for i in range(0, len(payload), MAX_PAYLOAD))
        if len(payload) < length and len(payload) % MAX_PAYLOAD == 0:
            self._packets.append(b"")

    def _status(self, after_status=None) -> None:
        self.phase = Phase.STATUS_IN
        self._packets.append(b"")
        self._after_status = after_status

    def _service_control_in(self) -> None:
        if self._control_in_flight:
            if not self.device.in_acknowledged(0):
                return
            self._control_in_flight = False
            if not self._packets:
                if self.phase == Phase.DATA_IN:
                    self.phase = Phase.STATUS_OUT
                else:
                    action = self._after_status
                    self._reset_control()
                    if action is not None:
                        action()
                return

        if self._packets and self.device.queue_in(0, self._packets[0]):
            self._packets.popleft()
            self._control_in_flight = True
            if self.phase == Phase.DATA_IN and not self._packets:
                self.device.set_control_status_ready(True)

    def _service_report(self) -> None:
        if self._queued_report is not None:
            if not self.device.in_acknowledged(1):
                return
            self._last_report = self._queued_report
            self._queued_report = None
            self._last_report_cycle = self.cycle
        idle_due = self.idle_rate and (
            self.cycle - self._last_report_cycle >= self.idle_rate * IDLE_UNIT_CLOCKS
        )
        if (self.report != self._last_report or idle_due) and self.device.queue_in(1, self.report):
            self._queued_report = self.report

    def _descriptor(self, kind: int, value: int, index: int) -> bytes | None:
        if index != 0:
            return None
        if kind == 0x80:
            return {0x0100: self.device_descriptor,
                    0x0200: CONFIGURATION_DESCRIPTOR}.get(value)
        if kind == 0x81:
            return {0x2100: HID_DESCRIPTOR, 0x2200: REPORT_DESCRIPTOR}.get(value)
        return None

    def _setup(self, kind: int, request: int, value: int, index: int, length: int) -> None:
        # USB 2.0 Chapter 9 and HID 1.11 sections 7.1 and 7.2.
        if request == 6 and kind in (0x80, 0x81):
            descriptor = self._descriptor(kind, value, index)
            if descriptor is not None:
                if length:
                    self._read(descriptor, length)
                else:
                    self._status()
                return
        elif (kind, request, index, length) == (0, 5, 0, 0):
            if value <= 127 and not self.configuration:
                self._status(partial(setattr, self.device, "address", value))
                return
        elif self.device.address and self._addressed_request(kind, request, value, index, length):
            return
        self.device.stall_control()

    def _addressed_request(self, kind: int, request: int, value: int,
                           index: int, length: int) -> bool:
        if (kind, request, index, length) == (0, 9, 0, 0) and value in (0, 1):
            self._configure(value)
            self._status()
        elif (kind, request, value, index, length) == (0x80, 8, 0, 0, 1):
            self._read(bytes((self.configuration,)), length)
        elif (kind, request, value, index, length) in (
            (0x80, 0, 0, 0, 2), (0x82, 0, 0, 0, 2), (0x82, 0, 0, 0x80, 2),
        ):
            self._read(b"\0\0", length)
        elif self.configuration:
            return self._interface_request(kind, request, value, index, length)
        else:
            return False
        return True

    def _interface_request(self, kind: int, request: int, value: int,
                           index: int, length: int) -> bool:
        fields = kind, request, value, index, length
        if fields == (0x81, 0, 0, 0, 2):
            self._read(b"\0\0", length)
        elif fields == (0x82, 0, 0, 0x81, 2):
            self._read(bytes((self.endpoint_halted, 0)), length)
        elif kind == 2 and request in (1, 3) and (value, index, length) == (0, 0x81, 0):
            self._halt_endpoint(request == 3)
            self._status()
        elif fields == (0x81, 10, 0, 0, 1):
            self._read(b"\0", length)
        elif fields == (1, 11, 0, 0, 0):
            self._configure(self.configuration)
            self._status()
        elif (kind, request, value, index) == (0xA1, 1, 0x0100, 0) and length:
            self._read(self.report, length)
        elif fields == (0xA1, 2, 0, 0, 1):
            self._read(bytes((self.idle_rate,)), length)
        elif (kind, request, index, length) == (0x21, 10, 0, 0) and value & 0xFF == 0:
            self._set_idle(value >> 8)
            self._status()
        else:
            return False
        return True
