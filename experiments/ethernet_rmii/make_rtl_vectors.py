"""Generate clock-by-clock checks for the standalone RMII MAC."""

import argparse
from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from model.ethernet_rmii import RmiiMac
from verification.test_ethernet_rmii import HEADER, PREAMBLE, peer_frame, phy_trace


DROP_CODES = ("no_buffer", "phy_error", "preamble", "alignment", "runt", "oversize", "fcs")


class Scoreboard:
    def __init__(self, stream):
        self.stream = stream
        self.mac = RmiiMac()
        self.staged = bytearray()
        self.cycles = 0

    def tick(self, *, rst_n=True, dv=False, dibit=0, er=False, write=None,
             commit=False, abort=False, release=False, index=0):
        # Peek at the reference slot without consuming it. The RTL read
        # port returns the byte owned before this edge.
        old_frame = self.mac._rx_frame if rst_n else None
        rx_byte = old_frame[index] if old_frame is not None and index < len(old_frame) else 0
        was_busy = self.mac.tx_busy
        old_drops = self.mac.rx_drops.copy()
        if not rst_n:
            self.mac.reset()
            self.staged.clear()
            old_drops.clear()
        elif release:
            self.mac.take_rx()
        tx = self.mac.tick(rx_dv=dv, rxd=dibit, rx_er=er) if rst_n else self.mac.tick()
        tx_done = rst_n and was_busy and not self.mac.tx_busy
        error = False
        if rst_n:
            if abort:
                if not was_busy:
                    self.staged.clear()
            elif commit:
                error = was_busy or len(self.staged) < 14
                if not error:
                    self.mac.queue_tx(self.staged)
            elif write is not None and not was_busy and len(self.staged) < 124:
                self.staged.append(write)
            if tx_done:
                self.staged.clear()

        drop = next((n for n, key in enumerate(DROP_CODES, 1)
                     if self.mac.rx_drops[key] > old_drops[key]), 0)
        ready = not self.mac.tx_busy and len(self.staged) < 124
        rx_length = len(self.mac._rx_frame or b"")
        inputs = (rst_n | dv << 1 | dibit << 2 | er << 4 | (write is not None) << 5
                  | (write or 0) << 6 | commit << 14 | abort << 15 | release << 16 | index << 17)
        expected = (tx.en | tx.data << 1 | ready << 3 | self.mac.tx_busy << 4 | tx_done << 5
                    | error << 6 | self.mac.rx_pending << 7 | rx_length << 8
                    | rx_byte << 15 | drop << 23)
        print(f"{inputs:06x} {expected:07x}", file=self.stream)
        self.cycles += 1

    def idle(self, clocks):
        for _ in range(clocks):
            self.tick()

    def load(self, frame):
        for byte in frame:
            self.tick(write=byte)

    def receive(self, trace, *, error_tick=None, release_tick=None):
        for i, dibit in enumerate(trace):
            self.tick(dv=True, dibit=dibit, er=i == error_tick, release=i == release_tick)
        self.tick()

    def read_and_release(self):
        for index in range(128):
            self.tick(index=index)
        self.tick(index=7, release=True)
        self.tick(index=7)


def generate(path):
    random_bytes = random.Random(10).randbytes
    minimum = HEADER + random_bytes(46)
    maximum = HEADER + random_bytes(110)
    trace = phy_trace(PREAMBLE + peer_frame(minimum))
    with path.open("w", encoding="ascii") as stream:
        check = Scoreboard(stream)
        check.tick(rst_n=False, write=0xff, commit=True, dv=True)
        check.tick(commit=True)
        check.load(minimum[:13])
        check.tick(commit=True, write=0xff)
        check.tick(abort=True, commit=True)
        check.load(HEADER)
        check.tick(commit=True)
        check.tick(commit=True, write=0xff)
        check.tick(abort=True)
        check.receive(trace)  # Overlap minimum-length TX and RX.
        check.read_and_release()
        check.load(maximum)  # Queued while the first frame's gap is running.
        check.tick(write=0xff)
        check.tick(commit=True)
        check.idle(6000)
        for offset in range(10):
            check.tick(rst_n=False)
            check.idle(offset)
            for prefix, body in ((PREAMBLE, minimum), (PREAMBLE[5:], maximum)):
                check.receive(phy_trace(prefix + peer_frame(body)))
                check.read_and_release()

        wire = PREAMBLE + peer_frame(minimum)
        invalid = (
            (phy_trace(wire[:-1] + bytes((wire[-1] ^ 1,))), None),
            (phy_trace(b"\x00" + wire[1:]), None),
            (phy_trace(PREAMBLE + peer_frame(minimum[:-1])), None),
            (phy_trace(PREAMBLE + peer_frame(maximum + b"x")), None),
            (trace[:-1], None),
            (trace[:-10], None),
            (trace, 0),
            (trace, 111),
        )
        for bad_trace, error_tick in invalid:
            check.receive(bad_trace, error_tick=error_tick)
            check.receive(trace)
            check.read_and_release()

        check.receive(trace)
        check.receive(trace, release_tick=31)
        check.receive(trace)
        check.read_and_release()
        check.receive(trace)
        for i, dibit in enumerate(trace):
            check.tick(dv=True, dibit=dibit, release=i == 0)
        check.tick()
        check.read_and_release()

        for size in (15, 31, 59, 60, 61, 97, 123):
            check.load(HEADER + random_bytes(size - len(HEADER)))
            check.tick(commit=True)
            check.idle(6000)

        check.load(minimum)
        check.tick(commit=True)
        for dibit in trace[:500]:
            check.tick(dv=True, dibit=dibit)
        check.tick(rst_n=False)
        check.idle(500)
        check.receive(trace)
        check.tick(rst_n=False)
        check.read_and_release()
    print(f"Generated {check.cycles:,} RMII reference clocks")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    generate(parser.parse_args().output)
