"""Compare the v1 and experimental decoders against pin-level peer checks."""

import argparse
import hashlib
import json
import platform
import subprocess
from pathlib import Path

from model.engine import Engine, Fault
from tools import jtag, swd
from tools.assembler import assemble

from .engine import SerialEngine
from .images import SWD_BAD_PARITY, SWD_FAULT, SWD_INVALID_ACK, SWD_WAIT, jtag_image, spi_image, swd_image

ROOT = Path(__file__).resolve().parents[2]
CLOCK = 8
TX, DPIDR = 0x96, 0x2BA01477
ENGINE_HZ, HOST_HZ = 20_000_000, 1_000_000


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def source_image(name):
    return assemble((ROOT / "programs" / f"{name}.asm").read_text(encoding="utf-8"))


def load(words, packed, engine=None):
    if engine is None:
        engine = SerialEngine() if packed else Engine()
    engine.load_program(words)
    engine.start()
    return engine


def budget(tx_count, rx_count):
    def frames(count, overhead):
        return sum(n + overhead if n > 1 else 5
                   for n in (min(4, count - i) for i in range(0, count, 4)))

    return {
        "tx_bytes": tx_count,
        "rx_bytes": rx_count,
        "single_wire_bytes": 5 * (tx_count + rx_count),
        "burst_wire_bytes": frames(tx_count, 4) + frames(rx_count, 5),
    }


def run_spi(mode, packed, engine=None):
    words = spi_image(mode) if packed else source_image(f"spi_mode{mode}")
    engine = load(words, packed, engine)
    expected = 0x69
    phase = mode & 1
    idle = bool(mode & 2)
    edges, sampled = [], []
    frame_start = None
    selected = False
    old_clock = idle
    for step in range(300):
        index = min(len(sampled), 7)
        row = engine.tick(((expected >> (7 - index)) & 1) << 2, tx_write=TX if step == 0 else None)
        require(not row.fault, f"SPI {mode} unexpectedly faulted")
        if row.uio_oe & 1:
            cs = not bool(row.uio_out & 1)
            if cs and not selected:
                frame_start = row.cycle
            level = bool(row.uio_out & CLOCK)
            if level != old_clock:
                require(cs and row.uio_oe & 0x0A == 0x0A, "SPI edge outside enabled frame")
                edges.append(row.cycle)
                if (level != idle) != phase:
                    sampled.append((row.uio_out >> 1) & 1)
            old_clock = level
            selected = cs
        if frame_start and not selected and engine.rx_fifo:
            break
    require(len(edges) == 16 and not selected and old_clock == idle, "SPI frame length or idle state")
    require(all(b - a == 10 for a, b in zip(edges, edges[1:])), "SPI half-period")
    require(sampled == [(TX >> bit) & 1 for bit in range(7, -1, -1)], "SPI peer MOSI")
    require(engine.read_rx() == expected, "SPI MISO")
    return {
        "words": len(words), "cycles_to_frame_and_rx_complete": engine.cycle,
        "cs_setup_cycles": edges[0] - frame_start, "first_to_last_edge_cycles": edges[-1] - edges[0],
        **budget(1, 1),
    }


