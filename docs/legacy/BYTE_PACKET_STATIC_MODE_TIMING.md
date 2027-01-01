# Reset-latched mode timing correction

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Reviewed 2026-12-16 by local Codex on isolated `codex/byte-crc-gds`.
This work establishes physical feasibility of the programmable byte/CRC
extension while preserving the operating RMII timing contract.

## Fifth failure

[Run 49736031021](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/49736031021)
used source `e7dfc87`, LibreLane 3.1.0rc1 and CMOS5L PDK
`e73adb4045731ddec21634146d536380057f6a26`. Its GDS_logs archive has SHA256
`2dd2b1955a0ab99a00ec5d86e504526cd22937f2a8477b8a0560c2b70089275b`.
The slow-only resizer diagnostic improved slow setup to +2.595186 ns but
introduced 4,453 fast-corner and three typical-corner hold violations.
Worst hold was -1.277782 ns. It is superseded by this correction.

## Timing contract and implementation

`usb_mode` and `rmii_mode` are sampled only while `rst_n` is low. They remain
fixed after reset. Outputs are disabled during reset and the two-clock
release pipeline. The previous failed setup path starts at `usb_mode` and
ends at `uio_out[2]`; applying a per-cycle launch assumption to this static
control had led to extensive hold buffering and a slow-corner setup failure.

The candidate restores optimization across all timing corners by removing
`RSZ_CORNERS`. `src/rmii_io.sdc` now applies a finite maximum delay of two
clock periods (40 ns at 50 MHz) through these two mode nets to only the
three RMII TX outputs. External output delay and uncertainty still consume
part of this bound. A hold-only false-path exception covers the same scope,
because modes change while outputs are disabled. Net/port existence guards
fail if synthesis loses the expected names.

RMII data setup and hold remain checked every 20 ns. Existing input delays
(maximum 14.5 ns, minimum 1.5 ns) and output delays (maximum 4.5 ns, minimum
-2.5 ns) are retained. Production RTL is unchanged. Any future runtime mode
switching must revise this timing contract and its constraints.

## Measured replay and functional checks

OpenROAD `26Q2-1164-g08f67ee5ec` replayed portable netlist/LEF/SPEF and the
exact PDK libraries. It first reproduced all six fifth-run setup/hold
corner slacks within 0.000002 ns. The paired experiment then used the
fourth-run routed netlist and parasitics, changing only the mode constraints.
Original slow setup -0.142727 ns becomes +0.620697 ns.

| Corner | Setup slack, ns | Hold slack, ns |
| --- | ---: | ---: |
| Fast | +4.303401 | +0.170311 |
| Slow | +0.620697 | +0.234271 |
| Typical | +3.698196 | +0.376489 |

The formerly failing slow `usb_mode` to `uio_out[2]` path remains explicitly
checked for settling. It has 15.392728 ns arrival, 35.250000 ns required and
+19.857273 ns slack. Its hold report contains no paths, as intended.

The complete Questa Intel Starter 2023.3 pin regression passes in
`runs/questa-engine-tzgfojwx`, including 383 independently checked CRC reply
bytes and the inherited USB, RMII and programmable-engine tests. New black-box
checks cover all three modes, twelve live strap changes after reset, output
release during reset and the two-clock startup pipeline. Compilation and
simulation report zero errors and warnings, finishing at 192.484303054 ms
within the 220 ms deadline. The four-case Tcl scope/guard test passes.
`python -B scripts/workflow.py check` and `git diff --check` pass as
infrastructure checks.

Machine-readable results, commands and input hashes are in
[BYTE_PACKET_STATIC_MODE_TIMING_RESULTS.json](results/BYTE_PACKET_STATIC_MODE_TIMING_RESULTS.json).
The portable harness is
[replay_static_mode_timing.tcl](../../verification/replay_static_mode_timing.tcl).
From an environment with the recorded OpenROAD and library views, set
`REPLAY_DIR` to the local replay directory, `REPLAY_DESIGN=fourth` and
`REPLAY_MODE=baseline` or `candidate`, then run:

```sh
openroad -exit verification/replay_static_mode_timing.tcl
```

The input directory contains `fourth.v`, `fourth.spef`, `candidate.sdc`
(the original resolved SDC) and `lib/` with the hashed LEFs and three
Liberty views. Generated inputs and full logs stay in ignored `runs/`.
Downloaded tools and PDK libraries are excluded from commits.

## Limits and handoff

This replay verifies an SDC change on existing routing. A fresh official
synthesis/place/route run is still required. Review every corner's setup,
hold, slew, capacitance and fanout; inspect DRC, LVS, antenna, precheck and
gate-level results for that exact new commit before claiming qualification.
The local binary is older than CI and cannot read its OpenDB schema 0.141,
so the replay uses portable views. An exploratory automatic-repair attempt
on imported geometry crashed; no optimization result from it is accepted.
The successful evidence is the clean STA replay and inspected reports.

Local Codex owns this isolated correction, tests and review. Official CI
owns the next physical execution after the user pushes. AI assistance
performed failure analysis, implemented constraints/tests, reproduced timing
and prepared this record. No KV260 rebuild is required for this ASIC-only
constraint change; job 2437 remains separate FPGA evidence.
