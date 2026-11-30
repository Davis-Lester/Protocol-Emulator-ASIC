"""Compile the five existing USB host tests into a timed, checked FPGA peer ROM."""

import argparse
from itertools import groupby
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from verification import test_usb_hid_control as fixture
from model.usb_hid_control import CONFIGURATION_DESCRIPTOR, HID_DESCRIPTOR, REPORT_DESCRIPTOR


def generate(out):
    words = []
    reports = [bytes(8)]
    cases = []

    class Recorder(fixture.SimulatedHid):
        def tick(self, line):
            report = self.control.report
            if report not in reports:
                reports.append(report)
            reply = super().tick(line)
            symbols.append((int(line), 4 if reply is None else int(reply), reports.index(report)))
            return reply

    for case in unittest.defaultTestLoader.loadTestsFromTestCase(fixture.HidControlTests):
        symbols = []
        with patch.object(fixture, "SimulatedHid", Recorder):
            result = unittest.TestResult()
            case.run(result)
        if not result.wasSuccessful():
            raise RuntimeError(str(result.errors + result.failures))
        first = len(words)
        streams = [(0, 4, 0, 1, 8)]
        for (line, expected, report), group in groupby(symbols):
            ticks = sum(1 for _ in group)
            streams.append((line, expected, report, 0, ticks))
        for line, expected, report, reset, ticks in streams:
            while ticks:
                count = min(ticks, 65536)
                words.append((reset << 24) | (report << 21) | (expected << 18)
                             | (line << 16) | (count - 1))
                ticks -= count
        cases.append(f"ROM words {first}-{len(words)-1}: {case.id()}")
    assert len(reports) <= 8 and len(words) < 65536
    # Synchronous constant ROM. The address stays on the next word until needed.
    with (out / "usb_peer_rom.v").open("w") as f:
        print("module usb_peer_rom(input wire clk, input wire [15:0] addr,"
              " output reg [24:0] word, output wire [15:0] last,"
              " input wire [2:0] report_id, output reg [63:0] report);", file=f)
        print(f"assign last = 16'd{len(words)-1};", file=f)
        print(f'(* rom_style = "block" *) reg [24:0] rom [0:{len(words)-1}];', file=f)
        print("initial begin", file=f)
        for i, word in enumerate(words):
            print(f"rom[{i}] = 25'h{word:07x};", file=f)
        print(f"end\nalways @(posedge clk) word <= rom[addr[{(len(words)-1).bit_length()-1}:0]];",
              file=f)
        print("always @* case (report_id)", file=f)
        for i, report in enumerate(reports):
            print(f"3'd{i}: report = 64'h{int.from_bytes(report,'little'):016x};", file=f)
        print("default: report = 0; endcase\nendmodule", file=f)

    with (out / "usb_descriptors.vh").open("w") as f:
        device = fixture.SimulatedHid().control.device_descriptor
        for name, data in (("DEVICE", device), ("CONFIG", CONFIGURATION_DESCRIPTOR),
                           ("HID", HID_DESCRIPTOR), ("REPORT", REPORT_DESCRIPTOR)):
            print(f"localparam [271:0] {name}_BYTES = 272'h{int.from_bytes(data,'little'):x};", file=f)
            print(f"localparam [5:0] {name}_LEN = 6'd{len(data)};", file=f)
    print(f"Generated {len(words)} peer words for {len(cases)} HID cases")
    print("\n".join(cases))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    generate(parser.parse_args().out)