def run_jtag(packed, engine=None):
    width, outgoing, incoming = 32, 0x6D29A178, 0xBA1790EC
    words = jtag_image(width) if packed else source_image("jtag")
    engine = load(words, packed, engine)
    # Independent, explicit TAP state and expected TMS at each navigation step.
    script = [1, 0, 0] + [0] * 31 + [1, 1, 0]
    state = "idle"
    tap = {
        "idle": {1: "select"}, "select": {0: "capture"}, "capture": {0: "shift"},
        "shift": {0: "shift", 1: "exit"}, "exit": {1: "update"}, "update": {0: "idle"},
    }
    chunks = (8, 8, 8, 7, 1)
    tokens = [(outgoing >> offset) & ((1 << bits) - 1)
              for offset, bits in zip((0, 8, 16, 24, 31), chunks)] if packed else jtag.scan("dr", width, outgoing)
    tx_issued, shift_bit, clock_was_high = 0, 0, False
    responses, rising = [], []
    for _ in range(1500):
        in_bit = (incoming >> shift_bit) & 1 if state == "shift" else 0
        pop = bool(engine.rx_fifo)
        push = None
        if not pop and tx_issued < len(tokens) and len(engine.tx_fifo) < 4:
            push = tokens[tx_issued]
            tx_issued += 1
        row = engine.tick(in_bit << 2, tx_write=push, rx_read=pop)
        require(not row.fault and not row.host_error, "JTAG FIFO or execution failure")
        if row.host_rx is not None:
            responses.append(row.host_rx)
        clock_high = bool(row.uio_out & row.uio_oe & CLOCK)
        if clock_high and not clock_was_high:
            require(len(rising) < len(script), "unexpected JTAG clock")
            tms, tdi = row.uio_out & 1, (row.uio_out >> 1) & 1
            require(tms == script[len(rising)] and row.uio_oe & 0x0B == 0x0B, "JTAG TMS/OE")
            if state == "shift":
                require(tdi == (outgoing >> shift_bit) & 1, f"JTAG TDI bit {shift_bit}")
                shift_bit += 1
            state = tap[state][tms]
            rising.append(row.cycle)
        clock_was_high = clock_high
        if len(rising) == len(script) and len(responses) == len(tokens) and not clock_high:
            break
    require(state == "idle" and shift_bit == width, "JTAG scan or TAP completion")
    if packed:
        received = sum(value << offset for offset, value in zip((0, 8, 16, 24, 31), responses))
        require(all(value < 1 << bits for value, bits in zip(responses, chunks)), "JTAG RX padding")
    else:
        received = jtag.decode_scan("dr", width, bytes(responses))
    require(received == incoming, "JTAG peer TDO")
    return {
        "words": len(words), "target_clocks": len(rising), "cycles_to_scan_and_rx_complete": engine.cycle,
        "first_to_last_rise_cycles": rising[-1] - rising[0], **budget(tx_issued, len(responses)),
    }


class SWDPeer:
    """Single-drop DPIDR peer with externally supplied ACK and parity."""

    def __init__(self, engine, ack, bad_parity):
        self.engine = engine
        self.request = [1] * 56 + [0, 0] + [(0xA5 >> bit) & 1 for bit in range(8)]
        self.response = [(ack >> bit) & 1 for bit in range(3)]
        if ack not in (2, 4):
            self.response += [(DPIDR >> bit) & 1 for bit in range(32)]
            self.response.append((DPIDR.bit_count() & 1) ^ bad_parity)
        self.turn_back = len(self.request) + 1 + len(self.response)
        self.rising = []
        self.clock_high = False
        self.branches = []

    def tick(self, **kwargs):
        bit = len(self.rising)
        response_index = bit - len(self.request) - 1
        data = self.response[response_index] if 0 <= response_index < len(self.response) else 0
        row = self.engine.tick((int(self.clock_high) << 3) | (data << 2), **kwargs)
        require(not row.host_error, f"SWD host error: {row.host_error}")
        clock = bool(row.uio_out & row.uio_oe & CLOCK)
        if clock and not self.clock_high:
            if bit < len(self.request):
                require(row.uio_oe & 4 and (row.uio_out >> 2) & 1 == self.request[bit],
                        f"SWD request at clock {bit + 1}")
            elif bit <= self.turn_back:
                require(not row.uio_oe & 4, f"SWDIO contention at clock {bit + 1}")
            else:
                require(row.uio_oe & 4 and not row.uio_out & 4, "SWD idle and ownership")
            self.rising.append(row.cycle)
        self.clock_high = clock
        if row.retired and row.word >> 20 == 0xE and row.word & 7 == 4:
            self.branches.append(row)
        return row

    def idle(self, cycles):
        for _ in range(cycles):
            self.tick()


