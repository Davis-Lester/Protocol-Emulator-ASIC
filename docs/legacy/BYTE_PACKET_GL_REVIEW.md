# Routed CRC16 candidate and gate-level harness repair

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Local Codex review, 2026-12-16, isolated `codex/byte-crc-gds`.
This closes a testbench portability issue so gate-level verification can
assess the post-fabrication programmable byte/CRC extension.

## Routed evidence

[Run 49873030226](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/49873030226)
built source `5d99ae9f3cf234aac6eb1dbbbed952cb8507b440` using LibreLane
3.1.0rc1 and CMOS5L PDK `e73adb4045731ddec21634146d536380057f6a26`.
The official GDS and fanout jobs succeeded. The `tt_submission` ZIP matches
both the Actions digest and supplied log, SHA256
`b8d3026e47c40bb85ba9b202e7df4ee573feac24dfc8cb20f0df4a6910ecbc3e`.
Its commit and PDK manifests match the reviewed source and environment.

| Corner | Setup slack, ns | Hold slack, ns |
| --- | ---: | ---: |
| Fast | +4.267307 | +0.194788 |
| Slow | +0.897479 | +0.186202 |
| Typical | +3.645143 | +0.415912 |

The delivered metrics report zero setup/hold violations in every corner,
zero routed and Magic DRC errors, LVS errors, antenna violations, and
slew/capacitance/fanout violations. The repository fanout checker also
passes all three corners. This confirms routed closure of the prior
static-mode timing correction for this source. Qualification also requires
precheck and completed official gate-level functional verification.

## GL compilation failure and repair

The supplied GL job stops during Icarus elaboration, before simulation.
Icarus 13.0 reports two errors at `test/tb.v:62`: it cannot bind
`start_tests` in the CRC checker port connection, and points to its later
declaration inside `engine_checks.vh`. The missing `results.xml` is a
consequence of this compilation failure.

The fix moves the sole initialized `start_tests` declaration into `tb.v`
before the checker instance. The signal name, initialization, cocotb
interface, tests and production hardware are preserved. Local compilation
with the exact CI Icarus 13.0 package, PDK functional models and routed
netlist reproduces both original errors (exit 2). After the fix, GL and RTL
compilation both exit 0. The downloaded simulator package matches its
published SHA256 `888bca6b06289ea8b55368d43db38dc88932938319ab40d45a763ce5114e8505`.

The full routed functional regression passes in Questa Intel Starter
2023.3, including 383 independently checked CRC reply bytes, three modes,
twelve strap changes, startup checks and all inherited protocols. Independent
Python pulse/UART/JTAG/SWD scoreboards pass. Simulation finishes at
192.484303054 ms within the 220 ms deadline. This uses the standalone start
mechanism and functional cell models without SDF. Routed STA supplies
separate timing evidence.

Questa reports one combined-macro command-line warning and 840 elaboration
warnings. All 840 concern intentionally unused clock-load cell outputs in
the routed netlist (420 missing-output and 420 port-count notices across two
DUTs). The missing outputs are X for buffers and Y for one inverter per DUT.
No other warning categories or errors were present. No warnings were
suppressed to obtain this result.

Local Icarus compilation passes and simulation passes reset/mode checks.
Its full simulation was manually stopped after slow progress. Its exit
status is zero on termination and is not accepted as a full pass. A bounded
verbose diagnostic confirms progress (3,456 time steps) and exits 124 after
30 wall seconds. Official cocotb/Icarus GL completion still requires the
updated source to be pushed. Precheck was still in progress at review.

Commands, input hashes and parsed results are recorded in
[BYTE_PACKET_GL_RESULTS.json](results/BYTE_PACKET_GL_RESULTS.json). Generated logs,
vectors, full netlist, PDK models and tool binaries remain under ignored
`runs/gl-49873030226/`. Only the harness correction and concise reviewed
evidence are committed.

Local Codex owns testbench changes and local execution for this repair.
Official CI owns subsequent qualification. AI assistance analyzed the log,
reproduced the failure, moved the declaration and reviewed physical metrics.
