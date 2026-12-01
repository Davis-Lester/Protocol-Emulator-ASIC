"""Measure v1 program occupancy and model timing with ideal FIFO service.

Run python -m tools.isa_benchmark --output runs/isa-benchmark.json.
This model benchmark excludes host SPI wire timing and external target behavior.
"""
import argparse
import hashlib
import json
import subprocess
from collections import Counter
from pathlib import Path

from model.engine import Engine
from tools.assembler import assemble
from tools.swd import dpidr_program

ROOT = Path(__file__).resolve().parents[1]


def measure(name, cycles):
    words = assemble((ROOT / "programs" / (name + ".asm")).read_text())
    engine = Engine()
    engine.load_program(words)
    engine.start()
    clock_edges = []
    tx_cycles = []
    rx_cycles = []
    retired = Counter()
    previous_clock = 0
    for _ in range(cycles):
        before_tx = len(engine.tx_fifo)
        before_rx = len(engine.rx_fifo)
        # Atomic host accesses model an ideal service envelope. Each consumed
        # byte becomes a real framed SPI command in the separate transport budget.
        push = 0x96 if before_tx < 4 else None
        pop = before_rx > 0
        row = engine.tick(pins=0, tx_write=push, rx_read=pop)
        if row.host_error or row.fault:
            raise RuntimeError(f"{name} failed at cycle {row.cycle}: {row}")
        if row.retired:
            opcode = row.word >> 20
            retired[str(opcode)] += 1
            if opcode == 8:
                tx_cycles.append(row.cycle)
            if opcode == 11:
                rx_cycles.append(row.cycle)
        clock = (row.uio_out & row.uio_oe) >> 3 & 1
        if clock and not previous_clock:
            clock_edges.append(row.cycle)
        previous_clock = clock
    def intervals(values):
        return dict(sorted(Counter(b-a for a,b in zip(values,values[1:])).items()))
    return {
        "program": name, "words": len(words), "cycles_observed": cycles,
        "tx_consumed": len(tx_cycles), "rx_produced": len(rx_cycles),
        "tx_byte_intervals_cycles": intervals(tx_cycles),
        "rx_byte_intervals_cycles": intervals(rx_cycles),
        "swclk_or_sck_rising_intervals_cycles": intervals(clock_edges),
        "retired_opcode_counts": dict(retired),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    census = {p.name: len(assemble(p.read_text()))
              for p in sorted((ROOT / "programs").glob("*.asm"))}
    census["swj_dpidr_generated"] = len(dpidr_program(select_swj=True))
    result = {
        "source_commit": subprocess.check_output(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip(),
        "source_sha256": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in [ROOT / "tools/isa_benchmark.py", ROOT / "model/engine.py",
                                    ROOT / "tools/assembler.py", ROOT / "tools/swd.py",
                                    *sorted((ROOT / "programs").glob("*"))] if p.is_file()},
        "assumptions": {
            "engine_hz": 20000000, "host_sck_hz": 1000000,
            "fifo_service": "Atomic per-cycle ideal host service, no wire overhead",
            "input_pins": "Constant zero, no independent target",
            "intervals": "All consecutive events including byte boundaries",
        },
        "program_words": census,
        "timing": [measure(n, 20000) for n in
                   ("uart_fifo_tx", "spi_mode0", "spi_mode1", "spi_mode2",
                    "spi_mode3", "jtag")],
        "transport_budget": {
            "wire_bytes_per_write_tx": 5, "wire_bytes_per_read_rx": 5,
            "one_direction_payload_bytes_s_ceiling": 25000,
            "duplex_byte_pairs_s_ceiling": 12500,
            "jtag_clocks_s_ceiling": 12500,
            "swd_response_bits_s_ceiling": 12500,
            "exclusions": "CS gaps, polls, program loading, scheduling and protocol overhead",
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