def run_swd(ack, bad_parity, packed, paced=False, engine=None, *, words=None):
    if words is None:
        words = swd_image() if packed else swd.dpidr_program()
    engine = load(words, packed, engine)
    peer = SWDPeer(engine, ack, bad_parity)
    tx_count = rx_count = 0
    byte_ticks = ENGINE_HZ * 8 // HOST_HZ if paced else 0

    def write(value):
        nonlocal tx_count
        tx_count += 1
        peer.idle(max(0, 3 * byte_ticks - 1))
        peer.tick(tx_write=value)
        peer.idle(2 * byte_ticks)

    def read():
        nonlocal rx_count
        for _ in range(2000):
            if engine.rx_fifo:
                break
            peer.tick()
        require(engine.rx_fifo, "v1 SWD did not return an RX bit")
        rx_count += 1
        peer.idle(max(0, 2 * byte_ticks - 1))
        reply = peer.tick(rx_read=True).host_rx
        peer.idle(3 * byte_ticks)
        return reply

    status = "ok"
    if packed:
        for _ in range(4000):
            if not engine.running:
                break
            peer.tick()
        require(engine.fault in (Fault.NONE, Fault.PROGRAM_TRAP), "packed SWD engine fault")
        status = {0: "ok", SWD_WAIT: "wait", SWD_INVALID_ACK: "invalid_ack",
                  SWD_FAULT: "fault", SWD_BAD_PARITY: "bad_parity"}[engine.trap_code]
        rx_count = len(engine.rx_fifo)
        require(rx_count == (4 if ack == 1 else 0), "packed SWD retained byte count")
        if rx_count:
            require(int.from_bytes(engine.read_rx_burst(rx_count), "little") == DPIDR, "packed SWD DPIDR")
    else:
        try:
            require(swd.read_dpidr(write, read) == DPIDR, "v1 SWD DPIDR")
        except swd.SWDWait:
            status = "wait"
        except swd.SWDError as exc:
            if str(exc).startswith("Invalid ACK"):
                status = "invalid_ack"
            elif "parity" in str(exc):
                status = "bad_parity"
            elif str(exc) == "FAULT":
                status = "fault"
            else:
                raise
        for _ in range(4000):
            if not engine.running:
                break
            peer.tick()
        require(not engine.fault, "v1 SWD engine fault")

    require(not engine.running and engine.uio_oe == 0, "SWD did not halt and release pins")
    require(len(peer.rising) == peer.turn_back + 9, "SWD expected clock count")
    expected = {1: "bad_parity" if bad_parity else "ok", 2: "wait", 4: "fault"}.get(ack, "invalid_ack")
    require(status == expected, "incorrect SWD result")
    last_ack = peer.rising[69]
    next_clock = peer.rising[70]
    ack_checks = [row for row in peer.branches if last_ack < row.cycle < next_clock]
    if packed:
        require(len(ack_checks) == {1: 1, 2: 2}.get(ack, 3), "SWD ACK branch count")
    # v1's dependent TX token after the ACK cannot be folded into an earlier burst.
    wire_budget = budget(tx_count, rx_count)
    if not packed:
        wire_budget["burst_wire_bytes"] = wire_budget["single_wire_bytes"]
    return {
        "words": len(words), "status": status, "target_clocks": len(peer.rising),
        "last_ack_to_next_clock_cycles": next_clock - last_ack,
        "last_ack_to_local_decision_cycles": ack_checks[-1].cycle - last_ack if ack_checks else None,
        "cycles_to_halt_and_host_completion": engine.cycle, **wire_budget,
    }


def compare():
    swd_cases = [(ack, False) for ack in range(8)] + [(1, True)]
    return {
        "spi": [{"mode": mode, "v1": run_spi(mode, False), "packed": run_spi(mode, True)}
                for mode in range(4)],
        "jtag": {"v1": run_jtag(False), "packed": run_jtag(True)},
        "swd": [
            {"ack": ack, "bad_parity": bad, "v1": run_swd(ack, bad, False),
             "v1_paced": run_swd(ack, bad, False, paced=True), "packed": run_swd(ack, bad, True)}
            for ack, bad in swd_cases
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    inputs = [
        *sorted((ROOT / "experiments" / "programmable_serial").glob("*.py")),
        ROOT / "tools" / "assembler.py", ROOT / "model" / "engine.py",
        ROOT / "tools" / "jtag.py", ROOT / "tools" / "swd.py",
        *sorted((ROOT / "programs").glob("spi_mode*.asm")),
        ROOT / "programs" / "jtag.asm", ROOT / "programs" / "swd_dpidr.asm",
    ]
    result = {
        "python": platform.python_version(),
        "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "source_sha256": {str(p.relative_to(ROOT).as_posix()): hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in inputs},
        "engine_hz": ENGINE_HZ, "paced_host_sck_hz": HOST_HZ,
        "half_period_cycles": 10,
        **compare(),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: 4 SPI modes, 32-bit JTAG, and 9 SWD cases per decoder. {args.output}")


if __name__ == "__main__":
    main()
