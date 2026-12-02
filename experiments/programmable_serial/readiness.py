"""Measure program budgets, FIFO service and event capture on the v2 model."""

import argparse
import json
from pathlib import Path

from model.engine import Fault
from tools.assembler import assemble
from tools.i2c import program as i2c_image
from tools.ps2 import echo_program
from tools.swd import swj_program

from .benchmark import run_swd
from .engine import SerialEngine
from .images import swd_image

ROOT = Path(__file__).resolve().parents[2]


def run_profile(name, incoming, expected_reply, expected_rx, trap=0):
    source = (ROOT / f"programs/{name}.asm").read_text()
    words = assemble(source, isa=2)
    engine = SerialEngine(half_period=10, fifo_timeout=64)
    engine.load_program(words)
    engine.start()
    selected = False
    clock = False
    edges = 0
    reply = []
    for _ in range(2000):
        data = incoming[edges] if edges < len(incoming) else 0
        row = engine.tick(data << 2)
        if row.uio_oe & 1 and not row.uio_out & 1:
            selected = True
            new_clock = bool(row.uio_out & row.uio_oe & 8)
            if new_clock and not clock:
                if row.uio_oe & 2:
                    reply.append(int(bool(row.uio_out & 2)))
                assert not row.uio_oe & 4
                edges += 1
            clock = new_clock
        if not row.running:
            break
    assert selected and not row.running and row.uio_oe == 0 and row.trap_code == trap
    assert row.fault == (Fault.PROGRAM_TRAP if trap else Fault.NONE)
    assert reply == expected_reply and bytes(engine.rx_fifo) == expected_rx
    return {"words": len(words), "cycles_at_20_mhz": row.cycle, "wire_clocks": edges,
            "rx_bytes": len(engine.rx_fifo), "trap": trap}


def bits(value, count):
    return [(value >> i) & 1 for i in range(count - 1, -1, -1)]


def event_study():
    words = assemble("""
        LOAD_TX 0
        SERIAL P3, P1, -, 8, MSB, 0, LATCH, FIFO
        WAIT P4, 1, 64
        HALT
    """, isa=2)

    def run(events, depths):
        engine = SerialEngine(half_period=10)
        engine.load_program(words)
        engine.start()
        queue = {n: [] for n in depths}
        drop = dict.fromkeys(depths, 0)
        previous = False
        busy = []
        observed = None
        while engine.running:
            cycle = engine.cycle + 1
            level = any(start <= cycle < start + width for start, width in events)
            row = engine.tick(16 if level else 0)
            sampled = bool(row.sampled_pins & 16)
            if row.pc_before == 1:
                busy.append(cycle)
                if sampled and not previous:
                    for depth in depths:
                        if len(queue[depth]) == depth:
                            drop[depth] += 1
                        else:
                            queue[depth].append(cycle)
            if row.pc_before == 2 and row.retired:
                observed = cycle
            previous = sampled
        return busy, observed, queue, drop

    busy, _, _, _ = run([], [])
    cases = [run([(offset, 20)], [1]) for offset in busy]
    _, observed, queue, drop = run([(20, 20), (80, 20)], [1, 2])
    _, held, _, _ = run([(20, 200)], [])
    return {
        "packed_busy_first_and_last_cycles": [busy[0], busy[-1]],
        "short_pulse_cycles": 20,
        "start_offsets_swept": len(cases),
        "missed_by_wait": sum(observed is None for _, observed, _, _ in cases),
        "held_level_observed_cycle": held,
        "two_pulse_case": {"polled_cycle": observed, "queued": queue, "dropped": drop,
                           "first_service_cycle": busy[-1] + 1},
    }


def study():
    reply_name = "serial_command_reply"
    read_name = "serial_four_word_read"
    payload = bytes((0x96, 0, 0xff, 0x53))
    good = bits(0xc3, 8)
    corrupt = list(good)
    for index, byte in enumerate(payload):
        word = bits(byte, 8)
        parity = byte.bit_count() & 1
        good += word + [parity]
        corrupt += word + [parity ^ int(index == 2)]
    factored = assemble(Path(__file__).with_name("swd_factored.asm").read_text(), isa=2)
    swd_cases = [(ack, False) for ack in range(8)] + [(1, True)]
    before = [run_swd(*case, True) for case in swd_cases]
    after = [run_swd(*case, True, words=factored) for case in swd_cases]
    for original, revised in zip(before, after):
        for field in ("status", "target_clocks", "rx_bytes"):
            assert original[field] == revised[field]
    return {
        "profiles": {
            "command_alpha": run_profile(reply_name, bits(0xa, 4), [0] * 4 + bits(0x96, 8), b""),
            "command_beta": run_profile(reply_name, bits(0x5, 4), [0] * 4 + bits(0x69, 8), b""),
            "command_invalid": run_profile(reply_name, bits(0, 4), [0] * 4, b"", 0x31),
            "four_words": run_profile(read_name, good, [], payload),
            "third_word_corrupt": run_profile(read_name, corrupt, [], payload[:3], 0x32),
        },
        "reference_image_words": {
            "packed_swd": len(swd_image()),
            "factored_swd": len(factored),
            "i2c_read": len(i2c_image(100, True)),
            "ps2_echo": len(echo_program()),
            "swj_dpidr": len(swj_program()),
        },
        "factored_swd_cases": after,
        "ideal_host_service": {
            "host_hz": 1_000_000,
            "wire_bits_per_direction_per_batch": 32,
            "full_duplex_host_clocks_per_batch": (8 + 9) * 8,
            "full_duplex_payload_bits_per_second_per_direction": 32 * 1_000_000 / ((8 + 9) * 8),
            "four_byte_fifo_time_us_at_1_mbit": 32,
        },
        "events": event_study(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = json.dumps(study(), indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(result, encoding="utf-8")
    print(result, end="")


if __name__ == "__main__":
    main()
