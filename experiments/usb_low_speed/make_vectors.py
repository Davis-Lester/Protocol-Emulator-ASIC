"""Replay independent USB fixture tests against cycle-level RTL outputs."""

import argparse
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from model.usb_low_speed import Device, Line
from verification import test_usb_low_speed as fixture


def generate(out):
    class RecordingDevice(Device):
        def __init__(self, address=0):
            super().__init__(address)
            self.record(0, 0)

        def record(self, operation, expected, line=Line.J, endpoint=0, payload=b""):
            data = int.from_bytes(payload, "little")
            out.write(f"{operation} {int(line)} {int(expected)} {endpoint} "
                      f"{len(payload)} {self.address} {data}\n")

        def tick(self, line):
            address = self.address
            state = super().tick(line)
            # The address is driven by the controller. Apply the reset-address
            # update on the next vector after the cycle that detects reset.
            out.write(f"1 {int(line)} {4 if state is None else int(state)} "
                      f"0 0 {address} 0\n")
            return state

        def queue_in(self, endpoint, payload):
            ready = super().queue_in(endpoint, payload)
            self.record(2, ready, endpoint=endpoint, payload=payload)
            assert super().tick(Line.J) is None
            return ready

        def take_setup(self):
            payload = super().take_setup()
            self.record(3, payload is not None, payload=payload or b"")
            assert super().tick(Line.J) is None
            return payload

        def take_out(self):
            payload = super().take_out()
            self.record(4, payload is not None, payload=payload or b"")
            assert super().tick(Line.J) is None
            return payload

    with patch.object(fixture, "Device", RecordingDevice):
        suite = unittest.defaultTestLoader.loadTestsFromModule(fixture)
        if not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful():
            raise SystemExit(1)

    # Exercise the physical receiver through a keep-alive and verify it has
    # retained its address and queued response.
    device = RecordingDevice(37)
    case = unittest.TestCase()
    case.assertTrue(device.queue_in(1, b"\xff\xff\xff\xff\xff\xff\xff\xff"))
    host = fixture.Host(device)
    host.idle(16)
    for _ in range(32):
        case.assertIsNone(host.tick(Line.SE0))
    host.idle(48)
    reply = fixture.data_packet(0xc3, b"\xff" * 8)
    host.receive(case, reply, host.send(fixture.token(0x69, 37, 1)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vectors", type=Path)
    args = parser.parse_args()
    with args.vectors.open("w", encoding="ascii", newline="\n") as dest:
        generate(dest)
