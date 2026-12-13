"""Prototype a timed receiver alongside the existing UART transmit program."""

import argparse
from collections import deque
from fractions import Fraction
import json
from pathlib import Path

from model.engine import Engine
from tools.assembler import assemble

ROOT = Path(__file__).resolve().parents[2]
CLOCK_HZ = 20_000_000
BAUD = 115_200
BIT_TICKS = 174
RX_SYNCHRONIZER_TICKS = 2


class TimedReceiver:
    """Reference receiver. Step with the previously synchronized pin level."""

    def __init__(self, bit_ticks=BIT_TICKS, width=8, idle=1):
        if not 4 <= bit_ticks <= 65535 or not 1 <= width <= 8 or idle not in (0, 1):
            raise ValueError("Invalid timed receiver configuration")
        self.bit_ticks, self.width, self.idle = bit_ticks, width, idle
        self.reset()

    def reset(self):
        self.state = "idle"
        self.due = self.index = self.word = 0
        self.fifo = deque()
        self.framing_error = self.overrun = False

    def step(self, cycle, pin, *, pop=False, enable=True, reset=False):
        if not enable or reset:
            self.reset()
            return None
        result = self.fifo.popleft() if pop and self.fifo else None
        logical_bit = int(pin == self.idle)
        if self.state == "idle":
            if logical_bit:
                self.state = "start"
        elif self.state == "start":
            if not logical_bit:
                self.state = "qualify"
                self.due = cycle + self.bit_ticks // 2
        elif cycle == self.due:
            if self.state == "qualify":
                if logical_bit:
                    self.state = "start"
                else:
                    self.state = "data"
                    self.word = self.index = 0
            elif self.state == "data":
                self.word |= logical_bit << self.index
                self.index += 1
                if self.index == self.width:
                    self.state = "stop"
            else:
                if not logical_bit:
                    self.framing_error = True
                    self.state = "idle"
                else:
                    if len(self.fifo) == 2:
                        self.overrun = True
                    else:
                        self.fifo.append(self.word)
                    self.state = "start"
            self.due += self.bit_ticks
        return result


def transmit(incoming=()):
    """Measure original program on an actual engine trace, in engine cycles."""
    data = [0x96, 0x25]
    engine = Engine()
    engine.load_program(assemble((ROOT / "programs/uart_fifo_tx.asm").read_text()))
    engine.write_tx_burst(data)
    engine.start()
    rows = [engine.tick((incoming[cycle] if cycle < len(incoming) else 1) << 2)
            for cycle in range(4000)]
    starts = [row.cycle for row in rows if row.retired and row.pc_before == 5]
    assert len(starts) == len(data)
    for start, value in zip(starts, data):
        expected = [0, *((value >> bit) & 1 for bit in range(8)), 1]
        for bit, level in enumerate(expected):
            begin = start - 1 + bit * BIT_TICKS
            assert all((row.uio_oe & 2) and ((row.uio_out >> 1) & 1) == level
                       for row in rows[begin:begin + BIT_TICKS])
    assert not engine.rx_fifo and not engine.fault
    return starts, rows


def run_full_duplex(start):
    expected = [0x69, 0xa7]
    period = Fraction(CLOCK_HZ, BAUD)
    wire = [1] * (start - 1) + [pin for value in expected for pin in wire_frame(value, period)]
    tx_starts, rows = transmit(wire)
    receiver = TimedReceiver()
    completions = []
    for row in rows:
        previous_count = len(receiver.fifo)
        receiver.step(row.cycle, (row.sampled_pins >> 2) & 1)
        if len(receiver.fifo) > previous_count:
            completions.append(row.cycle)
    assert list(receiver.fifo) == expected and not receiver.framing_error and not receiver.overrun
    return {
        "tx_start_cycles": tx_starts,
        "first_rx_start_cycle": start,
        "received_hex": bytes(receiver.fifo).hex(),
        "rx_completion_cycles": completions,
    }


