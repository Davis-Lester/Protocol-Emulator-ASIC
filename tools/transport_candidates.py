"""Analytical transport comparison. No candidate RTL or cycle simulation."""
import argparse
import hashlib
import json
from pathlib import Path

def compare():
    rows = []
    # TX uses n+4 wire bytes. RX uses n+5 including requested count.
    # Existing single-byte RX has no count payload and uses five bytes.
    for depth in (4, 16, 64):
        for packed in (False, True):
            bits = 8 if packed else 1
            for burst in (False, True):
                count = depth if burst else 1
                clocks = 8 * ((2 * count + 9) if burst else 10)
                rows.append({
                    "fifo_depth": depth, "packed_bits_per_fifo_byte": bits,
                    "burst": burst, "payload_bytes_per_direction": count,
                    "host_clocks_per_exchange": clocks,
                    "wire_bits_per_exchange": bits * count,
                    "ideal_wire_bits_s_at_1MHz_host": 1000000 * bits * count / clocks,
                    "prefilled_run_us_at_1MHz_wire": depth * bits,
                })
    return rows

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    rows = compare()
    # Independently specified byte accounting for representative cases.
    assert rows[0]["host_clocks_per_exchange"] == 80
    assert rows[1]["host_clocks_per_exchange"] == 136
    assert rows[3]["wire_bits_per_exchange"] == 32
    result = {
        "method": "Wire byte accounting for alternating TX/RX commands",
        "limitations": [
            "Excludes CS gaps, status polls, scheduling, loading and startup",
            "No overlap credit or measurement of real host service",
            "Repeated JTAG shifts with fixed TMS only; variable TMS needs another stream",
            "SWD direction changes, ACK decisions and turnarounds excluded",
            "FIFO depth is a parameter sweep, not a proposed final allocation",
        ],
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "rows": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2))
    for row in rows:
        if row["fifo_depth"] == 4 or (row["burst"] and row["packed_bits_per_fifo_byte"] == 8):
            print(row)

if __name__ == "__main__":
    main()

