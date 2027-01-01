# Autonomous TX synthesis comparison

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Reviewed 2026-12-17 on isolated `codex/autonomous-tx-synthesis`. Local Codex
owns this user-authorized synthesis/STA experiment; server physical EDA
ownership is unchanged. The production RTL, model, 45-word program, FPGA
files and physical constraints are unchanged from verified `a2c4ee7`.
The experiment runner was committed at `4b0b839` before execution.

## Measured cost

Only `ENABLE_AUTONOMOUS_TX` changes between each pair. Packed serial, timed
RX, autonomous RX, packet and byte operations stay enabled. The whole chip
retains USB and Ethernet; its ASIC reset path is selected.

| Scope | Autonomous TX | Mapped area (um2) | Cells | Register bits | Worst setup slack (ns) |
| --- | --- | ---: | ---: | ---: | ---: |
| Core | Disabled | 184053.8322 | 9337 | 2060 | -2.5704 |
| Core | Enabled | 227923.6050 | 12004 | 2514 | -6.9564 |
| Full chip | Disabled | 457325.2656 | 23285 | 5315 | -20.0211 |
| Full chip | Enabled | 500001.2010 | 26218 | 5769 | -28.1605 |

Core area increases 43869.7728 um2 (23.8353%), with 2667 extra mapped cells.
Full-chip area increases 42675.9354 um2 (9.3316%), with 2933 extra mapped
cells. Both add 454 register bits net. The full-chip totals were corrected during
GDS preparation to include 927 synchronous-reset bits present in each variant;
the feature delta, area and timing values are unchanged. Independent flattening/optimization
accounts for the different mapped deltas. The enabled core contains 256
FIFO storage flops and 61 serializer/control flops, plus configuration,
staging and core control. Storage maps to registers, without an SRAM macro.

The previous RTL verification establishes the benefit: a 45-word CRC16
program, 14 words (23.73%) smaller than the 59-word implementation, leaving
19 words free. The encoded model handles 32 maximum-length packets with
672 correct reply bytes, RX peak 1 and TX peak 20, without host operations
during execution. RTL/model comparison also covers that maximum-length
stream. See AUTONOMOUS_TX_RTL.md and AUTONOMOUS_TX_MODEL_RESULTS.json for
those prior functional results and their source identities. The fixed
64-word instruction memory remains allocated in both synthesis variants;
shorter programs provide capacity headroom rather than a memory area saving.

## Timing interpretation

All four ideal-clock 20 ns setup targets fail. Successful execution of the
analysis does not mean successful timing closure. Core setup slack worsens
by 4.3860 ns; full-chip setup slack worsens by 8.1394 ns. Worst register-path
arrivals are 22.4407 /26.7807 ns for the core and 39.8218 /47.9681 ns for the
full chip (disabled/enabled).

Both core critical paths launch at pc[0]. The disabled endpoint is
byte_storage[11][0]; the enabled endpoint is sender.gap_left[0]. pc[0]
drives 396 /397 direct mapped pin loads. Its reported clock-to-Q alone is
12.8092 /14.2117 ns, before instruction selection and execution/abort logic.
The new path reaches serializer control through the instruction/control
network; this deserves inspection after physical buffering.

Both full-chip worst setup paths launch at reset_pipe[1] and end at
usb.idle_ticks[0]. Direct reset-pipeline pin loads grow 472 to 670. The
launch clock-to-Q is 10.7922 /15.2758 ns, followed by heavily loaded reset
control gates. Separate internal reset recovery checks also fail:
-6.7773 /-14.9020 ns. They remain analyzed; only external rst_n is exempted.
The reviewed JSON records both clk and async_default groups, so the first
printed recovery path is not mistaken for the worst setup path.

This experiment performs no fanout repair, placement, CTS or wire-parasitic
analysis. These highly loaded nets make the unbuffered estimates unsuitable
as a routed frequency prediction. Buffering may improve them, while physical
wires, extra buffers and clock trees add cost. No achieved clock rate, hold
closure, power, routed area or final 8x4 fit is established.

## Method and inspected diagnostics