def wire_frame(byte, period, *, width=8, idle=1, good_stop=True):
    levels = [0, *((byte >> bit) & 1 for bit in range(width)), int(good_stop)]
    edges = [-(-i * period.numerator // period.denominator) for i in range(len(levels) + 1)]
    return [level ^ (1 - idle) for i, level in enumerate(levels)
            for _ in range(edges[i + 1] - edges[i])]


def phase_sweep(first, second):
    """Drive all start offsets during one TX frame at each selected baud."""
    profiles = {}
    delays = [second - (start + RX_SYNCHRONIZER_TICKS) for start in range(first, second)]
    for name, scale in (("slow", Fraction(98, 100)), ("nominal", Fraction(1)), ("fast", Fraction(102, 100))):
        baud = BAUD * scale
        period = CLOCK_HZ / baud
        byte = 0x96
        frame = wire_frame(byte, period)
        latest_first_data_sample = -(-2 * period.numerator // period.denominator) - 1
        center = 3 * period / 2
        # Frame-relative samples avoid replaying the unchanged transmit trace.
        # Every phase still gets a separately armed receiver and actual samples.
        for offset in range(second - first):
            receiver = TimedReceiver()
            start = first + offset
            receiver.step(start - 1, 1)
            for i, pin in enumerate(frame):
                receiver.step(start + RX_SYNCHRONIZER_TICKS + i, pin)
            assert receiver.fifo == deque([byte]) and not receiver.framing_error
        profiles[name] = {
            "peer_baud": float(baud),
            "starts_exercised": len(delays),
            "tx_program_received": 0,
            "notification_queued": len(delays),
            # Grant the engine an immediate opportunity to read the synchronized
            # pin at the next TX byte boundary. Real dispatch also takes cycles.
            "notification_late_for_first_data_center": sum(delay > center for delay in delays),
            "notification_after_first_data_window": sum(delay > latest_first_data_sample for delay in delays),
            "timed_receiver_passed": len(delays),
        }
    return profiles


def make_vectors(path):
    """Produce a cycle-by-cycle RTL comparison including FIFO boundaries."""
    cycles = []
    cycle = 0
    period = Fraction(CLOCK_HZ, BAUD)

    def exercise(wire, *, bit_ticks=BIT_TICKS, width=8, idle=1, pop_cycles=(), flush_at=None):
        nonlocal cycle
        receiver = TimedReceiver(bit_ticks=bit_ticks, width=width, idle=idle)
        stop_sample = bit_ticks // 2 + (width + 1) * bit_ticks
        for offset, pin in enumerate(wire):
            reset = offset == 0
            enable = offset != flush_at
            pop = offset in pop_cycles
            cycle += 1
            outcome = receiver.step(cycle, pin, pop=pop, enable=enable, reset=reset)
            cycles.append((int(reset), int(enable), pin, int(pop), bit_ticks, width - 1, idle,
                           len(receiver.fifo), receiver.fifo[0] if receiver.fifo else 0,
                           int(receiver.framing_error), int(receiver.overrun),
                           outcome if outcome is not None else -1))
        return receiver, stop_sample

    idle = [1] * 4
    frames = [wire_frame(value, period) for value in (0x96, 0x25, 0x69)]
    regular = idle + frames[0] + frames[1] + [1] * 12
    rx, _ = exercise(regular)
    assert list(rx.fifo) == [0x96, 0x25] and not rx.overrun
    overflow = idle + sum(frames, []) + [1] * 12
    rx, stop_sample = exercise(overflow)
    assert list(rx.fifo) == [0x96, 0x25] and rx.overrun
    third_stop = len(idle) + len(frames[0]) + len(frames[1]) + stop_sample
    rx, _ = exercise(overflow, pop_cycles=[third_stop])
    assert list(rx.fifo) == [0x25, 0x69] and not rx.overrun
    rx, _ = exercise(idle + [0] * 20 + [1] * 200 + frames[0])
    assert list(rx.fifo) == [0x96] and not rx.framing_error
    rx, _ = exercise(idle + wire_frame(0x96, period, good_stop=False) + [0] * 200 + idle + frames[1])
    assert list(rx.fifo) == [0x25] and rx.framing_error
    rx, _ = exercise([0] * 4 + wire_frame(0x55, period, width=7, idle=0), width=7, idle=0)
    assert list(rx.fifo) == [0x55]
    odd_ticks = 261
    odd_stop_sample = len(idle) + odd_ticks // 2 + 9 * odd_ticks
    rx, _ = exercise(idle + wire_frame(0x93, Fraction(odd_ticks)), bit_ticks=odd_ticks,
                     pop_cycles=[odd_stop_sample])
    assert list(rx.fifo) == [0x93] and not rx.framing_error
    rx, _ = exercise(idle + wire_frame(1, Fraction(4), width=1), width=1, bit_ticks=4)
    assert list(rx.fifo) == [1] and not rx.framing_error
    rx, _ = exercise(regular, flush_at=len(regular) - 1)
    assert not rx.fifo and not rx.overrun and not rx.framing_error
    rx, _ = exercise(overflow, flush_at=len(overflow) - 1)
    assert not rx.fifo and not rx.overrun and not rx.framing_error
    rx, _ = exercise(idle + frames[0][:900] + [1] * 1000, flush_at=len(idle) + 900)
    assert not rx.fifo and not rx.framing_error

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(" ".join(map(str, row)) + "\n" for row in cycles), encoding="ascii")
    return len(cycles)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vectors", type=Path, required=True)
    args = parser.parse_args()
    starts, _ = transmit()
    report = {
        "clock_hz": CLOCK_HZ,
        "bit_ticks": BIT_TICKS,
        "tx_first_two_start_cycles": starts,
        "tx_busy_cycles_per_frame": starts[1] - starts[0],
        "phase_sweep": phase_sweep(*starts),
        "full_duplex": run_full_duplex(starts[0] + 123),
        "rtl_vector_cycles": make_vectors(args.vectors),
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
