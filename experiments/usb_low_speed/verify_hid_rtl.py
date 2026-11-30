"""Run the independent HID wire tests with the software policy driving RTL."""

import argparse
import ctypes as ct
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from model.usb_hid_control import HidControl
from model.usb_low_speed import Line, MAX_PAYLOAD
from verification import test_usb_hid_control as fixture


class Inputs(ct.Structure):
    _fields_ = [("in_payload", ct.c_uint64)] + [
        (name, ct.c_uint8) for name in (
            "line", "address", "in_endpoint", "in_length", "in_commit",
            "setup_take", "out_take", "control_stall", "control_status_ready",
            "ep1_configure", "ep1_enable", "ep1_halt_update", "ep1_halt",
        )
    ]


class Outputs(ct.Structure):
    _fields_ = [("setup_payload", ct.c_uint64), ("out_payload", ct.c_uint64)] + [
        (name, ct.c_uint8) for name in (
            "drive", "line", "bus_reset", "setup_valid", "out_valid", "out_length",
            "in_available", "in_acked", "in_accepted",
        )
    ]


class RtlPacketPort:
    """Stage commands and sample the RTL slots and ACK pulses every clock."""

    def __init__(self, library):
        self.library = library
        self.handle = library.hid_create()
        self.address = 0
        self.input = Inputs()
        self.output = Outputs(in_available=3)
        self.pending = [None, None]

    def close(self):
        self.library.hid_destroy(self.handle)

    def tick(self, line):
        inputs, outputs = self.input, self.output
        inputs.line = line
        inputs.address = self.address
        inputs.in_commit = 0
        for endpoint, payload in enumerate(self.pending):
            if payload is not None:
                inputs.in_endpoint = endpoint
                inputs.in_length = len(payload)
                inputs.in_payload = int.from_bytes(payload, "little")
                inputs.in_commit = 1
                break
        self.library.hid_step(self.handle, ct.byref(inputs), ct.byref(outputs))
        if outputs.in_accepted:
            self.pending[inputs.in_endpoint] = None
        inputs.setup_take = inputs.out_take = inputs.control_stall = 0
        inputs.ep1_configure = inputs.ep1_halt_update = 0
        if outputs.bus_reset:
            self.pending[:] = [None, None]
            outputs.setup_valid = outputs.out_valid = outputs.in_acked = 0
        return Line(outputs.line) if outputs.drive else None

    def take_setup(self):
        if self.output.setup_valid:
            self.input.setup_take = 1
            self.pending[0] = None
            return self.output.setup_payload.to_bytes(MAX_PAYLOAD, "little")
        return None

    def take_out(self):
        if self.output.out_valid:
            self.input.out_take = 1
            return self.output.out_payload.to_bytes(MAX_PAYLOAD, "little")[:self.output.out_length]
        return None

    def queue_in(self, endpoint, payload):
        if self.pending[endpoint] is not None or not self.output.in_available & (1 << endpoint):
            return False
        self.pending[endpoint] = bytes(payload)
        return True

    def in_acknowledged(self, endpoint):
        return bool(self.output.in_acked & (1 << endpoint))

    def stall_control(self):
        self.input.control_stall = 1
        self.pending[0] = None

    def set_control_status_ready(self, ready):
        self.input.control_status_ready = ready

    def complete_control_read(self):
        # The RTL retires the last IN slot on a valid status OUT.
        self.pending[0] = None

    def configure_interrupt_in(self, enabled):
        self.input.ep1_configure = 1
        self.input.ep1_enable = enabled
        self.pending[1] = None

    def halt_interrupt_in(self, halted):
        self.input.ep1_halt_update = 1
        self.input.ep1_halt = halted
        self.pending[1] = None


class RtlHid:
    def __init__(self, library):
        self.link = RtlPacketPort(library)
        self.control = HidControl(self.link, vendor_id=0x1234, product_id=0x5678)

    def tick(self, line):
        driven = self.link.tick(line)
        if self.link.output.bus_reset:
            self.control.bus_reset()
        self.control.service()
        return driven


def run(library_path):
    library = ct.CDLL(str(library_path.resolve()))
    library.hid_create.argtypes = []
    library.hid_create.restype = ct.c_void_p
    library.hid_step.argtypes = [ct.c_void_p, ct.POINTER(Inputs), ct.POINTER(Outputs)]
    library.hid_step.restype = None
    library.hid_destroy.argtypes = [ct.c_void_p]
    library.hid_destroy.restype = None

    def attach(case):
        device = RtlHid(library)
        case.addCleanup(device.link.close)
        return device

    # Use the same host driver and independent expected wire packets as the model test.
    with patch.object(fixture.HidControlTests, "make_device", attach):
        suite = unittest.defaultTestLoader.loadTestsFromModule(fixture)
        return unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    sys.exit(not run(parser.parse_args().library))