Yosys 0.33 (2584903a060), ABC 1.01 (2024-04-01 Ubuntu build), OpenSTA 2.0.17
ran locally under WSL Ubuntu 24.04, reusing the existing extracted tools.
The single typical 1.2 V, 25 C library is
sg13cmos5l_stdcell_typ_1p20V_25C.lib from locally pinned IHP source
89d42ee6d2fd9b50b86a1aada6fee6673c3e6008. Liberty SHA256 is
6f3008e464f55d3813b9d1caecda3ac9d64fcc4fe850e2d36f329b57fcfc45f5.
This older local library supports a controlled comparison; the current
selected official-flow PDK/corner models remain authoritative for signoff.

Mapping steps are identical: flatten, memory_map, generic techmap,
dfflibmap and ABC Liberty mapping. Both variants explicitly resolve unused
RMII address-hole drivers to zero with setundef -undriven -zero, as in the
previous byte-extension comparison. No generic or scan cells remain. All
three Yosys check summaries in each variant report zero problems.

STA uses an ideal 20 ns clock, 2 ns I/O delays, 0.1 ns input transition and
0.005 pF output load. These are comparison assumptions, with the same generic
experiment SDC in both variants, rather than production RMII signoff SDC.
No static-mode timing exception or internal-reset false path was added to
improve the result. This is max-delay/setup analysis; hold was not analyzed.

Inspected warnings are expected FIFO conversion to registers, unsupported
scan-flop Liberty functions skipped by mapping, and ABC's combinational
network notice because sequential mapping is performed separately. The
missing input delay is rst_n, explicitly false-pathed. The core's twenty
unconstrained STATUS output bits are constant zero. The chip's two are
constant uo_out[7] and the constant D input of reset_pipe[0]. Each was checked
in its mapped netlist. No other unconstrained endpoints or STA errors were
accepted. All eleven tool commands exited zero; all four setup failures are
retained explicitly in the results.

Full logs, mapped netlists, scripts, tool versions, input hashes and exit
statuses remain in ignored runs/tx-synth-qzrwccwp. The concise reviewed
AUTONOMOUS_TX_SYNTH_RESULTS.json binds these artifacts by SHA256. No library,
tool package, generated netlist or waveform is committed. Source checks
confirm all src/*.v and info.yaml match the verified RTL checkout after
normal CRLF/LF conversion. Infrastructure validation is recorded separately
from synthesis and timing analysis.

## Decision and reproduction

An isolated official-flow GDS trial is worthwhile: the 9.33% full-chip mapped
area increase buys verified concurrent RX/parsing and autonomous replies,
more program headroom, and configurable serial framing. The 23.84% core cost
is substantial and should remain visible in architectural decisions.

A trial must measure physical buffering/CTS overhead, placement utilization,
congestion, and setup/hold across the official corners. Inspect the new
core-to-serializer control path and shared reset paths, then require the
applicable DRC, antenna, LVS, precheck and gate-level regression results
before considering integration. Current negative synthesis slacks cannot
qualify the design. Physical fit and timing repair are unresolved, so the
recommendation authorizes no execution or merge by itself. GDS and KV260
remain on hold in this task; nothing is pushed.

From a Linux environment with the recorded tools and library:

```sh
python3 -B -m experiments.autonomous_tx.run_synth \
  --yosys /path/to/yosys --abc /path/to/yosys-abc --sta /path/to/sta \
  --techmap /path/to/yosys/techmap.v \
  --liberty /path/to/sg13cmos5l_stdcell_typ_1p20V_25C.lib
```

Use --git to select Windows Git when running WSL on a Windows-created
worktree. The extracted Ubuntu tools need their usr/lib/x86_64-linux-gnu in
LD_LIBRARY_PATH and usr/share/tcltk/tcl8.6 in TCL_LIBRARY. Exact native tool
commands and hashes are captured in the JSON. The local wrapper is preserved
in ignored runs/run-synthesis.sh.

AI assistance prepared the paired runner, executed local synthesis/STA,
inspected reports and documented the comparison. No production RTL changed;
no new functional or physical qualification is inferred from infrastructure
checks or the previous board/GDS results.
