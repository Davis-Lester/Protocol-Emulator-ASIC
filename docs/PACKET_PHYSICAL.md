# Extension-enabled physical-test candidate

Branch: `local/packet-physical`, based on verified packet RTL `316965b`.
Local Codex owns this source, synthesis and regression preparation. The user
owns push/GDS submission. KV260 and FPGA builds remain deferred.

The Tiny Tapeout top now defaults ENABLE_PACKET_OPS to 1; the standalone
core still defaults it to 0. Other feature defaults and physical constraints
are unchanged. SERIAL_CAPS reports 07. The exact 35-word packet program is
included in the official shared RTL/gate-level pin bench through
`test/packet_checks.vh`, called in the normal complete regression. It uses
only public host/protocol pins, so it also applies to a synthesized netlist.
`pulse_reference.prepare` generates the same packet image for both jobs.
The cocotb and Questa deadlines are 220 ms to accommodate the added case.

After the behavioral runs, the runner CLI was tightened to reject conflicting
test modes. A separate CLI check confirms rejection before execution; no RTL,
bench stimulus or expected results changed after the passing pin runs.

The packet regression checks capability/configuration, all 35 SPI writes,
valid two-byte replies, bad-check rejection, framing and truncation recovery,
exclusive RX ownership, continued execution and STOP release. A clocked,
independent UART monitor checks six reply bytes. The failure/finish protocol
is the same as the existing official bench. `--packet-pins` selects this
shared case locally; it does not replace the complete official test.

## Local synthesis

Yosys 0.62 (7326bb7d6), yowasp package 0.62.0.0.post1088. Both variants use
identical protocol_core/timed_rx sources and enable packed, timed and autonomous
RX. Only ENABLE_PACKET_OPS changes. The core is flattened, memory mapped,
techmapped, checked, and mapped with dfflibmap/ABC to the same typical library.

| Metric | Packet disabled | Packet enabled | Delta |
| --- | ---: | ---: | ---: |
| Mapped core area, µm² | 164,311.7994 | 166,973.1462 | +2,661.3468 / +1.6197% |
| Mapped physical cells | 9,054 | 9,217 | +163 |
| Register bits | 1,861 | 1,877 | +16 |
| Generic combinational logic depth | 66 | 69 | +3 |

Mapped counts exclude Yosys $scopeinfo metadata; no unmapped logic cells
remain. An initial parser check rejected this metadata and was corrected;
its failed record remains in `runs/packet-synth-ewl_yyzo`. The passing run
is `runs/packet-synth-c_wv6m9u/result.json`. All commands exit zero and
synthesis check assertions pass. This is core mapping, not whole-chip area,
placement utilization, routed timing, or a measured frequency limit. Logic
depth is not nanoseconds. The modest mapped increment supports proceeding
to the official routed experiment; it does not establish physical closure.

Library: the same IHP CMOS5L typical Liberty from the prior reviewed
89d42ee6 mapping checkpoint, SHA-256
`6f3008e464f55d3813b9d1caecda3ac9d64fcc4fe850e2d36f329b57fcfc45f5`.
Techmap SHA-256:
`4e20b4da50c8cbbba4d0cc790761cceffbab484cf9552db9d443913de3539cb2`.
Libraries, generated netlists and full logs are retained only in ignored
runs, not committed.

Reproduce mapping with the same local library and techmap paths:

```powershell
python -m experiments.serial_rx.run_packet_synth --liberty <typ.lib> --techmap <techmap.v>
```

## Verification and submission

The focused official packet case passes under Verilator 5.026 / GCC 14.2.0
in `runs/packed-rtl-f2of81gk/result.json`. The existing timed and autonomous RX pin cases also pass on the enabled top
in `runs/packed-rtl-0tp6v08s/result.json`. All 111 Python tests and the
repository structure check pass. The inherited packet RTL/model and disabled
baseline replay are documented in PACKET_RTL.md; this branch changes top
selection and regression integration, not those instruction semantics.

```powershell
python -m experiments.programmable_serial.run_rtl --verilator-root C:/msys64/ucrt64/share/verilator --packet-pins
```

The existing GitHub gds workflow runs on push and uses the official pinned
Tiny Tapeout ttihp27a action with ihp-sg13cmos5l. It also runs three-corner
fanout checks, precheck and the shared gate-level test. The separate test
workflow runs the full shared RTL test and FIFO edge bench. No workflow
was dispatched and no push occurred during preparation.

Push from PowerShell using this explicit isolated checkout and branch:

```powershell
git -C "C:\Users\Lester\.codex\worktrees\packet-physical\protocol-emulator-asic" push https://github.com/Davis-Lester/Protocol-Emulator-ASIC.git local/packet-physical
```

Wait for the RTL test, GDS, fanout, precheck and gate-level jobs before
merging. Check source identity and capability 07, packet test completion,
zero DRC/LVS/antenna/precheck failures, nonnegative setup/hold at the target
50 ns period, zero TNS and zero fanout/slew/capacitance violations at all
corners. Inspect logs/reports rather than relying on job color alone.
Any timing/fit failure belongs to this candidate and must not be described
as qualified by the previous hardware checkpoint. GDS, gate-level execution
and routed timing remain unmeasured locally. No KV260 run is requested.

AI contribution: Codex prepared the enabled branch, integrated the pin-only
packet regression and image preparation, ran the local mapping comparison
and behavioral checks, and documented results and the manual submission.
