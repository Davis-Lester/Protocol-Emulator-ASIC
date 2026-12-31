# Current handoff

## Tasks 1 and 2 integration on protocol-swap-integration

Local Codex prepared a direct descendant of main a117d3c with the
[CRC-16 gate replay](KV260_FULL_CRC.md#functional-gate-replay-of-the-crc-16-sent-image),
[protocol switching regression](PROTOCOL_SWAP.md) and
[KV260 job 2443 evidence](KV260_SWAP.md#job-2443-review). No open PRs
were found at review. Davis controls push and merge. The diff leaves
the ASIC inputs and workflows unchanged and skips automatic GDS.

Integration checks passed 206 software tests, the pulse demo, workflow
structure and all 11 storage inputs. Gate drivers check the pinned
manifest and source hashes without requiring historical branch refs.
Three changed source hashes were rejected. Use Windows Questa and
the original archive for the pinned swap trace (including CRLF bytes).

Fresh RTL runs/protocol-swap-gyyusbp4 and gate runs/swap-gl-y_0ev_4q
matched the original 240-record trace exactly. CRC smoke passed again
in runs/gl-crc-ha0ngfvx. Both used the existing netlist and had only
the documented clock-load optimizer warnings. Re-audited the full five
CRC suites, earlier switch traces and job 2443 including regeneration
of the source bundle (runs/crc.log, swap.log and board.log under runs).
No new FPGA, layout or signoff run. Wait for ordinary GitHub checks.

## KV260 F4 single-bitstream protocol swap passed job 2443

Local Codex prepared [the single-bitstream replay](KV260_SWAP.md) on
study/kv260-swap from 0d47d21. No production changes. Source archive
runs/kv260-swap-src.tar.gz SHA-256
960b9fbfa057c2d5ae1d009d3d15d7e6ea39629469c8e3aa84763fcd30be72f2.
All 24 members checked. The build scripts, clocks, physical constraints
and Linux transport match job 2442. Verilator 5.026 passed 3,980,576
clocks, 14,304 reply bits and 228 changes. The injected MISO expectation
error was detected at clock 774. No elaboration warnings. Compiler
warnings in simulator support code. Local records in
runs/swap-fpga-s8z7atpm/kv260-swap-src/runs/kv260-packet-29viuked.

Davis ran [job 2443 on kv260-05](KV260_SWAP.md#job-2443-review).
Local Codex verified both submitted hashes, 88 collected files and
all 24 regenerated source members against fixture 772d59b. F4 passed
at 20.003 MHz with all 228 changes, 14,304 SPI samples and four
comparator controls. SENT, NEC, UART/SPI and a new SENT list ran
on one FPGA image without a chip reset between workloads.
Vivado 2025.2.1 setup +37.091 ns, hold +0.023 ns in AXI interconnect.
4,189 LUTs, 2,774 registers, 15 BRAM tiles, zero DSPs. No critical
warnings or routed DRC or methodology findings. Retain the narrow
hold margin and noncritical device warning in the release record.
Internal digital peer test only. The ASIC design is unchanged.

## Same-instance gate replay passed on study/protocol-swap-gl

Local Codex replayed f5865e9 on the archived 142a12e storage netlist
from run 51892101097, attempt 1, artifact 17893989347. See the [driver
and reproduction steps](PROTOCOL_SWAP.md#functional-gate-level-replay).
All 11 design inputs and the Task 1 ZIP, Verilog and cell hashes match.
Questa 2023.3 ran 3,980,576 clocks and 267 host commands on one instance
at nominal 20 ns. No reset or deselection followed initial power-up.

All 204 loaded words matched. The four images, SPI vectors and 240 trace
records (225 driven-pin changes) matched the original RTL run byte for byte.
Trace SHA-256 93094d6028e38ebd80db1a0433bca337626e31a82b20a0d353ba6c8624a80548.
The per-program models, waveform checks and six negative controls passed.
STOP-to-launch gaps were 33,840, 57,296 and 71,120 clocks with outputs
released. SENT produced two frames, NEC sent 34 CB 96 69, the bad UART
packet was silent and the valid reply overlapped all eight SPI samples
with FB loopback. Reloaded SENT produced three frames with new data.

Evidence in runs/swap-gl-h52uu_hw/report.json and runs/audit.log. The
32 optimizer warnings were paired notices for the open outputs of 16
clock-load buffers. Functional simulation without SDF. No new layout,
board job or production changes. The original routed STA still applies.

## Same-instance protocol switching passed on study/protocol-swap

Local Codex verified [SENT to NEC to UART/SPI and back to SENT](PROTOCOL_SWAP.md)
on the unchanged main a117d3c ASIC top, isolated from Task 1 at 7df8ed8.
Questa 2023.3 ran 3,980,576 clocks at nominal 20 ns, 267 host commands
and four image loads (64, 29, 47, 64 words). All 204 words matched in
instruction memory. One initial reset, no deselection, no host request
during autonomous operation before STOP and no driven pins while stopped.
The RTL pin traces matched the per-program models. Six negative controls
passed. All eight SPI sample edges overlapped UART transmission. The
second SENT run used new data with the exact first image.

STOP-to-launch gaps were 33,840, 57,296 and 71,120 clocks. This is
controlled reload with downtime. No production edits, GDS or board run.
Local evidence and checksums are in runs/protocol-swap-ny3cz1m5/report.json.
The preliminary simulation finished before its Python audit was complete.
The full rerun with memory checks passed and reproduced the trace exactly.

## CRC-16 SENT functional gate replay passed on study/full-crc-gl

Local Codex verified merged main a117d3c against the archived storage
netlist from 142a12e, run 51892101097, attempt 1. ZIP hash matches the
record below. Routed Verilog SHA-256 is
d8eeb1d9c6d35fd0526058e84ee1f5c96575cbfa689964bfc5e0d799924ba23c.
All 11 ASIC inputs match. See [reproduction and scope](KV260_FULL_CRC.md#functional-gate-replay-of-the-crc-16-sent-image).

Questa 2023.3 with functional CMOS5L cells passed all five suites at
nominal 20 ns. The 64-word image and vectors matched the audited RTL
run at 74480b5 (full-crc-integration/runs/full-crc-3sjv86qp). All 16,443
recorded events matched across 13,772,490 clocks, 13,649 SPI requests
and 12,968 storage byte checks. The model and waveform oracle agreed
on 69 frames, 1,380 edges and all 16 CRC4 values. Both fault paths
released outputs on all 1,184 invalid trials. The eight-byte smoke cases
gave 0x93/PC13 at 109 clocks and 0x02/PC64 at 108. All 22 interrupted
admissions passed. A deliberate four-bit CRC collision was accepted.
Five altered traces were rejected by the checker.

Local evidence in runs/gl-crc-7mklpwj0/report.json, runs/gl-audit.log,
runs/controls.log and runs/reference-audit.log. The 32 optimizer warnings
cover only the open X outputs on 16 clkload buffers. An initial monitor
misidentified the host phase and a log check missed the Questa prefix.
Both were fixed before the full pass. The final driver excludes itself
from the RTL source comparison so it also works after staging. Its smoke
rerun passed (runs/gl-crc-o3k_l60t), and the generated bench is identical.
No netlist edit, SDF, new physical
flow, FPGA or board run. The previous routed STA remains authoritative.

## CRC-16 SENT integration on full-crc-integration

Local Codex prepared this branch from main 38cb31e with the [64-word
program, regression and FPGA demo](KV260_FULL_CRC.md). The program checks
the uploaded list before enabling SENT output using existing instructions.
All 11 qualified storage inputs match run 51892101097. The staged KV260
sources match all 24 files in the job 2442 source archive.

Integration rerun on 74480b5 with CI and handoff edits passed 204 model
tests, all five Questa suites and four audit controls (runs/full-crc-3sjv86qp,
runs/audit.log). Verilator reproduced the exact job 2442 source archive
(runs/full-crc-fpga-ji81h289). Both workflows passed actionlint. Local
path checks skipped the 16-file diff and selected each qualified input
alone and mixed with the diff. No GitHub, layout or board run was launched.

The GDS push filter covers info.yaml, src, config, macros, submodule and
attribute settings, input manifests and physical guards. The existing
branch exclusions still apply. This software and demo diff skips layout
on branch push and merge to main. Push and PR software checks include
the storage input comparison for this branch. Wait for normal CI.
Use manual GDS dispatch to validate flow-only changes when needed.
For gate-level test changes alone, dispatch gl-shards.yaml with a
successful matching source_run_id. Extend the filter when adding
physical inputs outside the listed paths.

## Full CRC-16 SENT passed KV260 job 2442

Davis ran job 2442 on kv260-08. Local Codex reviewed [the build, hashes
and board evidence](KV260_FULL_CRC.md#job-2442-review) on study/full-crc-kv260.
Both submitted hashes and all 88 collected files verified. Fixture ef5b5aa
uses the unchanged ASIC sources from 38cb31e. The 64-word image rejected
both corrupted lists without driving the output, then delivered four
correct frames twice across STOP/replay. All 160 transitions matched
at 19.986 MHz. Vivado setup +38.621 ns, hold +0.013 ns inside AXI GPIO,
3,795 LUTs, 2,664 registers, no critical warnings or routed DRC findings.
Keep the F3 sources and narrow hold margin with this evidence.

The permanent regression passed 204 model tests, full Questa, trace audit
and Verilator. This qualifies internal FPGA playback at the measured clock.
No external SENT rate test, ASIC change or new GDS run.

## Host storage integration on store-integration

Local Codex prepared a direct descendant of FOLD main 920f5d6e and
storage candidate 142a12e. No open PRs were found at review time.
Davis controls the push and merge. The public top defaults to storage,
FOLD and queued transfers enabled, FPGA_SYNC_RESET=0. The core takes the
top parameter. Expect SERIAL_CAPS FF. The 16-byte bank can replay a
changing data list without replacing the program. Stop before editing it.

[Storage GDS 51892101097](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51892101097)
was built from 142a12e05a88319ba3536bac69b55c3e46dbbf98. GitHub confirms
28 successful required jobs and the intentionally skipped viewer. All 25 GL
shards passed, including both storage and FOLD markers and same-instance
STOP/reload on shard 7. The antenna guard, three-corner fanout check and
official precheck passed. Prior artifact review recorded 10/10 prechecks,
+2.321 ns setup, +0.169 ns hold and 43.196% utilization at 20 ns in 8x4
CMOS5L. This integration rechecked the jobs and artifact metadata.

[tt_submission ZIP 17893989347](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51892101097/artifacts/17893989347)
SHA-256 7fd2c9e95b8526bf3caa635f4f69a7def1ce05d9fa3f8c25ac378edbe4961ea0.
The 11 guarded physical inputs and test directory are unchanged from
that candidate. Preserve the FOLD-only fallback at 920f5d6e
([run 51866173312](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51866173312)).

The integration push skips duplicate layout. Push and PR checks use
python scripts/check_fold_inputs.py --storage. After merge, main uses the
storage guard before official layout and requires both pin markers and
STOP/reload in GL. Review the merged main run before release. No tapeout
submission or release tag is implied.

Integration checks on the unchanged 142a12e design passed. Local logs
are in runs/ in the kv260-2440-2441 worktree. Infrastructure, the pulse
demo, 201 model tests, actionlint on three workflows and the 11-input
guard passed. A disabled top was rejected. Questa 2023.3 passed the full
pin suite, shard 7 with both markers and same-instance STOP/reload
(check0.log through check2.log). python -m experiments.store_rtl.run
passed 28 matched pin windows over 3,124,702 clocks per enabled variant,
1,019 requests each, plus 130 feature-off requests. The serial tail
canceled 12 lanes as expected across reset and deselection. See check3.log
and store-pins-vemgfx90/result.json. These are behavioral checks.

## KV260 release evidence for FOLD and host storage, 2026-12-26

Davis ran both jobs. Local Codex reviewed the returned archives and headnode
logs. Both pass the attended FPGA gate. Keep FOLD main and the storage
candidate distinct pending integration. No change to the ASIC release selection.

| Routed fixture | 2440 FOLD main | 2441 storage candidate |
| --- | ---: | ---: |
| Board | kv260-02 | kv260-03 |
| Capability / signature | 0x7f / F1 | 0xff / F2 |
| Measured clock | 19.986 MHz | 19.986 MHz |
| Worst setup / hold (ns) | +37.686 / +0.031 | +38.042 / +0.012 |
| CLB LUTs | 3,627 (3.10%) | 3,743 (3.20%) |
| CLB registers | 2,650 (1.13%) | 2,663 (1.14%) |
| Block RAM tiles / DSPs | 0 / 0 | 0 / 0 |

The same 59-word program generated SENT waveforms for 0x123456 and
0xabcdef. FOLD passed two 20-edge captures without reloading code.
Storage passed two 64-edge captures across STOP and replay without
reuploading the six bytes. Each checks A/B/A plus four edges of B.
The repeated 123456 log label identifies the starting value. The driver
checks edge times, CRC4, duplicate write and incomplete commit rejection,
and playback rejection after CLEAR. Both jobs reported first edge 2851
from running and zero faults. Internal P0 capture at the FPGA clock covers
cycle behavior only. External electrical interoperability and ASIC 50 MHz
timing require separate evidence.

Vivado 2025.2.1 build 6403652, packet profile, FPGA synchronous reset,
queue and FOLD enabled, storage enabled only for 2441. Both ece.sh builds
used bash fpga/kv260/build.sh packet and recorded exit 0. Both board logs
end in PASS after kv-submit -s ./protocol_demo -b ./protocol_demo.bin.
Routed timing summaries agree with timing.rpt. Both have zero setup and
hold total negative slack, +2.000 ns pulse-width slack, no unconstrained
internal endpoints, no clockless registers and no routing errors. Routed
DRC and methodology each report zero findings. Clock ancestry at 49.990 ns
and MMCM_X0Y3 placement checks passed. No critical warnings or errors found.
Ordinary warnings include generated IP connectivity, GPIO overrides,
multiple clocks and reset switching assumptions for power estimation.
Do not use this as measured power. Storage adds 116 LUTs and 13 registers
across the full fixture. Its narrow 12 ps hold margin is inside AXI GPIO.
Recheck hold on any rebuild.

Each Downloads/kv260-job-<job> archive verified all 88 collection entries.
The two submitted hashes per job match the archived binaries, build manifest
and returned SHA256SUMS. Firmware also matches the routed wrapper binary.
The embedded source manifests match the local kv260-fold-attended bundles.
All six staged RTL sources match Git byte for byte, with queued_transfer.v
staged as .sv. Each bundle includes the separate FPGA fixture and checker.

Job 2440 at `920f5d6e44e47705ceefca3bd82093b9e991c64c`

```text
a5e7a54ddde39afd952ccc311e6366a6551d207ca4dce77aefb00f44619de79e  kv260-fold-src.tar.gz
5a690c2b37bc32c43ceaceace55308168b3ede982ed638f564eb410aec8d20dd  kv260-job-2440-build.tar.gz
9c81705111ba16ad24f1a48eefc36ad0d8658ba552891f3b9eeacf8bfcb9e73d  fold-job.log
b9b0dc6e1d6e33740c59a53f2bcf13e9186cdf265c6834a44f9cce50a23c91da  protocol_demo
be810c51f6c47a8e18bb2caa85fa216f3e74077ec1e830825b327b6443f18f8d  protocol_demo.bin
```

Job 2441 at `142a12e05a88319ba3536bac69b55c3e46dbbf98`

```text
b9b553e9797520c3a2bde748a951ebd0a04b660f2a7477e77f8702e4c36686b4  kv260-store-src.tar.gz
a6138eb5ce7488da85de8341613cd52fab69b7106f26538cb28f6b6d0f41417f  kv260-job-2441-build.tar.gz
d4c3c3b5fcaec68fcbd2b7c052c44537de624e77b9f5e5adb1e4b2ea346bafbf  store-job.log
fb9ffa1c98bdf9dbfcf51befc874054b67dec107453630d05b2ebc1b65d0bde2  protocol_demo
1da9dec2c3d7fe4fbbd2bdd0c6d0c3f718de043d9b5f24131830abc8b393d748  protocol_demo.bin
```

## KV260 physical UART pass

User-supplied output for job 1796 on kv260-19 reports PASS KV260 UART loopback. The corrected application programs the scheduler-staged firmware, observes FPGA Manager operating, and maps kv260-mmio at /dev/uio4. GPIO DATA2=A0640000 passes the fixture signature check. Measured clock is 20.022 MHz. All four bytes (96, 00, FF, 53 hex) match TX, independent peer capture and engine RX readback after loading the two UART programs into the same configured FPGA. Raw terminal output is preserved under runs/kv260-local/job-1796.txt.

The submitted bitstream SHA-256 is d5b92b919401fac2decd481ffbb0361d0819d55ac65244a8b83a4f63f1a06ccd, matching the reviewed Vivado build. Reported routed setup and hold slack are +44.822 ns and +0.016 ns. Runtime initialization source is 87dc851. The board executable was compiled and submitted by the user; its final binary hash has not been supplied. This pass covers the internal FPGA peer. External-pin interoperability and physical SWD tests remain pending.

## KV260 runtime initialization correction

The supplied Lab 2 part1/sw/Board.cpp explicitly programs FPGA Manager from KV260_FIRMWARE_NAME before opening the UIO device. Our earlier application omitted that step and incorrectly assumed kv-submit configured the staged bitstream. Jobs 1793-1795 therefore did not establish execution of our fixture. The Linux entry point now loads the scheduler firmware, checks operating state, and discovers kv260-mmio by name and validates its mapping before accessing GPIO. The successful Vivado bitstream hash matches the submitted file. The user compiled and ran this correction successfully in job 1796.

## KV260 UART prototype

Local Codex prepared the board fixture, AArch64 application source and Vivado batch build on local/kv260-uart from ff8c52c. Verilator 5.026 exercised the same application transactions against the frozen engine and independent UART peer. All four transmitted, captured and returned bytes matched. See fpga/kv260/README.md for deployment. Vivado implementation completed and job 1796 subsequently passed the physical UART demonstration.

## SWD WAIT retries and USB host

The host software branches from SWJ commit `5755838`. Its optional FT232H
backend loads the direct or SWJ image, retries only explicit WAIT responses,
and reports DPIDR after HALT. The README includes the wiring and CLI. The
board provides reset and the 20 MHz engine clock.

Eight directed cases exercised the Python host's actual SPI GPIO waveform
against Verilator 5.026 running the frozen RTL, with an independent simulated
SWD target. Both direct and SWJ reads recovered from WAIT. Two WAITs followed
by OK returned `0x2BA01477` on the third attempt. Persistent WAIT stopped
at the configured limit. FAULT, malformed ACK, and bad parity after WAIT
each ended the read. The fixture checked the request, pin ownership, idle
clocks, HALT and exact attempt count. Local results are in the feature
checkout under `runs/host-check/results.json`. Physical USB and SWD hardware
testing remains pending.

## SWJ selection before the SWD ID read

`local/swj-select` starts at the SWD GDS candidate `37bdef5`. The optional
64-word image combines the JTAG-to-SWD selection prefix with the original
DPIDR program. Follow the two image/host pairings in the README. The shared
regression starts a single-drop simulated SWJ-DP in JTAG mode, samples the
key on SWCLK, and expects DPIDR `0x2BA01477`. A second run flips one key bit.
The target then stays released and the host reports `Invalid ACK 0b111`.
The six SWD-only cases still exercise the 50-word image. The milestone covers
direct SWJ selection. Dormant-state activation and multidrop are outside its scope.

The complete Verilator 5.026 pin regression passed in 158 ms of simulated
time. All eight SWD/SWJ SPI readbacks matched the expected ID or error. The
45 assembler/model/host tests and repository structure check passed. The
assembled 50-word image is byte-identical to the one at `37bdef5`. Local
Questa could not launch `vlog` (Windows error 623). Gate-level simulation
of the new sequence and physical-target interoperability remain pending.

## SWD debug-port ID read

Local Codex implemented the first SWD host program on `local/swd-host` from
the reviewed PS/2 tip `631b137`. Fetching the remote main reference failed
with a connection reset. The local base includes the verified PS/2 and JTAG
test suites. Hardware and ISA inputs match the frozen revision `a44dfb0`.

The 50-word image reads DPIDR from a single target already in SWD mode.
The shared pin regression exercises two synthetic IDs with opposite data
parity, injected WAIT and FAULT, a malformed ACK with a possible data phase,
and an inverted parity bit. Each transaction starts with line reset. The
target decodes the request independently and launches data and output enable
on rising SWCLK edges with 175 ns of modeled pin delay. The host decoder is
checked against the actual SPI readback, including FIFO command order.

Use the README's SWD instructions to load the program and service the FIFOs.
WAIT, FAULT and parity failures are surfaced to the caller. A new START
resets the line for a retry. The milestone covers a DPIDR read with the
default turnaround and overrun detection disabled. Gate-level and physical
target testing remain pending.

## PS/2 Echo gate-level and physical review

Local Codex reviewed all four uploaded archives for
`759216b22232a334da60b23c04dc9e33265b1693`, identified by
[Actions run 46066892579](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/46066892579).
ZIP integrity checks pass, archived sources match the submitted commit after
newline normalization, and every frozen-engine source hash matches.
LibreLane 3.1.0.dev4 used ihp-sg13cmos5l revision
`89d42ee6d2fd9b50b86a1aada6fee6673c3e6008`.

The functional gate-level test_engine_pins passes at 127,869,750 ns. The
submitted bench executes both PS/2 receive and Echo before signaling completion.
Echo coverage includes request-to-send inhibit, open-drain ownership, eight
command bits, odd parity, stop, electrical ACK, SPI readback of EE and a
following scan code, high ACK rejection, mid-command clock stall, an absent
first clock, a silent response stopped by the SPI host, and a successful
retry with the first keyboard clock delayed by 14 ms. Earlier UART, SPI,
I2C and JTAG checks run in the same bench.

| Corner | Setup slack | Hold slack | Slew / fanout / capacitance violations |
| --- | ---: | ---: | --- |
| Fast | +29.000325 ns | +0.107663 ns | 0 / 0 / 0 |
| Typical | +28.605048 ns | +0.284878 ns | 0 / 0 / 0 |
| Slow | +27.936758 ns | +0.603969 ns | 0 / 0 / 0 |

At the 50 ns clock period, setup and hold TNS are zero. Routing and Magic DRC,
antenna, and LVS error counts are zero, and Netgen reports a unique match.
All ten prechecks pass, with zero items in all three KLayout DRC XML files.
The flow completes with an empty error log, and its warnings match the
previously reviewed SPI baseline. There are zero critical disconnected pins.
The five disconnected pins are unused ui_in[3:7].

Routed Verilog, OASIS and the metrics CSV match the reviewed I2C baseline byte
for byte. The saved local 759216b Verilator run passed, and all recorded input
hashes still match. PS/2 receive and Echo now have local RTL and uploaded
functional gate-level evidence on the frozen hardware. Physical keyboard
interoperability remains pending.

Gate-level and precheck XML contain no embedded commit, so their attribution
follows the supplied bundle. Functional cell-model simulation and extracted
three-corner STA provide separate evidence. Top-level job transcripts and
exit codes are absent, while physical step COMMANDS and reports are present.
The waveform was preserved without additional decoding.

Reproduce from the outer checkout with
`python runs/ps2-host/runs/echo-gds-review/review.py`. Parsed results, archive
hashes and scope limits are saved beside it in reviewed-results.json.

## PS/2 receive gate-level and physical review

Local Codex reviewed the four uploaded archives for commit
`52a0d81ff6d4066cee2320bdd4970198354533e3`, identified by
[Actions run 46036387301](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/46036387301).
All ZIP integrity checks pass. Archived sources match that commit after newline
normalization, and hardware inputs match the frozen-engine manifest.
LibreLane 3.1.0.dev4 used CMOS5L PDK revision
`89d42ee6d2fd9b50b86a1aada6fee6673c3e6008`.

| Corner | Setup slack | Hold slack | Slew / fanout / capacitance violations |
| --- | ---: | ---: | --- |
| Fast | +29.000325 ns | +0.107663 ns | 0 / 0 / 0 |
| Typical | +28.605048 ns | +0.284878 ns | 0 / 0 / 0 |
| Slow | +27.936758 ns | +0.603969 ns | 0 / 0 / 0 |

At the constrained 50 ns period, setup and hold TNS are zero. Final detailed
routing DRC, Magic DRC, antenna and LVS error counts are zero. Netgen reports
a unique match. All ten prechecks pass, including CMOS5L KLayout DRC, with
zero items in all three DRC XML reports. The flow completes with an empty
error log. The warning log matches the reviewed SPI baseline. Five unused
inputs ui_in[3:7] are disconnected, with zero critical disconnected pins.

The submitted routed netlist and OASIS match the reviewed I2C baseline byte
for byte. All metrics rows match, although CSV row order differs. This is a
software protocol extension on the frozen hardware.

The gate-level test_engine_pins passes at 63,775,550 ns. The submitted bench
calls the receive test before its completion signal. It checks scan-code FIFO
readback, parity and stop rejection, clock-stall detection, and CLEAR/START
recovery alongside earlier protocols. Echo is introduced at 759216b and its
passing gate-level result is reviewed above. Physical keyboard interoperability is
pending for both programs.

Gate-level and precheck XML carry no embedded source commit, so their
association follows the uploaded bundle. The gate-level job uses functional
cell models, with corner timing supplied by extracted STA. Top-level job
transcripts and exit codes are absent. Physical step COMMANDS and reports
are present. The waveform was preserved without additional decoding.

Reproduce from the outer checkout with
`python runs/ps2-host/runs/receive-gds-review/review.py`. Archive hashes and
parsed evidence are saved beside it in reviewed-results.json.

## PS/2 host-to-keyboard Echo

Local Codex extended the PS/2 branch with a 60-word Echo image and a pin-level
keyboard peer. The SPI host configures open drain and loads the image. The
keyboard model samples the host command and parity on keyboard-generated
rising edges, supplies the electrical ACK and returns the sampled byte.
The host reads the Echo response and a following scan code through SPI.

The regression covers a released ACK bit, a mid-command clock stall, no
first clock, and a missing reply after ACK. On the final retry the keyboard
delays its first clock by 14 ms. Faulted transactions release the pins, and
CLEAR/START retries the loaded program. An idle receiver after ACK uses a
host-side reply deadline. The normal sequence and fault codes are in the
[Echo instructions](guides/examples.md#send-a-ps2-keyboard-echo).

The shared harness feeds the official RTL and gate-level jobs. Local
behavioral simulation covers the frozen engine. Gate-level replay passed
the 759216b review above. Physical keyboard testing remains pending.

## PS/2 receive milestone

Local Codex added a 28-word receive image and an independent keyboard pin
driver on local/ps2-host. The Verilator 5.026 behavioral RTL regression
loaded the assembled image over the host SPI pins. It recovered 1C F0 1C
in FIFO order, retained the earlier bytes after a parity fault, rejected
a bad stop bit, and detected a stalled keyboard clock. CLEAR and START
rearmed reception and the host read A3. The preceding SPI, UART, I2C and
JTAG regression also passed. Reversing only RXBIT order in a temporary
image caused the SPI scoreboard to report 38 instead of 1C.

The local result.json under runs/verilator-engine-rdc16flr records the
source hashes, simulator/compiler versions, commands and exit statuses.
All 45 baseline Python tests passed. The shared bench also feeds the
official RTL and gate-level jobs. Gate-level receive passed the uploaded
52a0d81 review above. Physical keyboard interoperability is pending. The Echo milestone above extends this receive-only checkpoint.

## Frozen engine for the PS/2 and SWD demonstrations

The hardware baseline is merged main at `a44dfb0`. Both protocol workspaces
start from the reviewed JTAG software at `33e73d7` so existing JTAG pin tests
are available. Local Codex owns programs, host tools and verification in the
`local/ps2-host` and `local/swd-host` worktrees.

[The freeze manifest](../config/frozen-engine.json) records the full commits,
source hashes, and reviewed submission identities. The ISA specification,
assembler and cycle model are recorded as reference versions. Source hashes
use Git blob bytes to avoid checkout-specific CRLF differences. Archived
routed Verilog and OASIS match byte for byte between the two listed runs.

From either worktree, compare hardware inputs with the frozen revision before
reporting a new program running on this hardware:

```sh
git diff --exit-code a44dfb0 -- src info.yaml .github/workflows/gds.yaml
```

First PS/2 milestone: load a keyboard receive program through SPI and verify
its pins and host readback against an independent keyboard model. First SWD
milestone: verify line turnaround and a debug-port ID read against an
independent target model. This checkpoint establishes the shared baseline
for both tests.


Updated 2026-11-23.

## JTAG gate-level and physical review

Local Codex reviewed the four supplied archives for
[Actions run 45207561284](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/45207561284).
Submission provenance identifies `e43fd6c627526a69138462fc3dcaabd901254c45`.
All archives pass ZIP integrity checks. Archived RTL, configuration, constraints,
documentation and info.yaml match that commit after newline normalization.
LibreLane 3.1.0.dev4 used ihp-sg13cmos5l revision
`89d42ee6d2fd9b50b86a1aada6fee6673c3e6008`.

| Corner | Setup slack | Hold slack | Slew / fanout / capacitance violations |
| --- | ---: | ---: | --- |
| Fast | +29.000325 ns | +0.107663 ns | 0 / 0 / 0 |
| Typical | +28.605048 ns | +0.284878 ns | 0 / 0 / 0 |
| Slow | +27.936758 ns | +0.603969 ns | 0 / 0 / 0 |

Final extracted STA agrees with submission metrics at a 50 ns clock period.
Setup and hold total negative slack are zero. Final routing and Magic DRC,
antenna and LVS error metrics are zero. Netgen reports a unique circuit
match. All ten prechecks pass and all three KLayout DRC XML files contain
zero items. Lint reports zero errors and warnings. The flow error log is
empty, and its warning log matches the previously reviewed SPI run.

The gate-level test_engine_pins passes at 55,529,000 ns. Its shared testbench
runs the 81-clock JTAG sequence after the earlier UART, SPI and I2C tests.
It verifies reset, instruction selection, 13-bit register updates, BYPASS,
FIFO stalls and STOP. The cocotb comparison checks scan data read through
host SPI. The local regression and both negative controls were also
rechecked against their saved input hashes and replies. Executable test
inputs match between local tested commit c1aa491 and the submitted commit.

The routed netlist, OASIS and metrics match the reviewed I2C artifacts byte
for byte. Standard-cell area is 261800 square micrometers and core utilization
is 21.6691%. JTAG runs through a new program and host software on the frozen
hardware implementation. Physical hardware validation remains pending.

Gate-level and precheck XML contain no embedded commit, so association follows
the supplied bundle. The gate-level job uses functional cell models.
Per-corner timing acceptance follows extracted STA. Top-level job transcripts
and exit codes are absent from the supplied ZIPs. Physical step COMMANDS,
final reports and the gate-level waveform are present.

Reproduce this review from the outer checkout with
`python runs/jtag-controller-gds/review.py`. Parsed results and archive hashes
are in `runs/jtag-controller-gds/reviewed-results.json`.
The JTAG milestone is ready for integration review. The merged-main I2C review is recorded below.

## Merged I2C baseline review

Local Codex reviewed the four supplied archives for
[Actions run 45205787143](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/45205787143).
The submission identifies merged main commit
`a44dfb0d8bd59d4eff65dcbb6729176af8b9ada4`. Archived source matches the
commit after newline normalization and all ZIP integrity checks pass.

The routed netlist, OASIS layout and metrics are byte-identical to the reviewed
I2C branch artifacts. Fast, typical and slow setup/hold slack match the I2C
table below, with zero setup/hold total negative slack and zero fanout, slew
and capacitance violations. DRC, LVS and antenna checks pass. All ten prechecks
pass and the three KLayout DRC XML files contain zero items. The gate-level
test_engine_pins passes at 47,107,000 ns. Executable test inputs match the
locally verified I2C commit 94f9c75.

This confirms the merged I2C baseline used for the JTAG demonstration.
The archive association and functional-model limitations described above also
apply here. Reproduce the review from the outer checkout with
`python runs/i2c-main-gds/review.py`. Parsed results and archive hashes are
in `runs/i2c-main-gds/reviewed-results.json`.

## JTAG on the frozen pin engine

The baseline is merged main commit `a44dfb0d8bd59d4eff65dcbb6729176af8b9ada4`.
Its RTL, constraints, physical configuration, assembler and cycle model match
the reviewed I2C design at `94f9c75`. The src tree is
`e05ebe7a249038f1658cc626f23a21c1d9dc97af`. Keep this baseline for the
program-only demonstration. The merged-main physical run passes the review below.

Local Codex implemented four-wire JTAG on `local/jtag-controller` at
`c1aa491`. The controller image occupies 14 of the 64 available words.
Host software selects the scan path, length and shifted value. See the
[host instructions and wiring](guides/examples.md#scan-a-jtag-target).

The behavioral RTL regression passed on that commit with Verilator 5.026
and GCC 14.2.0. All 26 recorded commands returned zero, all recorded input
hashes match, and simulation finished at approximately 56 ms. The TAP saw
81 clocks. From Pause-DR it reached Reset and then Idle. Both four-bit IR
captures returned 0x5. Two 13-bit scans returned 0x1357 and then 0x1791.
Eight-bit BYPASS returned 0x2C for 0x96 input, and one-bit BYPASS returned
zero. Empty TX and full RX both held TCK low. All preceding protocol
regressions and all 45 software tests passed.

Two corrupted copies of the image exercised the independent checkers.
Misrouting TMS failed the reset-sequence assertion. Sampling P0 in place
of TDO failed the host IR readback comparison. Full logs and command
records are in this worktree's ignored `runs/verilator-engine-_utcqjpj/`,
`runs/drop_tms-r161jzf0/` and `runs/sample_tms-uai63jyg/`. The next
acceptance step is the JTAG branch's official gate-level and physical review.

## I2C controller physical and gate-level review

Local Codex reviewed the four supplied ZIP archives for
[Actions run 45094314290](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/45094314290).
Submission provenance identifies `94f9c75e1e39c065f895c426707adb3c0dd7202b`.
Archived RTL, SDC, configuration, documentation and info.yaml match that commit
after newline normalization. All four archives pass integrity checks.
LibreLane 3.1.0.dev4 used ihp-sg13cmos5l revision
`89d42ee6d2fd9b50b86a1aada6fee6673c3e6008`.

| Corner | Setup slack | Hold slack | Slew / fanout / capacitance violations |
| --- | ---: | ---: | --- |
| Fast | +29.000325 ns | +0.107663 ns | 0 / 0 / 0 |
| Typical | +28.605048 ns | +0.284878 ns | 0 / 0 / 0 |
| Slow | +27.936758 ns | +0.603969 ns | 0 / 0 / 0 |

Extracted final STA and submission metrics agree at a 50 ns clock period,
with zero setup and hold total negative slack. Final routing DRC, Magic DRC,
antenna, LVS and lint error/warning metrics are zero. Netgen reports a unique
circuit match. All ten prechecks pass and all three KLayout DRC XML files
contain zero items. The routed netlist, OASIS and metrics match the reviewed
SPI artifacts byte for byte. Standard-cell area is 261800 square micrometers
and core utilization is 21.6691%.

The gate-level test_engine_pins passes at 47,107,000 ns. At this commit the
shared pin driver exercises 18 I2C scenarios across both speeds, including
write and repeated-START read, direct read, target NACKs, finite stretch,
SDA held low after ACK, stretch timeout, recovery, TX-empty and RX-full waits.
The local Verilator run in `runs/verilator-engine-hoedpw3u/` also passes,
and all recorded source input hashes match the reviewed checkout. Its measured
data-bit periods are 10,050 ns and 2,550 ns with the digital pull-up model.
The write image occupies 46 words and the read image occupies all 64 words.
The prior local software check passed 45 tests.

The I2C programs reserve P7 for output readback in addition to P2/SCL and
P3/SDA. Leave P7 unconnected on the board. The testbench models pad readback
and pull-up delay. Analog bus edges and physical pad behavior require board
validation. The gate-level job uses functional cell models, while per-corner
timing acceptance follows extracted STA. Gate-level and precheck XML contain
no embedded source commit, so their association follows the supplied bundle.
Top-level job transcripts and exit codes are absent from these ZIPs. Physical
step COMMANDS, final reports and the gate-level waveform are present.

Archive hashes, comparisons and parsed results are saved in the outer checkout
at `runs/i2c-controller-gds/reviewed-results.json`. Reproduce the review from
that checkout with `python runs/i2c-controller-gds/review.py`.
The I2C milestone is ready for integration review.

## SPI controller physical review

Local Codex reviewed the four supplied archives for
[Actions run 44982346056](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/44982346056).
Submission provenance identifies `a32bf7ec04c6d100340d254570af80cf15699368`.
Archived RTL, configuration, constraints, documentation and info.yaml match
that revision after newline normalization. Every archive passed ZIP integrity
checks. LibreLane 3.1.0.dev4 used ihp-sg13cmos5l revision
`89d42ee6d2fd9b50b86a1aada6fee6673c3e6008`.

| Corner | Setup slack | Hold slack | Slew / fanout / capacitance violations |
| --- | ---: | ---: | --- |
| Fast | +29.000325 ns | +0.107663 ns | 0 / 0 / 0 |
| Typical | +28.605048 ns | +0.284878 ns | 0 / 0 / 0 |
| Slow | +27.936758 ns | +0.603969 ns | 0 / 0 / 0 |

Final extracted STA reports and submission metrics agree. The clock period
is 50 ns, with zero setup and hold total negative slack. Final routing and
Magic DRC, antenna and LVS metrics are zero. Netgen reports that the circuits
match uniquely. All ten prechecks passed and the three KLayout DRC XML files
contain zero items. Lint reports zero errors and warnings.

The gate-level test_engine_pins passed after 22,786,350 ns. The shared bench
at the source revision includes all four SPI modes with six full-duplex
frames per mode, CS setup and hold, 500 ns SCK halves, FIFO stalls and STOP,
plus the preceding UART and pulse checks. The job uses functional cell
models. Corner timing acceptance follows extracted STA. Gate-level and
precheck XML contain no embedded commit, so their association follows the
supplied bundle. Top-level job command transcripts and exit codes were absent.
The archive preserves physical step COMMANDS and detailed reports.

The routed netlist, OASIS layout and final metrics are byte-identical to
the reviewed UART RX slew-repair artifacts. Placed standard-cell area is
261800 um² and core utilization is 21.6691%. This run exercises the additional
SPI programs on that hardware implementation.

Archive hashes, source comparisons, commands and parsed acceptance results
are in the outer checkout's ignored
`runs/spi-controller-gds/reviewed-results.json`. Reproduce the archive review
with `python runs/spi-controller-gds/review.py` from the outer checkout.
The SPI milestone is ready for integration review. I2C controller programs
and an independent target checker are next.

## SPI controller on `local/spi-controller`

Local Codex added four loadable SPI images and a peripheral pin checker at
`c535ffa`, then tightened the MISO timing check at `19904b4`. The branch
starts at the reviewed UART RX revision `47dddce`. The programs drive a
1 MHz SCK from the 20 MHz project clock and transfer one full-duplex,
MSB-first byte per CS assertion. Modes 0 and 2 use 19 words. Modes 1 and 3
use 18 words.

The shared RTL and gate-level bench loads each assembled program through
the host SPI port. At `19904b4` the local RTL run passed six distinct
transfers per mode, with all 24 replies read in order. The monitor checked
the selected sampling edge, 500 ns SCK halves, at least 500 ns of CS setup
and hold, MOSI setup, inactive clocks during FIFO stalls and STOP pin
release. It delayed target MISO and inverted it after the sampling window.
Two negative controls independently detected a late RXBIT and a shortened
SCK half-period.

Local replay used Verilator 5.026 and GCC 14.2.0 with behavioral RTL and
no PDK. `python runs/verify.py` passed all four mode markers, the UART
checks and the 29-sample pulse comparison. Verilator reported about 23 ms
of simulated time. All 25 recorded commands returned
zero. The six existing timescale and bench width warnings were present.
`python runs/verify_fifo_edges.py` passed the exact-edge FIFO checks.
All 42 software tests and the workspace structure check passed.
Manifests and logs are in this worktree's ignored directories
`runs/verilator-engine-t5b4pglg/`, `runs/verilator-fifo-edges-dxp5nr94/`
and `runs/spi-negative-controls-ajzdv0k_/`.

The RTL, physical configuration, constraints and GDS workflow match those
used for the passing UART RX layout at `8cb7eb0`. The official physical
and gate-level review is recorded above.

## UART RX slew repair on `local/uart-rx-slew`

The [repair run 44863037788](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/44863037788)
at `8cb7eb05cb305c48c688dcdc976a4ba89c104578` passes the reviewed UART RX
physical acceptance checks. Archived RTL, configuration and SDC files match
that commit after newline normalization. LibreLane 3.1.0.dev4 used
ihp-sg13cmos5l revision `89d42ee6d2fd9b50b86a1aada6fee6673c3e6008`.

| Corner | Setup slack | Hold slack | Slew / fanout / capacitance violations |
| --- | ---: | ---: | --- |
| Fast | +29.000325 ns | +0.107663 ns | 0 / 0 / 0 |
| Typical | +28.605048 ns | +0.284878 ns | 0 / 0 / 0 |
| Slow | +27.936758 ns | +0.603969 ns | 0 / 0 / 0 |

The final detailed reports and submission metrics agree on all corner counts.
Setup and hold total negative slack is zero at the 50 ns clock target.
Routing and Magic DRC, antenna and LVS metrics are zero. All ten prechecks
passed, with zero items in all three KLayout DRC XML files. The gate-level
test_engine_pins passed after 14,564,350 ns, exercising the shared UART RX,
UART TX and pulse tests. Precheck and gate-level XML have no embedded commit.
Their association follows the supplied artifact bundle.

Post-global-routing repair ran with the requested 400 µm wire length and
20% slew margin. It inserted 175 buffers in 151 long nets. OpenROAD warned
that the length limit was below its delay-optimal value of 4688 µm.
The final setup and hold reports above account for the resulting routed design.
Placed standard-cell area is 261800 µm² and utilization is 21.6691%.
All eight protocol-input synchronizer pairs remain intact. The 252 reported
downstream reset-release paths meet recovery and removal at every corner.
Worst recovery slack is +45.871578 ns and removal slack is +0.250429 ns.
Maximum tabulated macro clock-to-MISO delay is 5.821650 ns and
ena-to-OE-disable delay is 2.520360 ns, excluding wrapper, pad and board delays.

The outer checkout's ignored `runs/uart-rx-slew-gds/reviewed-results.json`
records archive hashes, provenance, source comparisons and parsed results.
The UART RX branch is ready for integration review.

### Repair diagnosis

The final DEF from RX run 44849276133 shows 685.44 µm of metal between
NOR4 output `_07127_/Y` and its single buffer load `_07128_/A`. The global
route guide already shows the detour to the left edge. The placement repair
loaded all three timing corners, but the flow skipped design repair after
global routing. The slow-corner report shows 3.382752 ns at the buffer
input against a 2.507400 ns limit.

Local Codex enabled post-global-routing design repair, set its maximum wire
length to 400 µm and its slew margin to 20%. A wire following the archived
route exceeds that threshold and is eligible for buffering. The margin gives
detailed routing and extraction headroom. The final slew checker now covers
all corners. Its previous corner pattern matched none of the reported names.

Local checks confirmed that all four settings exist in the archived LibreLane
configuration and survive the merge with the generated project settings.
All three RTL files and both SDCs match the archived RX submission.
`python scripts/workflow.py check` passed. Physical validation was completed
by the official GDS workflow recorded above. The acceptance criteria require
zero final slew and fanout violations at each corner, nonnegative setup and
hold slack, and passing antenna, DRC, LVS, precheck and gate-level tests.

## UART RX physical review

The supplied archives identify commit `a22bd464b1f2313dff87b8657b47f85f64cbb999`
and [Actions run 44849276133](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/44849276133).
Archived RTL and SDC files match that commit after newline normalization.
LibreLane 3.1.0.dev4 used ihp-sg13cmos5l at
`89d42ee6d2fd9b50b86a1aada6fee6673c3e6008`.

| Corner | Setup slack | Hold slack | Fanout violations | Slew violations |
| --- | ---: | ---: | ---: | ---: |
| Fast | +29.003814 ns | +0.107079 ns | 0 | 0 |
| Typical | +28.610882 ns | +0.283972 ns | 0 | 0 |
| Slow | +27.945941 ns | +0.602444 ns | 0 | 2 |

Timing uses the 50 ns target and original sign-off constraints. Total negative
setup and hold slack is zero. Final routing and Magic DRC, antenna and LVS
mismatch metrics are zero. All ten prechecks passed, with zero items in the
three KLayout DRC reports. The gate-level XML records test_engine_pins passing
after 14,564,350 ns, covering the shared RX/TX/pulse bench from this commit.
The gate-level and precheck archives have no embedded commit ID. Their
association with the GDS run follows the supplied artifact bundle.

Physical closure remains open for the two slow-corner slew entries.
`_07127_/Y` (sg13cmos5l_nor4_1) drives `_07128_/A`
(sg13cmos5l_buf_4) on `_02409_`. Both share a 2.507400 ns limit.
Reported slews are 3.382252 ns and 3.382752 ns respectively, with
slacks -0.874852 ns and -0.875352 ns. The driver has one load and
0.130758 pF reported capacitance. This path still meets setup timing.
The flow log reports the offending corner and then prints
"No max slew violations found". The final metrics and detailed checks agree
on two violations. Repair this route or its driver and repeat the official
flow with zero slew violations required across all corners.

The routed netlist retains all eight protocol-input synchronizer pairs.
Each first-stage Q reaches only its matching second-stage D, including any
inserted buffers or hold-delay cells. The reset release stage has 252 reported
downstream recovery and removal endpoints at every corner. Worst recovery
slack is +45.684490 ns, worst removal slack +0.237778 ns.
Maximum tabulated clock-to-MISO delay is 6.117070 ns. Maximum tabulated
ena-to-OE-disable delay is 2.518820 ns. These are macro-boundary values over
the generated load tables, excluding external pads, mux and board.

Full artifacts, archive SHA-256 values and parsed results are in the outer
checkout's ignored `runs/uart-rx-gds/` directory and
`reviewed-results.json`. Local Codex reviewed these results and recorded
the open slew repair. A new physical repair run remains pending.

## UART RX on `local/uart-rx`

Local Codex added synchronized protocol inputs, the 13-word receive program
and the four-byte RX FIFO on top of FIFO TX commit `04cfa13`. The pin bench
loaded the program over SPI, drove P2 as an independent 8N1 transmitter,
and read back consecutive bytes 96, 00, FF and 53 (hex). A fifth frame
faulted and preserved those four bytes. A bad stop bit faulted while an
earlier byte remained readable. After CLEAR and START, byte A9 was received.
The test also rejected a 2 us start pulse. Bit intervals exercised were
8571, 8681 and 8801 ns at the 20 MHz system clock.

The behavioral RTL and pin bench are at `91c7194`. The direct FIFO bench
at `ca3b848` passed with simultaneous reads and writes on empty and full
queues. The first run of the extended direct bench issued CLEAR before the
preceding TX test had halted. The corrected bench retires HALT first.
The local replays used Verilator 5.026, GCC 14.2.0 and no PDK. The completed
pin run resumed the interrupted compilation with `python runs/resume.py`.
Its manifest and logs are under `runs/verilator-engine-ezq06z5p/`. The
simulator printed UART RX PIN CHECKS PASSED and ENGINE PIN CHECKS PASSED.
The UART TX scoreboards and 29-sample pulse comparison passed. The edge
replay (`python runs/verify_fifo_edges.py`) printed FIFO EDGE CHECKS PASSED.
Its manifest is under `runs/verilator-fifo-edges-ljh7thpc/`. Both runners
returned zero. All 42 software tests, the infrastructure check and design
lint with the existing filename warning suppressed passed.

Next, run the official GDS and gate-level jobs on this branch. Recheck fanout,
setup and hold across corners, including the new protocol input synchronizers.

## FIFO-fed UART TX on `local/uart-fifo`

Local Codex implemented a four-byte TX FIFO, WRITE_TX, GET_TX and JMP, plus
the streaming program and pin tests at `dd5f49a`. The exact-edge arbitration
test and its RTL CI step are at `93e2edb`. WRITE_TX accepts writes before
START or during execution, and uo[4] advertises free space. A full write
returns status 5. The pin bench loaded the 13-word program and decoded
96, 00, FF, 53, A9 and 3C (hex) at nominal 115200 baud, 8N1. The first
five frames began 1740 clocks apart. The sixth began after FIFO starvation
and a live refill. All 15,561 samples matched the expected transmission,
idle hold and pin release. The fixed-byte UART test and the 29-sample pulse
comparison also passed.

Local behavioral replays used Verilator 5.026, MSYS2 GCC 14.2.0 and no PDK.
`python runs/verify.py` at `dd5f49a` and `python runs/verify_fifo_edges.py`
at `93e2edb` both returned zero. All recorded command exit codes were zero,
and each bench printed its pass marker. The edge test checks forwarding on
the final GET_TX timeout edge, a write arriving one edge too late, and
concurrent pushes and pops with a full or partially filled queue.
Local command manifests, logs and traces are in the ignored directories
`runs/verilator-engine-nk41t29h/` and `runs/verilator-fifo-edges-k_8zdlk7/`.
The 42 software tests and infrastructure check passed. Standalone design
lint reported zero warnings with `-Wall -Wno-DECLFILENAME`. The shared
pin bench elaboration retained three timescale and three width warnings.

The physical-flow owner should run the official Tiny Tapeout GDS, gate-level
pin regression, precheck and per-corner fanout and timing checks on the FIFO
branch. Routed results and extracted host timing numbers below describe the
prior `6c0b456` layout. Repeat path extraction on the FIFO layout.

## UART fanout repair on `local/uart-fanout`

The combined branch uses UART RTL from `525643a` and clock-tree settings
from `5c4970c`. The UART build had 132 violations at each of three corners:
127 clock leaves, the root clock buffer and four signal buffers. The worst
clock leaf drove 17 loads against a limit of eight. Four antenna diodes on
the UART signal net `_02092_` contributed to its ten loads.

Clock tree synthesis requests four sinks per cluster and 80 um buffer
spacing. The implementation signal-fanout target is four, leaving room for
up to four more loads against the observed eight-load limit. Sign-off uses
the original flow constraints. New placement and routing can change the
diode count.

The [combined GDS run](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/44681569474)
at `6c0b456` reported zero fanout violations across the three corners,
worst setup slack +27.515 ns and worst hold slack +0.106 ns at 20 MHz.
DRC, antenna, LVS, Tiny Tapeout precheck and the UART gate-level test passed.
Local Codex traced the routed SPI synchronizers, reset distribution and
output masking in the [CDC and reset review](CDC_REVIEW.md).

## UART TX milestone on `local/uart-tx`

Base commit `2503f78`; tested RTL and bench commit `709eecf`. Local Codex
integrated the existing 13-word UART example, implemented LOAD_TX, TXBIT,
LOOP and DJNZ and verified pin behavior. Server retains physical-flow ownership.

The host loaded the example over SPI. At 20 MHz the simulated TX pin P1 was
enabled high on edge 2, fell for start on edge 176 and was released on edge
1916 after one full stop bit. Sampling at the nominal 115200-baud centers
decoded 0x96 LSB first. Every driven bit lasted 174 clocks (8.70 us).
The shared checker validates every sample of driven idle, start, data and
stop, plus output enables, RUNNING and FAULT. The pulse and host regression
also passed with all 29 reference samples matching.

Local command: `python runs/verify.py` in this checkout. Verilator 5.026,
MSYS2 GCC 14.2.0, behavioral RTL, no PDK. Elaboration, compilation, linking
and simulation returned zero. The bench printed ENGINE PIN CHECKS PASSED.
Commands, exit codes, hashes, CSVs and transcripts are in the ignored
`runs/verilator-engine-7ir2j2zu/`. Additional runs verified MSB-first shifting
and confirmed detection of an incorrect byte and shortened data bits. All 42
software tests passed. A separate RTL-only `--lint-only -Wall` run exited 1
on the existing top-module filename warning (DECLFILENAME). See
`runs/uart-rtl-lint/`. On the original physical settings, the [UART GDS run](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/44630829222) passed the gate-level test, timing, DRC, LVS and precheck with the fanout violations listed above.

## Fanout repair on `local/fanout-repair`

Local Codex owns this configuration change and baseline report review. Server
Codex owns the physical rerun. The baseline is the official
[run 44603796511](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/44603796511)
at `2503f7867acc23bd2d3b4dd65663ba0e3b42c86b`, after the reset edit.
LibreLane 3.1.0.dev4 used ihp-sg13cmos5l at
`89d42ee6d2fd9b50b86a1aada6fee6673c3e6008`. The archived final metrics
show zero lint warnings, setup slack +28.208 ns and hold slack +0.108 ns.
The archives preserve per-step commands. Top-level job exit codes were absent.

All three post-route corners list the same 128 pins in
`55-openroad-stapostpnr/<corner>/checks.rpt`. Each has a limit of eight.
The root clock buffer drives 16 branches and 124 leaf clock buffers drive
11 to 16 loads each. In the final netlist, `fanout498/X` drives eight logic
loads and three antenna diodes. Both `fanout228/X` and `fanout248/X` drive
eight logic loads and one antenna diode.

The candidate configuration requests four sinks per CTS cluster and 80 um
clock-buffer spacing to encourage intermediate branches. P&R uses a fanout
target of five so repair can leave room for the three additional diode loads
seen in the baseline. Both SDC files source the flow's base constraints.
Sign-off uses the original fanout limits. The [minimal-engine rerun](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/44629495353) reported zero fanout violations at every corner. Check the resolved configuration, actual CTS command, and
final per-corner `checks.rpt` **and** fanout metric. Acceptance requires zero
fanout violations in each corner, nonnegative setup and hold slack at 50 ns,
and passing DRC, antenna, LVS, precheck and gate-level tests. The separate
CDC/reset constraints review is recorded above for the combined layout.

The repository's standalone pin bench passed on the exact baseline RTL using
Verilator 5.026 and MSYS2 GCC 14.2.0 (behavioral simulation, no PDK).
Questa and ModelSim both stopped at launch with Windows error 623.
The local replay command was `python runs/fanout-rtl-check.py` in the parent
checkout. `runs/verilator-engine-8s05nu2p/result.json` there records the commit,
source hashes, tool versions, commands and exit codes. Elaboration, compilation
and simulation returned zero. Elaboration reported three module timescale and
three bench width warnings. Simulation printed `ENGINE PIN CHECKS PASSED`,
and the model comparison matched all 29 rows. P0 rose on edge 3, fell on 23
and was released on 28. All 42 software tests and the infrastructure check
also passed.

## Earlier minimal engine status

- Official template imported at 4b1204ab387b5ab94db1d57067051d8d89a2f83c.
- The official flow now targets tt_um_davis_lester_protocol_emulator. The
  original adder is preserved in src/project.v and in the c9e002c baseline.
- info.yaml targets 20 MHz; src/config.json uses a matching 50 ns period.
- Assembler and Python cycle-level model implement all 16 ISA instructions, with
  atomic loading/control, four-byte FIFOs, synchronized protocol inputs and pin safety.
- Timed-pulse example runs in the model: P0 high at edge 3, low at 23, released
  at 28; 20 cycles high = 1 us at an assumed 20 MHz. No actual clock is measured.
- Minimal engine RTL passed its SPI/pulse simulation in Questa. The first
  physical run at 8eaae90 passed the checks recorded below.
- Software-task source commit: c9e002ce6db3d3e4f6e151e9f619cdad7af516ba.

## Ownership

- Local: specification, cycle model, assembler/host tooling, documentation and review.
- Local/minimal-engine: RTL, host parser, pin verification and local Questa
  execution. The owner ran Questa from PowerShell and Codex reviewed the logs.
- Server: EDA inventory, synthesis and Cadence/custom macro execution.

## Engine simulation, 2026-11-19

Follow-up lint review removed the synchronous rst_n check from the program-memory
write enable. The asynchronously reset loading/count state already rejects
WRITE_WORD while reset is held. This addresses the reported SYNCASYNCNET cause.
The earlier passing simulation below predates this edit. The new local attempt
in runs/questa-engine-_6aotr9g/ was blocked by Windows error 623. Re-run Questa
and the GitHub linter on the updated source before accepting the fix.

- Base commit fa9859ffc9d537af55e3f009a3585added1f1d59 plus working-tree RTL
  on local/minimal-engine. Run manifest records SHA-256 for each source, bench,
  program, assembler, model and runner. Hashes matched the reviewed checkout.
- Command: `python scripts/questa_engine.py --bin "C:\intelFPGA\23.1std\questa_fse\win64"`.
  Questa Intel Starter FPGA Edition 2023.3, behavioral RTL, no PDK used.
  Version queries, vlib, vlog and vsim each returned 0. Compilation reported
  zero errors and warnings. Simulation printed ENGINE PIN CHECKS PASSED at 7532 us.
- The host loaded the assembled seven-word image over mode-0 SPI. At acceptance
  RUNNING went high. All 29 samples (acceptance through HALT) matched the Python
  model for OUT, OE, RUNNING and FAULT. P0 was enabled low on edge 2, high on
  edge 3, low on edge 23, then released with RUNNING low on edge 28.
- Assertions covered malformed and aborted requests, short and excess loads,
  protected writes while running, STOP, sticky faults, CLEAR, deselection,
  open drain and past-end fetch at address 64. The remaining twelve opcodes
  and the byte FIFOs are future work.
- Full logs, per-command exit codes, manifest and observed CSV:
  `runs/questa-engine-3bzq6mpy/` (ignored). The local Codex process launch
  failed with Windows error 623 in a separate attempt.

## Minimal engine physical results, 2026-11-19

The owner supplied four archives in `runs/minimal-engine-before-lint-fix/`.
Submission and GDS provenance identify commit
8eaae90b08829eec3e719fa984109384eaa95a9a and
[run 44587959919](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/44587959919).
Archived engine RTL matches that commit after newline normalization.

| Measurement or check | Inspected result |
| --- | --- |
| Flow / PDK | LibreLane 3.1.0.dev4, ihp-sg13cmos5l, revision 89d42ee6d2fd9b50b86a1aada6fee6673c3e6008 |
| GDS | flow.log ends with Flow complete; final layout present |
| Footprint | 1724.16 x 710.64 um, about 1.22526 mm^2 |
| Synthesis | 7474 cells, 159767.2944 um^2 |
| Placed standard cells | 10146 cells, 199513 um^2, 16.5136% core utilization |
| Sequential cells | 1715 cells, including the register-based instruction memory |
| Magic DRC / routing DRC | Zero final violations |
| LVS | Circuits match uniquely; zero mismatch metrics |
| Precheck | Ten testcases passed; all three KLayout DRC XML reports have zero items |
| Gate-level test | test_engine_pins passed, 7532000 ns simulated |
| Timing target | 50 ns (20 MHz), fast/typical/slow corners |
| Setup / hold | Worst setup slack +28.0207936 ns, hold +0.1068759 ns; TNS zero |
| Register-to-register setup | Worst slack +36.098003 ns |
| Fanout | 136 reported maximum-fanout violations, open for review |
| Lint | Zero errors, one SYNCASYNCNET warning in this source revision |

Precheck and gate-level XML contain no commit ID. Their run association relies
on the owner-supplied bundle. The gate-level result uses the pin tests and pulse
scoreboard. A separate RTL test artifact was absent. Raw GitHub job exit statuses
and top-level invocation logs were absent. Per-step COMMANDS files, reports and
the final SDC remain in GDS_logs (1).zip. Parsed metrics and archive SHA-256
hashes are saved in `reviewed-results.json` beside the archives.

Timing uses generic fallback SDC, including 10 ns clock-relative input/output
delays for asynchronous host/reset inputs. Complete the CDC/reset constraint
review and investigate the fanout violations before accepting physical closure.
The flow uses Magic DRC, and the separate precheck performs KLayout CMOS5L DRC.
XOR and EQY were skipped. The usual LEF58 enclosure and missing IR source-location
warnings remain. The current reset lint fix postdates these results and needs
fresh simulation/lint/physical verification.

## Template reference

The [reviewed Actions run](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/44566481686)
at c9e002ce6db3d3e4f6e151e9f619cdad7af516ba contains the original adder RTL
with the 50 ns constraint. GDS completed, Magic DRC had zero errors, Netgen
matched uniquely, all ten prechecks passed, and the supplied gate-level test
passed. The 8x4 LEF is 1724.16 x 710.64 um. The adder used 821.923 um^2 of
placed standard cells. LibreLane 3.1.0.dev4 used ihp-sg13cmos5l at
89d42ee6d2fd9b50b86a1aada6fee6673c3e6008. See the reviewed archives and
report under `runs/template-baseline/`. The separate adder RTL job is unverified.

## Next tasks

1. Confirm host reset/select sequencing and the external MISO and pin-disable
   timing budgets before changing the asynchronous interface constraints.
2. Integrate the reviewed SPI controller branch. Continue with I2C controller
   programs and an independent target checker.
3. Server: synthesize the complete register-memory baseline early and report area
   and timing before increasing memory or adding a custom macro.

## Environment evidence

Python 3.12.7 and Git are available. The local Questa run above exercised its
compiler, simulator and license. Make and Icarus were absent from the local
PATH during review. ECE server inventory is pending.
Record host/compute policy, tool versions, license checks, exact CMOS5L setup,
flow dependencies and backup location after discovery. Never paste credentials.

## AI contribution

At the owner's request, AI assistance drafted the initial architecture, project
metadata/pinout and documentation, then implemented the Python assembler/model,
pulse example and software functional tests. For the first RTL milestone Codex
implemented the SPI loader, pulse engine, Questa runner and pin-level checks.

## Software baseline validation (before RTL)

- `python scripts/workflow.py test-model`: 42 tests passed under Python 3.12.7.
- `python scripts/workflow.py demo`: model halts at cycle 28, releases pins and
  emits the pulse hex image, CSV trace and VCD waveform under ignored runs/.
- `python scripts/workflow.py check`: starter structure/provenance check passed.
- `git diff --check`: passed. Example RTL, metadata, physical
  configuration and official template test/GDS workflows are not modified.
- These are software functional/infrastructure checks, not RTL or EDA verification.

## Task handoff format

- Task and owner:
- Branch and source commit:
- Changed interfaces/files:
- Commands and observed results:
- Acceptance criteria:
- Blockers and next action:

## KV260 combined UART and SWD fixture

Local Codex extended the FPGA test fixture and Arm demo on local/kv260-swd from the UART board checkpoint 2827e5d. The ASIC RTL and protocol images are unchanged. The FPGA-side response controls exercise an internal single-drop target on the engine pins.

Verilator 5.026 elaborated kv260_uart with kv260_swd_peer and all three production RTL files. Native g++ built demo.cpp and sim_main.cpp against the generated model. Execution returned 0, with all four UART vectors, five SWD outcomes (1/2/3/1/1 attempts), two matching DPIDR reads, and the final UART A6 echo. Python unittest discovery in verification passed 52 tests. The workflow.py check infrastructure check passed. The build package uses the same demo.cpp on Linux. Vivado implementation, board timing, and KV260 execution of the combined fixture remain pending on UF. Job 1796 covered the earlier UART fixture.

## KV260 job 1798 hardware checkpoint

Source revision 1965dc1277305567da38e1f4b6fef2bd176a3bee.
All 48 build payload files verified against collection.json. The executable and bitstream match the downloaded headnode SHA-256 values.

Vivado build exit status 0. Routed setup slack +44.957 ns, hold slack +0.002 ns, pulse-width slack +2.000 ns. Setup, hold, and pulse-width failing endpoint counts are zero. The 2 ps hold margin is small.

The user-supplied job 1798 transcript records successful FPGA programming on kv260-01, measured clock 19.986 MHz, four UART vectors, SWD OK and WAIT-then-OK with DPIDR 0x2BA01477, persistent WAIT capped at three attempts, FAULT and bad parity handled after one attempt, and final UART A6 echo.

The archive includes executable, FPGA .bin and .bit files, build logs, timing and utilization reports, and original build hashes. Source package is included separately. The submitted hashes were collected after the run. Association with job 1798 relies on the supplied transcript and transfer history. The target peer resides inside the FPGA. External pin and target testing remain open.

Saved under ignored runs/hardware-checkpoint-1798 with source archive and manifest.json.

## Four-byte host FIFO bursts

Local Codex implemented WRITE_TX_BURST (0x0A) and READ_RX_BURST (0x0B)
on local/fifo-burst from 43eac29. Both use one to four bytes. Requests commit
on their final byte with pre-edge capacity checks. Same-edge engine arbitration,
interrupted reads, and compatibility are specified in ARCHITECTURE.md.
STATUS still reports ISA version 1. The host model accepts byte completion
events and advances the engine each system clock. The Arm demo verifies the
hardware through the same SPI bit driver used for UART and SWD.

Local verification runs are under runs/burst-verify. The Python regression
command is python -m unittest discover -s verification. The Verilator 5.026
test/fifo_edges.v check drives the core on exact acceptance edges. The
kv260_uart simulation builds fpga/kv260/demo.cpp and sim_main.cpp against the
production RTL and checks for PASS KV260 FIFO bursts and PASS KV260 UART/SWD/UART.

Generic Yosys 0.62 synthesis compared 43eac29 with the burst RTL using the same
flatten, memory_map and techmap passes. Excluding two scope metadata entries,
the generic cell counts were 5,386 and 5,899 (+9.5 percent). The count includes
mapped flop memory and is a structural proxy. CMOS5L area, timing and GDS
checks require the pinned flow. The KV260 build and board test require the ECE
environment. SSH from this workspace was denied.

## KV260 job 1800

The user supplied the passing job 1800 transcript from kv260-03 after building
the 19e9851 burst source package. FPGA Manager reported operating and the demo
measured 20.022 MHz. FIFO burst checks, four UART patterns, all five SWD
outcomes and the final A6 UART echo passed. The transcript is saved under
runs/hardware-checkpoint-1800/job-1800.txt. Executable and bitstream hashes and
Vivado reports remain pending collection, so build identity relies on the
reported transfer sequence. ASIC physical qualification remains pending.

## Verified job 1800 build evidence

The downloaded build archive reports source 19e9851 and build exit 0.
Both binary hashes verify against its SHA256SUMS and match the downloaded
headnode hashes. Executable SHA-256 is
b088131f8929e30f4ac5556e92bba38094397656a6fa89c91c9982c8060370f0.
Bitstream SHA-256 is
dc3504760ba2a226fd7d6110d46fb6e9de765ee48bb4025a74ce866bccd6e80f.
Vivado reports setup slack +44.197 ns, hold +0.015 ns and pulse width
+2.000 ns, with zero failing endpoints and zero TNS for all three.
Archive payload hashes are saved beside the job transcript.
Headnode hashes were collected after execution. Association with job 1800
uses the supplied transcript and transfer history. ASIC GDS review remains pending.

## USB and Ethernet architecture review

The protocol review started from 4eebc99 on local/usb-ethernet-review.
The first targets are a low-speed USB HID device with an external transceiver
and a 10 Mb/s raw Ethernet MAC with an external RMII PHY. The review budgets
timing, pins and packet storage and defines the next model and FPGA checks.
See [USB_ETHERNET_REVIEW.md](USB_ETHERNET_REVIEW.md).

## 24 MHz low-speed USB model

Local Codex implemented the digital model on local/usb-low-speed-model from
8bc48e1. The input is the decoded transceiver line state with a two-clock
receive delay. J/K transitions align a mid-bit sample. The receiver checks
SYNC, PID complements, stuffing, packet length, EOP and streaming CRC5 or
CRC16. It holds malformed packets in discard state until EOP or reset.
Endpoint state covers EP0 SETUP and OUT, and one prepared IN packet each on
EP0 and EP1. IN retains its data and toggle until valid ACK. Duplicate OUT
gets ACK without committing a second copy. Full OUT and empty IN return NAK.

The independent stimulus in verification/test_usb_low_speed.py checks wire
symbols and retries. Sixteen fractional clock phases at five host bit-period
offsets from -1.5% to +1.5%, with deterministic jitter of half a clock in
either direction, produced 160 passing ACK/NAK responses. With the modeled
two-clock receive delay and a four-bit response timer, the observed
EOP-to-first-drive interval was 66.000 to 66.992 clocks (2.750 to 2.791 us).
The sweep measures modeled pad time under those assumptions. The model
prepares transmit symbols when an IN slot is queued, so launch does not
require encoding an entire packet at EOP.

Run python -m unittest verification.test_usb_low_speed for the focused
checks or python -m unittest discover -s verification for the full suite.
All 66 tests passed. Model coverage is for direct-link digital transactions
with a nominal EOP acceptance range of 16 to 40 sampled clocks and a
72-clock reset detector. Host enumeration, full control policy, hub and
analog timing, hardware resource cost and measured pad timing remain open.
Protocol basis is USB 2.0 sections 7.1.8, 7.1.9, 7.1.13, 7.1.18 and Chapter 8.

## Reconstructed standalone USB RTL

Local Codex recovered the prototype on `local/usb-low-speed-rtl` from
`35a7d88` after the original Linux bundle became unavailable. The new commit
contains the standalone receiver, transmitter, endpoint controller, and RTL
replay. See [the interface and replay instructions](../experiments/usb_low_speed/README.md).

Verilator 5.026 lint passed with `-Wall`. The RTL replay passed 93 cases,
183 replies and 360,544 vectors using GCC 14.2.0 on Windows. The full Python
suite passed all 66 tests. The recovered version requires its own CMOS5L
area and timing measurements. FPGA validation, transceiver integration and
host enumeration remain open.

## USB HID enumeration model

Local Codex implemented the HID control policy on `local/usb-hid-control`
from `48f576b`. The simulated host enumerated a vendor-defined device and
read eight-byte reports on interrupt IN endpoint 1. Five directed
wire tests cover descriptors and packet boundaries, SET_ADDRESS status
ACK, replacement SETUP, STALL and endpoint halt recovery, lost ACK retries,
idle repeats and bus reset. The full Python suite passed all 71 tests.
Regenerating the original standalone RTL replay produced the same vector
file by SHA-256. The next physical milestone is to connect the controller
to a packet-engine adapter and verify enumeration on an FPGA with a USB
transceiver. See [HID enumeration model](../experiments/usb_low_speed/README.md#hid-enumeration-model).

## USB HID packet-engine RTL adapter

Local Codex added the adapter on `local/usb-hid-rtl` from `f5dbbb8`. The
HID policy waits for an explicit IN ACK event before advancing a transfer
or applying SET_ADDRESS. The RTL handles EP0 STALL, status OUT and SETUP
recovery, plus EP1 enable, halt and toggle reset.

Verilator 5.026 lint passed in both modes. The live HID simulation with
GCC 14.2.0 and Python passed all five host tests at the decoded transceiver
boundary. Tests cover descriptor reads, report polling and retries, early
and malformed status OUT, endpoint halt while a report awaits ACK, and bus
reset. The original RTL replay passed 93 cases and 183 replies over 360,544
vectors. All 71 Python tests passed.

Run logs are under ignored `runs/hid-rtl-verify/`. The adapter is standalone.
FPGA implementation of the policy, transceiver hookup, timing and physical
enumeration remain open. See [the adapter contract and simulation commands](../experiments/usb_low_speed/README.md#rtl-adapter).

## KV260 internal USB HID experiment

The `usb` FPGA build profile extends `46ca4e2`. A 24 MHz clock drives both
the scripted low-speed USB host and the device under test. The board-side
HID controller responds to decoded SETUP and endpoint events. The host ROM
supplies timed traffic and the expected device output for five scenarios.
The Arm application starts the replay and reads the monitor through AXI GPIO.

All 71 Python tests passed. Verilator 5.026 simulated the final synchronous
ROM, device RTL and C++ board control program. Fault injection triggered at
ROM word 113. The clean replay passed through the final word, 10744. These
results cover digital line behavior on a common clock. Scheduler job 1809
reproduced both results on kv260-12 at 23.999 MHz. The archived executable
and bitstream matched the build manifest and subsequently collected headnode
hashes. Vivado 2025.2.1 reported +34.141 ns setup and +0.005 ns hold slack.
The fixture exercises the digital link inside the FPGA. External USB
interoperability remains pending.
See the [KV260 build and submission instructions](../fpga/kv260/README.md).

## ASIC USB integration

Local Codex owns `local/usb-asic` in the isolated USB ASIC worktree. The
source list now includes the USB device modules used by the FPGA fixture.
The Tiny Tapeout top selects its mode using `ui[3]` sampled during reset.
USB mode runs at 24 MHz and exposes digital pins for an external low-speed
transceiver. Host SPI publishes eight-byte HID reports with a stage and
commit pair. See [the pinout and host commands](info.md#low-speed-usb-hid-mode).

The earlier GDS at `48f576b` passed for the configured protocol engine. Its
source list excludes USB. The new branch sets the flow clock period to 41.666 ns.
Generic Yosys 0.62 synthesis, with memories mapped and design checks enabled,
reported 10,713 primitive cells versus 5,899 for the baseline. This comparison
excludes hierarchy markers and uses the generic technology map. CMOS5L mapped
area, routed timing and physical checks for USB remain pending.

Verilator 5.026 ran the USB portion of the shared pin testbench through all
five HID scenarios and 10,745 trace words. The test exercised host SPI
status checks and report updates, USB enumeration, report retries, and pin
release at reset and deselection. The same test is part of the official RTL
and gate-level harness. The KV260 UART/SWD control application also passed
its FIFO burst, UART loopback and SWD cases against the integrated RTL in
Verilator with the USB strap low. All 71 Python tests passed. The USB pin
test covers the digital transceiver interface. USB electrical testing remains
pending.

## USB fast-corner hold repair

The failed GDS archive for Actions run 46541942134 records one fast-corner
hold violation at -0.013946 ns. Register _24416_ launches and captures the
USB transmit line_out[0] feedback path. Data arrival is 0.821954 ns and
required time is 0.835900 ns. Typical and slow hold slacks are +0.102067 ns
and +0.310303 ns. Setup slack is positive at all three corners.

The post-CTS hold repair target is increased from 0.1 ns to 0.2 ns to
reserve additional delay before detailed routing. The infrastructure check
passed. Routed timing closure for this change requires a new pinned GDS run.

The subsequent run 46555050702 at e5973aa passed review. All eight archived
RTL sources and config.json match this checkout. Fast, typical and slow
setup/hold slack in ns is +24.0308/+0.1977, +23.6501/+0.4224 and
+23.0074/+0.8203 respectively. Maximum fanout, capacitance and slew
violations are zero at all three nominal-RC device corners. Routing DRC,
Magic DRC, LVS, antenna, power-grid and critical disconnected-pin checks
report zero violations. Tiny Tapeout precheck and the gate-level pin test
passed. The flow is LibreLane 3.1.0.dev4 with pinned CMOS5L revision 89d42ee6.
Standard-cell area is 429,913 square micrometers and core utilization is
35.5837 percent. The small tx_fifo maps to registers in synthesis. USB
electrical behavior and external PC interoperability remain unverified.

## ASIC USB timing verification and host helper

Local Codex owns `local/usb-asic-verification` based on the ASIC GDS commit
`12e603c`. The new Verilator harness drives the integrated ASIC top using
host edges scheduled between ASIC clock edges. All 80 combinations of five
host bit periods and 16 phases passed the device descriptor, address,
configuration and interrupt report exchanges, including the reply window
and bus release checks. All 16 reset cases recovered after an unacknowledged
SET_ADDRESS. The seven malformed SETUP cases produced no reply and accepted
the following valid request. These are digital RTL results.

The Python helper uses the shared SPI framing code to stage and commit
an eight-byte report. The pin sweep uses this helper with a simulated SPI
link. All 75 Python tests passed, including response errors and retry.
See the [host helper](../tools/README.md#usb-hid-reports) and
[ASIC pin timing harness](../experiments/usb_low_speed/README.md#asic-pin-timing).

## Ethernet RMII reference model

Local Codex owns `local/ethernet-rmii-model` based on the USB review
branch. The model advances on individual 50 MHz reference-clock ticks
and uses separate transmit and receive packet slots for 64 to 128-byte
frames including FCS. It pads short TX frames, emits preamble and SFD,
computes Ethernet CRC-32, holds each dibit for ten ticks and enforces the
480-tick transmit gap. The receiver uses synchronous RX_DV and publishes
frames after validating the end boundary, length and FCS.

Eight Ethernet tests passed using independent PHY traces and CRC checks.
They cover all ten receive start offsets at minimum and maximum frame
lengths, malformed frames and recovery, buffer occupancy, reset, and
overlapping TX and RX. The full Python regression passed all 83 tests.
See [the model contract](../experiments/ethernet_rmii/README.md).

## Standalone 10 Mb/s Ethernet RTL

Local Codex implemented and verified the full-duplex RMII MAC on
`local/ethernet-rmii-rtl`. It runs on a single 50 MHz reference clock
with synchronous RX_DV, separate byte-wide packet slots and streaming
CRC-32. The ASIC source list and existing protocol modes are unchanged.

Verilator 5.026 reported no lint warnings. The RTL matched the Python
reference on all 203,923 replayed clocks, including concurrent traffic,
registered slot readback, the 480-tick gap, all ten RX alignments at both
frame limits, and each drop code. All 83 Python regression tests passed.

Yosys 0.62 generic synthesis passed its structural check with 5,974
cells and 2,183 flip-flops, including 2,016 packet-storage bits. A
standalone mapping estimate using the pinned CMOS5L typical Liberty at
89d42ee6 totals 181,128 square micrometers from 2,183 mapped flops and
4,743 ABC-mapped combinational cells. YoWASP emitted the ABC BLIF and
stopped before reintegrating it, so the estimate comes from the counted
cells and their Liberty areas. A Yosys SAT proof verified that the ABC
output matches the extracted pre-map logic for all defined inputs. The
estimate excludes placement, clock-tree,
routing, tie and physical cells.

The next integration experiment needs a pin assignment and an SPI
packet-slot bridge, followed by a 20 ns timing run with RMII I/O
constraints and the retained protocol modes. Physical timing and external
PHY interoperability remain open.
See [the standalone RTL contract and replay](../experiments/ethernet_rmii/README.md#standalone-rtl).

## ASIC RMII integration and 50 MHz feasibility

Local Codex integrated the reviewed standalone MAC on
`local/ethernet-rmii-integration`. The experimental ASIC selects engine,
USB, or RMII while reset is asserted. The shared SPI target supplies
staged TX writes of one to four bytes, explicit commit and abort, and
validated RX read, seek, and release. The RMII pins follow the
architecture review, including the PHY's synchronous RX_DV.

The direct Verilator 5.026 top-level regression passed SPI staging,
commit, readback and release, overlapping TX and RX, and FCS rejection.
It also checked USB mode priority and the engine's SPI status after
returning to engine mode. All 83 Python tests passed. The 50 MHz RMII
scenario in the shared pin harness passed separately, including all TX
append sizes, partial-CS rejection, RX drop reporting and recovery, and
pin release during deselection.

Yosys 0.62 mapped both full tops against the same verified typical
CMOS5L Liberty from revision 89d42ee6. Both mapped netlists independently
passed the structural checks. The mapped integration also passed the
direct pin regression using functional models generated from the same Liberty.

| Build | Mapped cells | Cell area in square micrometers |
| --- | ---: | ---: |
| USB and engine baseline | 11,720 | 233,861.3802 |
| USB, engine and RMII | 19,190 | 421,598.4444 |
| Increase | 7,470 | 187,737.0642 |

The 20 ns feasibility configuration keeps the 8×4 allocation and times
the combined top. Both PNR and sign-off SDC use the four RX and three TX
port delays for a common-clock DP83848I-class PHY. Tcl smoke checks
verified the script and port arguments. The extra 0.5 ns per bound is a
provisional external path budget. Linux PNR was unavailable to this
Windows session, so routed timing, congestion, fanout, DRC and
precheck remain pending. Run the official GDS action on this branch and
inspect separate RMII RX and TX setup and hold paths at each corner.
See [RMII mode and timing](../experiments/ethernet_rmii/README.md#integrated-asic-mode).

## RMII first routed timing repair

The uploaded GDS_logs.zip completed routing, Magic DRC, LVS and antenna
checks. All three corners reported zero slew, capacitance and fanout
violations. Slow setup was -1.506965 ns from RX_DV into MAC decode and
storage. Fast hold failed on three output ports, worst -0.082879 ns.
Routed standard-cell area was 764078 square micrometers, utilization 63.24%.

The repair captures all four synchronous PHY inputs together before the
MAC, adding one reference-clock tick of receive latency. Output buffering
is enabled and global-route hold repair reserves 150 ps. The 20 ns clock
and PHY I/O constraints are preserved. These changes require another
routed run to establish closure.

## RMII gate-level reset repair

The dd68487 job log reports RMII transmit dibit or duration failure at
175370194734 ps after the earlier protocol checks passed. The saved FST
shows TXD1 unknown, with tx_index[1] unknown before TX and tx_index[2]
becoming unknown during preamble counting. The affected mapped flops
have RESET_B tied high and rely on synthesized synchronous data logic.

MAC control registers now assert reset asynchronously. The existing top
reset synchronizer still controls release. The new CMOS5L mapping connects
all seven TX index reset pins to rmii.rst_n. Packet memory remains
unreset. The direct top-level SPI/full-duplex/FCS and mode regression
passed, as did all 83 Python tests. The pin checker now prints expected
and actual byte/dibit/tick values on failure. Four-state gate simulation
and routed timing must be rerun before this repair is qualified.
Saved waveform inspection, hashes and synthesis logs are under runs/gl-debug.

## KV260 Ethernet fixture

Local Codex owns the FPGA fixture and host software on local/kv260-ethernet,
based on Ethernet reset repair 9de4db3. The RMII profile reuses the KV260
GPIO and firmware loader with a 50 MHz clock. The checker compares each
transmit clock against its independent fixed frame data and CRC. The Arm
program checks concurrent receive, packet reads and releases, a full RX
slot, corrupt FCS, receive interrupted by reset, and engine mode selection.

Verilator 5.026 passed the full RMII demo at the simulated GPIO boundary
and the existing UART/SWD/UART demo after the shared C++ SPI code was
extracted. All 88 Python tests passed. The Tcl profile smoke test used
mocked Vivado commands. Vivado routing, the AArch64 build and KV260
execution require the ECE environment. That build uses
bash fpga/kv260/build.sh rmii.

## KV260 Ethernet hardware job 1816

The uploaded headnode log reports PASS on kv260-19 with a measured
50.018 MHz reference. Full-duplex frame transfer, RX ownership and SPI
readback, corrupt FCS rejection and recovery, and reset during reception
passed. FPGA Manager reached operating state and the fixture signature
was E8000000. Build artifacts and headnode binary hashes still need
comparison before the executable and bitstream checkpoint is qualified.
The collector accepts --job 1816 so the archive records this job number.
This run exercises an internal digital PHY peer. External Ethernet PHY
and cable interoperability remain open.

## Job 1816 build archive review

All 48 payload files in kv260-job-1816-build.tar.gz matched the collector
manifest. The saved Vivado log reports routed setup slack +14.655 ns and
hold slack +0.017 ns, with all user timing constraints met. Utilization
is 1936 CLB LUTs and 1730 registers. The build exited successfully.
The submitted hardware log reports PASS for the internal RMII demo.
A comparison against hashes taken on the headnode remains pending.

The user-supplied headnode SHA-256 output matches both archived build
binaries exactly. Executable 8e84f8e03cde86d36404d32f5077550da9490f4ebdeddf8e2e4152ba3a5587ce
and bitstream 7528a365738b56154681c7fe374afed32ca67041a9a522e13f12ff0233c4eb6e
complete the build-to-job association for hardware checkpoint 1816.
The internal digital Ethernet demonstration is verified. External PHY
interoperability and the ASIC GDS gate-level repair remain separate checks.

## Post-fabrication programmability audit

Local Codex owns the audit on local/programmability-audit from 9c8570a.
The matrix traces the engine and protocol modes to their RTL, images,
host commands and available hardware evidence. The program census uses
the checked-in assemblers and generators. At the same 20 MHz model
clock, two UART images passed at 174 and 347 clocks per bit.
The audit cites the identical PS/2 Echo and I2C routed artifacts as the
frozen-hardware example. [Programmability audit](PROGRAMMABILITY_AUDIT.md)

## Persistent project decision guide

The user requested a durable reminder to anchor next-step planning in the
competition's flexibility goal. docs/PROJECT_GOALS.md records the goals,
architectural priorities, USB/Ethernet tradeoff, evidence expectations
and questions for comparing candidate changes. AGENTS.md requires reading
it when planning substantial work. The guide is also present in the
primary checkout so it is available when a session opens that workspace.

## Packed serial and captured-data branch experiment

Local Codex owns this model experiment on local/programmable-serial,
based on 665617f. A single opt-in decoder ran four SPI modes, a 32-bit
JTAG DR scan, and SWD reads across all ACK encodings and bad parity.
The measured win is local control: SWD chose the next phase without
host traffic and produced the first post-ACK clock in 23–25 modeled
cycles. The packed JTAG scan reduced FIFO traffic from 37 to five
bytes each way. See the [trial results and cycle contract](../experiments/programmable_serial/README.md).
Verification is limited to the software model.

## Packed serial RTL feasibility

Local Codex owns the opt-in RTL on local/programmable-serial-rtl from
b6d17db. The default build uses the v1 decoder. The enabled build adds a
stopped-only SPI configuration handshake, packed serial, and captured-data
branches. Verilator matched 24,419 model cycles and passed the enabled
top-level SPI wire checks. Yosys proved default v1 core equivalence.
CMOS5L typical mapping added 58 registers and 10,014.51 square micrometers
(6.94% of the disabled core). Routed timing and fit are still open. See the
[RTL trial contract and reproduction commands](../experiments/programmable_serial/RTL_TRIAL.md).

The Tiny Tapeout top now includes packed serial hardware by default so
push-triggered GDS builds evaluate its area and timing. Reset still selects
ISA v1 until the host configures ISA v2. The core's standalone default
remains feature-disabled for the equivalence comparison.

## Packed serial v2 readiness

Local Codex owns the software, FPGA fixture and test preparation on
local/serial-v2-readiness from a535d08. The v2 assembler, capability-aware
host loader, new serial programs, packed KV260 profile, and expanded pin
regression are documented with the program-space and event measurements
in [the readiness and hardware test plan](SERIAL_V2_READINESS.md).

## Packed serial physical closure

Local Codex prepared local/serial-v2-physical from c80efe7 after the
[verified KV260 job 1822](KV260_JOB_1822.md). The candidate changes
placement repair to rebuild the synthesis buffer tree. The archived
layout's ten-load USB branch and gate-level reproduction are documented
in [the physical candidate review](PACKED_SERIAL_PHYSICAL_CANDIDATE.md).

## Independent timed receive

Local Codex ran the receiver experiment on local/serial-rx-study based on
ad31a25. The UART transmit workload showed that queued start notices
typically reach the main engine after the first data bit. The timed
receiver passed the phase sweep and standalone RTL comparison and mapped
to 5,635.30 square micrometers including its two-byte FIFO. See the
[receiver experiment and cost](../experiments/serial_rx/README.md) for
the model, standalone RTL, and integration questions.

## Timed receive integration

Local Codex owns `local/serial-rx-integration`, based on the standalone
study at `f956a2d`. The Tiny Tapeout top enables independent timed RX and
exposes profile configuration, status and readback through SPI. The
existing engine can keep sending while the receiver runs. Typical
CMOS5L mapping adds 7,307.46 µm², or 4.73% of the packed-enabled core.
The KV260 UART fixture has an internal loopback check for concurrent
TX/RX, verified locally in simulation. The existing packed serial
physical run targets its separate checkpoint. See the
[timed RX contract and verification](TIMED_RX_INTEGRATION.md).

Local Codex prepared the [profile switch demo](TIMED_RX_PROFILE_DEMO.md)
on `local/serial-rx-profile-demo` from `e8286b5`. It reuses the verified
[job 1847 bitstream](KV260_JOB_1847.md) and exercises a new transmit image,
timed receive reconfiguration, sustained traffic and FIFO pause tolerance.
The local fixture simulation passed. ECE SSH is unavailable to this
session and the new Arm executable is pending a board run.

The profile-switch board run passed as job 1848, as recorded in
KV260_JOB_1848.md. The subsequent uploaded host build and headnode
manifest match executable SHA-256
bc8b0a0c9907d34b2759eac92b40dd1708428be0995c89ed4396a5bb1e5d6505.
Its manifest reuses the verified job 1847 bitstream.

Local Codex owns local/autonomous-rx-assessment from becd4f4. The
[autonomous RX assessment](AUTONOMOUS_RX_ASSESSMENT.md) records branch
ancestry, a conflict-free trial merge, proposed FIFO ownership and two
model-only instructions. Conditional fixed reply and dynamic echo both
fit in 16 words and start replying 5–6 clocks after RX enqueue. The
public RTL, assembler and hardware qualification apply to their existing
interfaces. Candidate hardware cost and RTL behavior require evaluation.

Local Codex owns local/autonomous-rx-rtl from d6b8124. The
[autonomous RX implementation](AUTONOMOUS_RX_RTL.md) adds GET_TIMED_RX,
MOV_RX_TX, capability bit one and stopped-only FIFO ownership. The
83,471-edge model/RTL comparison and 24,419-cycle packed regression
passed locally. Typical mapped core area increases by 2,474.77 µm².
Board and routed ASIC qualification are pending.

Local Codex prepared local/kv260-autonomous-rx from 40c9e3d with an
[independent UART peer and Arm demo](KV260_AUTONOMOUS_RX.md). The
autonomous build profile uses the same ASIC RTL as that source commit.
Tests cover dynamic and fixed replies, framing failure, timeout,
overflow, reset recovery and a deliberate monitor error injection.
The build and checkpoint collector include generated autonomous images.

Local Codex owns local/autonomous-rx-envelope from a5ab0d8. The
[operating-envelope experiment](AUTONOMOUS_RX_ENVELOPE.md) exercised
43,521 offered frames across 62 RTL cases and verified twelve
STOP/CLEAR/reload recoveries without reset. Nominal long streams passed
10,000 echoes. The unconditional echo loop sustained a tested 2,000-frame
stream with three-clock gaps, while back-to-back requests eventually
overflowed. Gapped timing trials passed nine sampled baud offsets from
−3.867% to +4.192%; faster +6.422% input produced undetected data errors.
This evidence is behavioral RTL simulation. The production sources
match the GDS candidate and require their own physical review.

## Autonomous RX FPGA stress preparation

Local Codex owns `local/kv260-autonomous-stress` from `9477a59`. The
[KV260 stress handoff](KV260_AUTONOMOUS_STRESS.md) provides the ECE build,
headnode submission and checkpoint collection commands. Two local
fixture/host simulations passed all 21 cases, including 24,387 offered
frames, expected saturation/framing faults, recovery without ASIC reset
and a checker negative control. The final run is
`runs/kv260-stress-7cp9074q`; compiled input hashes match the final source.
Production `src/` is identical to qualified `40c9e3d`. Infrastructure
checks passed; local Bash startup was blocked by sandbox/MSYS IPC access.
Vivado, AArch64 compilation and the actual KV260 stress run are pending.
No new ASIC GDS run is needed for these fixture-only changes.

Job 2432 passed the KV260 stress suite. All 51 checkpoint payloads and
both submitted binary hashes verified. Vivado setup/hold slack was
+42.567/+0.030 ns with zero failing endpoints. See
[the reviewed hardware checkpoint](KV260_JOB_2432.md).

## Multi-byte packet software assessment, 2026-12-14

Local Codex owns local/packet-model-review, based on
96e3aad30317081d4dee4a3b1d3f6d0d6b6effb8. It reuses and reviews the interrupted
local/packet-assessment prototype without editing that checkout. The
[packet assessment](PACKET_ASSESSMENT.md) defines request/reply formats,
private model-only candidate operations, recovery contracts and measured
program size, latency and buffering across UART, SPI and PS/2.

A 35-word shifter-reuse candidate handles a four-byte UART ECHO request,
returns a checked two-byte reply and recovers from tested truncation and
framing damage without host service. The two-command version with one-byte
replies uses 31 words, or 33 with recovery. Proposed arithmetic adds no byte
register; mapped area and timing are unmeasured. Existing production src/
and public tools/ are unchanged. No synthesis, GDS, RTL or KV260 run was
performed for this task. The passing baseline regression contains 104 tests.
The four documented model commands are the reproduction gate before RTL work.
Raw JSON, logs, generated programs and a self-contained snapshot are retained
in this chat's packet-assessment output bundle. AI contributions are recorded
in the assessment. No publication or remote repository operation is authorized
or performed by this task.

## Packet RTL implementation, 2026-12-14

At the user's request, local Codex owns RTL implementation and behavioral
verification on local/packet-rtl, isolated from c86ce9d. This explicitly
extends local ownership to the RTL/simulation task; server physical execution
remains deferred. See [the packet RTL contract](PACKET_RTL.md).
ENABLE_PACKET_OPS defaults to zero. The exact 35-word candidate, byte
operations, recoverable receive, exclusive discard and configurable timeout
are implemented behind capability bit 2. No GDS, synthesis, FPGA build or
KV260 job is part of this task. Verification results are recorded below.

Packet RTL verification passed on frozen implementation d16655a: 2,321,345
model-compared edges across 24 cases, the independent SPI/UART loading and
recovery fixture, a deliberate checker negative control, and 2,429,235
extension-disabled edges compared with pinned c86ce9d RTL. The existing
83,471-edge autonomous and 24,419-edge packed comparisons and 111 Python
tests passed. All recorded input hashes still match. See PACKET_RTL.md for
raw run directories, tool versions and limits. The optional full legacy
pin suite was stopped during compilation of its 172 MB generated C++ bench;
no full-suite PASS is claimed. No GDS or KV260 execution occurred. The
extension remains opt-in and disabled by default; mapped cost is unmeasured.

## Extension-enabled physical candidate, 2026-12-14

Local Codex owns preparation on local/packet-physical from 316965b, including
local synthesis and behavioral execution. The user will push and run the
official GDS flow. The top enables packet operations; the core default stays
off. Shared official RTL/GL packet regression passes locally; 111 Python
tests and structure checks pass. Typical CMOS5L core mapping increases
area by 2,661.3468 µm² (1.6197%), cells by 163 and register bits by 16.
Generic logic depth increases 66 to 69; routed timing remains unmeasured.
See PACKET_PHYSICAL.md for exact library hashes, logs and push command.
No remote publication, GDS/GL job, FPGA build or KV260 run was performed.

The extension-enabled timed/autonomous RX pin regression also passed in
runs/packed-rtl-0tp6v08s. The focused shared packet run is packed-rtl-f2of81gk.
CLI modes are mutually exclusive; tested RTL/bench/image hashes were reviewed
against final files. The physical candidate remains unpushed.

## Packet physical qualification and CI review, 2026-12-14

The user pushed f3e9a22. GDS run 49224876027, RTL run 49224876029,
infrastructure/software run 49224876005 and docs run 49224875999 all pass.
Authenticated RTL and GL logs both contain PACKET REPLY PIN CHECKS PASSED
and ENGINE PIN CHECKS PASSED; RTL also passes FIFO EDGE CHECKS. Archived RTL
matches the candidate. DRC/LVS/antenna, precheck and three-corner electrical
checks pass, with zero TNS. Worst setup/hold slack is +2.516622/+0.165966 ns.
The actual resolved timing constraint is 20 ns (50 MHz), correcting the
preparation note's 50 ns target. The PDK revision is e73adb4045731ddec21634146d536380057f6a26;
the older local synthesis library was 89d42ee6. The UART program still assumes
20 MHz operation. See [the detailed review](PACKET_GDS_REVIEW.md).

Local Codex owns this documentation and draft-PR preparation. No RTL/test
changes or merge are part of this review. KV260 and FPGA execution remain
on hold. Subsequent documentation-only CI is distinct from qualification
of f3e9a22 and must not be described as a new physical checkpoint.

## KV260 programmable packet preparation, 2026-12-14

The user lifted the KV260 hold. Local Codex owns local/kv260-packet from
c6404b7, including board fixture/host implementation and local behavioral
verification. Authenticated ECE server execution remains owned by the user
or server Codex. ASIC src/ and the exact 35-word candidate are unchanged.
The packet fixture's 14-case local run passed, including all 256 payloads,
malformed/incomplete traffic, pressure, baud offsets, explicit checker
injection and alternate-command program reload on the same RTL without ASIC
reset. Measured clean latency is 1662 clocks from checksum launch to first
reply start at nominal 20 MHz. See KV260_PACKET.md for commands, provenance,
acceptance and output locations. Structure checks and 111 software tests pass.
No Vivado or packet KV260 job is claimed: Vivado is absent locally and ECE
SSH was reachable but denied unattended authentication. No GDS or merge is
part of this task. AI contributions are recorded in the packet KV260 guide.

The committed c2a017a fixture repeat passed all 14 cases in
runs/kv260-packet-hzlz248_. Compiled RTL/C++/vector/program hashes match the
delivered sources; only documentation and runner whitespace changed after
that run. Packet source packaging is checksum-verified; hardware remains
pending the authenticated ECE build and scheduler job.

ECE packet build attempt: Vivado 2025.2.1 selected KV260 SOM 1.4 but failed
before synthesis with filemgmt 56-591: packet_vectors.vh must be explicitly
added to the project for module-reference elaboration. build.tcl now adds
the generated file and marks it Verilog Header. No new RTL simulation is
needed for this project-file-only change. Infrastructure checks pass;
Vivado rebuild and board execution remain pending. The failed extraction
is kv260-packet-build.UR5kDC, build kv260-build-V5ybKn; preserve its logs.

## KV260 job 2433 reviewed

Local Codex reviewed the user-executed 50dfc17 checkpoint. All 14 hardware
cases pass on kv260-16; archive/source manifests and submitted binary hashes
match. Reported routed setup/hold slack is +42.763/+0.008 ns with no
unconstrained internal endpoints. Full timing qualification remains open:
TIMING-2/TIMING-4 report an internal primary-clock redefinition overriding
the PS clock. Reset LUT warning LUTAR-1 and MMCM advisory CLKC-56 also remain
unwaived. Functional board pass is recorded separately from timing signoff.
See [the reviewed evidence and hashes](KV260_PACKET_JOB2433.md). Local Codex
owns this evidence review; server constraint repair/rebuild is pending.


## Packet FPGA clock constraint repair preparation

Local Codex owns this isolated local/kv260-packet repair. Packet Clocking
Wizard now uses PRIM_SOURCE No_buffer because PS PL0 already supplies a
buffered primary clock. The routed build records clock/methodology reports,
rejects remaining TIMING-2/TIMING-4, verifies generated-clock ancestry and
the nominal 20 MHz output period. No timing exception or warning waiver was
added. Tcl command-double checks validate guard acceptance/rejection locally;
actual Vivado IP generation and routed closure require the ECE rebuild.
Job 2433 remains the prior functional checkpoint. LUTAR-1 reset warning and
CLKC-56 MMCM placement advisory remain separate unwaived follow-up items.
AI contribution: Codex implemented the fixture build correction, guard and
local control-flow tests. Production ASIC RTL and packet programs unchanged.


## KV260 job 2434 clock repair verified

User-executed 61a914a passes all 14 packet cases on kv260-17; local Codex
verified source/archive/submission hashes and exact simulation case metrics.
Fresh routed methodology has no TIMING-2/TIMING-4; the clock ancestry guard
passes. Setup/hold/pulse slack is +41.980/+0.003/+2.000 ns, zero failing
endpoints and unconstrained internal endpoints. Clock repair and reported
timing acceptance pass. LUTAR-1 reset risk and CLKC-56 placement advisory
remain unwaived; this is not a warning-free methodology signoff. See
[the job 2434 review](KV260_PACKET_JOB2434.md). No new build, GDS or push
was performed in this evidence review; job 2433 remains preserved.


## KV260 reset and MMCM follow-up preparation

Local Codex owns isolated local/kv260-reset-mmcm from reviewed 58629b8.
The packet fixture opts into FPGA_SYNC_RESET=1: the combined request resets
the release pipe synchronously, removing the LUT-to-async-reset topology.
The default ASIC parameter remains 0 with the original asynchronous request
path. FPGA controls require a running clock and sampled low reset; the
fixture keeps ena=1. This FPGA option does not preserve between-clock reset
pulses; the default ASIC path still does. Production program/ISA unchanged.

Job 2434's clock utilization shows PS BUFG_PS_X0Y81 in region X0Y3 driving
MMCM_X0Y3 in X1Y3. Packet-only XDC fixes that observed MMCM site and selects
ANY_CMT_COLUMN dedicated global routing on the PS buffer output net, with
object-count guards. No fabric-clock route or warning waiver was added.
Routed methodology now rejects LUTAR-1/CLKC-56 as well as TIMING-2/TIMING-4.
Local verification and ECE instructions are in KV260_RESET_MMCM.md.
Actual warning removal, placement legality and new routed margins remain
pending ECE Vivado; job 2434 remains the qualified prior functional result.
AI contribution: Codex implemented the opt-in FPGA reset path, physical
constraints, directed/default reset test, Tcl guards and this handoff.


Local verification passed with Verilator 5.026 / GCC 14.2.0 in
runs/kv260-packet-mkytl5l8: all 14 packet cases, exactly 32 expected injected
mismatches, and the directed default/FPGA reset contract. Packet cycle
metrics remain identical to job 2434. Compiled HDL/C++ hashes match the
committed 70eee35 inputs. The later build-only adjustment marks the physical
XDC implementation-only and LATE, because OOC IP leaf cells are unavailable
during top synthesis. Eight clock guards, four physical guards, 111 Python
tests, structure and Bash syntax checks pass; logs are in
runs/reset-mmcm-checks. No new Vivado or board pass is claimed.


## KV260 job 2435 qualification reviewed, 2026-12-15

Local Codex reviewed the user-executed b076d02 checkpoint on kv260-18.
All 14 packet cases exactly match simulation; source/archive/submitted binary
hashes verify. Routed setup/hold/pulse slack is +40.472/+0.014/+2.000 ns,
with zero failing endpoints and unconstrained internal endpoints. Fresh
routed methodology and DRC both report zero checks: LUTAR-1, CLKC-56 and
TIMING-2/4 are gone. FPGA reset/MMCM follow-up acceptance passes. See
[job 2435 evidence and hashes](KV260_PACKET_JOB2435.md). ASIC physical
qualification and external electrical behavior are separate. Prior jobs
remain preserved. This review is isolated on local/kv260-reset-mmcm; no
push, merge, GDS or new board run occurred.

## Integration PR preparation, 2026-12-15

Local Codex owns local/kv260-integration in a separate worktree. GitHub main
was verified at 8e42734 (PR #12 merged; head c6404b7). Merged reviewed
5532640 onto that exact main without conflicts. No duplicate packet ISA
work is introduced. src/fpga/program/tool/model/test contents match 5532640
byte for byte. Integration checks pass: 111 Python tests, eight clock guards,
four physical guards, structure and Bash syntax checks. Existing job 2435
hardware evidence applies to b076d02, not a newly executed integration job.
PR title/body are prepared in PR_KV260_INTEGRATION.md. No push, remote PR
creation or merge occurred. User will push; then create a draft against main
and inspect exact-commit CI, including default ASIC-path RTL/GDS checks.

## Variable-length packet software assessment, 2026-12-15

Local Codex owns local/variable-packet-study, isolated from main 8d90127.
Scope is a private symbolic instruction-event software model, CRC comparison,
program-size accounting, buffering/latency/host-overhead analysis and ISA
recommendations. Production RTL, public ISA/tools and existing models are
unchanged. No GDS, synthesis, FPGA build, KV260 or publication is authorized
for this assessment. Results and limitations are in VARIABLE_PACKET_STUDY.md;
raw model output is ignored under runs/variable-packet-study. Codex authored
the experiment and documentation; all proposed operations remain hypothetical.


The committed e039d7c study passes 357 valid, 125 recovery and 464 single-bit
rejection/recovery cases, plus 160 traffic sweeps and five capacity checks.
111 baseline software tests and structure pass. Reviewed summary and limits:
VARIABLE_PACKET_STUDY.md and VARIABLE_PACKET_RESULTS.json. Shared serializer
estimates are 50 XOR / 53 assisted CRC8 / 59 assisted CRC16 words; these are
not encoded or executed shared ISA images. Inline private VM latency is nine
clocks from final checksum stop center, with no UART benefit from parallel
CRC. Sixteen payload bytes and explicit count/storage/CRC/code-sharing
mechanisms are needed for the selected autonomous ECHO contract. Existing
two-byte timed FIFO loses back-to-back traffic during blocking replies.
Recommend specifying the bounded byte path and serial CRC candidate before
RTL; physical cost and actual opcode fit remain unmeasured. No GDS or KV260.


## Private byte/CRC ISA encoding, 2026-12-15

Local Codex owns isolated local/variable-packet-isa from 15e9e35. Private
24-bit E/op/arg/5A words specify bounded storage/counting, CRC16 bit-serial
updates and single-level CALL/RET. Public ISA/tools, production model and
RTL remain unchanged; there is no hardware capability for these new words.
The CRC16 ECHO program assembles and round-trips at exactly 59 words /177
bytes with five free words, and executes its shared UART routine on the
cycle model against independent UART pins. Full contract and verification
limits are in BYTE_PACKET_ISA.md. This remains a software-only proposal;
no RTL, GDS, synthesis, FPGA/KV260, push or publication occurred.
AI contributions and ownership are documented in the contract.


Verified committed model f299cd2: PASS, 38 independent UART
pin episodes / 3,046,040 execution edges, every payload length 0..16,
and a corrupted-image negative control rejected by the UART checker.
4096 operand encodings, 512 CRC byte/seed cases and 512 extra feed-source
cases pass, along with bounds, target, lifecycle and compatibility checks.
All recorded source hashes still match. The 59-word image SHA256 is unchanged.
111 pre-existing software tests and structure checks pass. First reply start
is six cycles after final checksum FIFO consumption / seven after enqueue
for the isolated length sweep (0.30 / 0.35 us at nominal 20 MHz), with FIFO
high water one. These are cycle-model measurements, not FPGA/RTL results.
Reviewed summary: BYTE_PACKET_ISA_RESULTS.json; raw logs/image/listing:
runs/variable-packet-encoded. No physical size or maximum frequency is known.


## Byte/CRC16 RTL implementation reviewed, 2026-12-15

The user authorized RTL implementation; local Codex owns isolated
local/byte-packet-rtl from 149241f, including software and behavioral RTL
verification. ENABLE_BYTE_OPS defaults off in core and top; enabled builds
advertise capability bit 3 only with all prerequisite features. Runtime v2
is required. Public assembler/disassembler support and a 0F-capability loader
preflight are implemented; the independent private model/encoder is retained.

The unchanged 59-word /177-byte program passes 3,156,610 post-edge model/RTL
comparisons and a 116,986-edge directed supplement. Final SPI/UART testing
loads all 59 words and checks 383 reply bytes and recovery. Disabled RTL
matches pinned 149241f on these bounded traces. Existing packet regressions
pass 2,321,345 edges and their SPI/UART test. All negative controls reject
injected disagreements; 116 software tests and structure pass. No synthesis,
area/timing qualification, GDS, FPGA or KV260 run occurred. See
BYTE_PACKET_RTL.md and BYTE_PACKET_RTL_RESULTS.json for exact evidence,
source stages, tool versions and limitations. AI contributions are recorded.
No default enablement, remote publication, merge or physical run is included.

## Byte/CRC16 synthesis comparison, 2026-12-15

Local Codex owns the user-authorized isolated synthesis/timing task on
codex/byte-crc-synthesis from c6d0912. RTL sources remain identical.
Both disabled/enabled variants were synthesized at core and full-chip scope
with identical CMOS5L typical 1.2 V library and mapping options. Core area
increases 9.9415%; full-chip area increases 3.6980%. Each adds 175 register
bits. At 20 ns, unbuffered worst slack changes -2.8628 to -4.5309 ns for
the core and -17.4036 to -20.5978 ns for the chip. All four setup targets
fail. High-fanout PC/reset networks dominate this preliminary timing.

An isolated official-flow physical trial is warranted by the area benefit,
with repaired timing and physical checks as acceptance criteria. The pinned
library is IHP 89d42ee6, typical corner only. Current official-flow PDK,
routing and all-corner closure require fresh evidence. BYTE_PACKET_SYNTH.md
and BYTE_PACKET_SYNTH_RESULTS.json record assumptions, exact commands,
warnings, source/tool/library hashes and parsed results. Full ignored run
is runs/byte-synth-dqjfak3w. Infrastructure check passed. GDS and KV260 remain
on hold. AI contributions are documented.

## Extension-enabled GDS preparation, 2026-12-15

Local Codex prepared codex/byte-crc-gds from e7ae728 under user authorization.
The top default enables byte/CRC operations and official RTL/GL testing now
runs the independent 59-word CRC16 SPI/UART checker concurrently with the
full inherited suite. All 383 reply bytes and inherited protocols passed
Questa 2023.3, zero compile/simulation errors or warnings, run
runs/questa-engine-s1y20eim. 116 software tests and infrastructure check pass.
Official IHP CMOS5L /8x4 /50 MHz flow configuration is retained.
See BYTE_PACKET_GDS.md. User push triggers physical execution. KV260
preparation is authorized separately and uses a separate branch/worktree.

## GDS mapping repair after run 49628206727, 2026-12-15

Local Codex inspected the uploaded job log and downloaded its matching
GDS_logs artifact. Source 8f8dbef failed placement because synthesis selected
nine CMOS5L I/O pad cells for internal logic. _44756_ is an IOPadOut16mA,
remaining unplaced when the routability check raises GRT-0010. The isolated
codex/byte-crc-gds configuration now excludes sg13cmos5l_IO* through the
supported EXTRA_EXCLUDED_CELLS variable. All nine pad instances match the
exclusion; standard-cell types remain available. Infrastructure and diff
checks pass. RTL is unchanged. Fresh synthesis/placement and physical
qualification await user push. BYTE_PACKET_GDS.md and
BYTE_PACKET_GDS_FAILURE.json contain evidence and provenance. KV260 job
2436 functional results were supplied, while build hashes/reports still
await transfer for physical-build review. This mapping repair affects the
ASIC flow configuration.

## Routed hold failure in run 49657485304

Source 2eac591 gets through placement and routing. The synthesized netlist
contains zero I/O pad instances, confirming the previous mapping repair.
The GDS_logs artifact SHA256 is
c37eeba603dae8b568df858f740f0ea3da5c2c77763c28eb9c4f4af4e56a9aba,
matching its upload log. Raw evidence is preserved in runs/gds-49657485304.

Final extracted STA has one hold violation. At nom_slow_1p08V_125C,
uio_in[4] reaches engine.pin_meta[4] (_56196_/D) at 2.249822 ns, against
2.324563 ns required, giving -0.074741 ns hold slack. The input has the
1.5 ns RMII minimum external delay. A delay gate and input buffer already
exist on the path, but final extracted clock insertion/uncertainty leaves
this shortfall. Register-to-register hold passes in every corner. Fast,
typical and slow hold slack are +0.171130, +0.373852 and -0.074741 ns.

Setup passes every corner, with worst slow-corner slack +0.074484 ns at
the RMII TX output uio_out[2]. Slow register-to-register setup is +2.133030 ns.
Routed and Magic DRC, antenna and LVS error metrics are zero. The repository
fanout checker passes all three corners with zero violations. Gate-level
and precheck jobs depending on successful GDS were not reached.

The log shows post-CTS hold repair inserted 10712 buffers with a 0.2 ns
margin. After global routing and design repair, ResizerTimingPostGRT was
skipped because its enabling flag defaults false. The retry enables
RUN_POST_GRT_RESIZER_TIMING, using the existing 0.15 ns GRT hold margin.
This runs timing optimization after design/antenna repair and before
detailed routing. The exact release's Classic flow supports this stage and
defaults it off. It is documented as experimental with potential extra
runtime. See [the release flow definition](https://github.com/librelane/librelane/blob/3.1.0rc1/librelane/flows/classic.py)
and [flow configuration documentation](https://librelane.readthedocs.io/en/latest/reference/flows.html).

Configuration parsing, a baseline comparison confirming only the timing-stage
flag changes, workflow.py check and git diff --check pass. RTL and timing
budgets are identical to the failed run. Local Codex owns this isolated flow
repair. Routed closure of the retry remains unverified until a new official
run. Inspect setup, hold, slew, capacitance, fanout, DRC, LVS and dependent
precheck/GL jobs for that exact commit. Reviewed metrics are in
BYTE_PACKET_GDS_HOLD_RESULTS.json.

## Third run 49678759031 and setup-reserve candidate

Source 0c47d10 executed ResizerTimingPostGRT, which reported no estimated
setup violations with its default 0.025 ns setup margin and inserted two
hold buffers. Final extracted hold passes in all corners. Worst hold slack
is +0.170311 ns overall and +0.234271 ns at the slow corner.

The run fails one extracted slow-corner setup check at -0.142727 ns.
The startpoint is _56240_, whose Q output is usb_mode in the mapped netlist.
Its path traverses mode-selection logic to output uio_out[2]. This is the
same launch/endpoint pair that had only +0.074484 ns setup slack in the
previous run. The final worst setup slack shifted by about 0.217 ns between
those two routing results. Fast and typical setup slack remain +4.303400 and
+3.698196 ns. Routed/Magic DRC, antenna and LVS error metrics are zero.
The repository fanout check passes all three corners with zero violations.
Dependent precheck and gate-level jobs remain pending successful hardening.

The retry sets GRT_RESIZER_SETUP_SLACK_MARGIN to 0.5 ns, keeping the enabled
post-global-route repair stage and its 0.15 ns hold margin. The 0.5 ns target
is an engineering reserve to trigger setup optimization and protect setup
during hold repair before placement/routing changes. Its adequacy requires
another physical run. The target is supported by the executed LibreLane
3.1.0rc1 resizer script and applies to both setup and hold repair calls.
See the [release resizer script](https://github.com/librelane/librelane/blob/3.1.0rc1/librelane/scripts/openroad/rsz_timing_postgrt.tcl)
and [timing-closure guidance](https://librelane.readthedocs.io/en/latest/usage/timing_closure/index.html).

Configuration comparison confirms this is the sole functional config change.
RTL, the 20 ns clock and I/O timing budgets match the failed-run source.
workflow.py check and git diff --check pass as infrastructure checks.
Local Codex owns this isolated flow candidate. Physical closure remains
unverified. The next run must pass setup and hold together, DRC/LVS,
antenna, slew/capacitance and fanout, followed by precheck and GL testing.

The detailed artifact matches the uploaded log's SHA256,
a993bc00f9f424e52b22ad33ae4df64baa0bb2a82f0a8062ccc57d84aaf76759.
Full logs/reports remain in runs/gds-49678759031. Reviewed metrics are in
BYTE_PACKET_GDS_SETUP_RESULTS.json. AI assistance inspected the reports,
identified the mapped launch register and prepared this configuration retry.

## Fourth run 49718167687 and resizer diagnostic, 2026-12-16

Source a94e517 failed with exactly the same final setup slack -0.142727 ns
and hold slack +0.170311 ns as run 49678759031. There is one slow-corner setup
violation and zero hold violations. The failing launch/endpoint remain
usb_mode (_56240_) and uio_out[2]. DRC, LVS and antenna error metrics are zero.
The artifact SHA256 matches the uploaded log,
42cad04e7431c72faa472569d4bc3d3a56317c9b78c0f697e32667566e3a8a62.

The post-global-route repair log confirms the requested 0.5 ns margin, then
reports no setup violations and inserts the same two hold buffers. Comparing
the emitted repair-stage .nl.v and .def files against the third run shows
byte-for-byte identical logic and placement. The margin-only candidate did
not change the implementation. The prior expectation that extra setup reserve
would trigger optimization was not borne out by this run.

The next isolated candidate sets RSZ_CORNERS to [nom_slow_1p08V_125C]. This
is a diagnostic forcing resizer steps to load only the failing slow model.
The executed release's ResizerStep directly uses this override, while final
STA still iterates all original STA_CORNERS. The previous configuration
loaded all models for the resizer. The command's failure to optimize the
slow signoff violation is observed; a corner-selection cause is a hypothesis.
This configuration must not be described as proven timing closure.
See the [release ResizerStep implementation](https://github.com/librelane/librelane/blob/3.1.0rc1/librelane/steps/openroad.py)
and [resizer configuration](https://librelane.readthedocs.io/en/latest/reference/step_config_vars.html).

Only RSZ_CORNERS changes in this candidate. The post-GRT timing stage,
0.5 ns setup target and 0.15 ns hold target are retained. Infrastructure and
configuration-diff checks pass. A local replay was investigated, but native
OpenROAD and Nix are unavailable in the inspected WSL environment. No actual
optimization of the diagnostic has been run locally. Fresh all-corner signoff
is required, especially fast-corner hold since resizer optimization is now
restricted to the slow corner. Capture evidence that the slow library alone
is loaded during resizer steps and that the implementation changes.

Raw reports remain in runs/gds-49718167687. Parsed comparison and hypothesis
are recorded in BYTE_PACKET_GDS_CORNER_DIAGNOSTIC.json. Local Codex owns the
isolated diagnostic. ASIC qualification remains open. AI assistance performed
the comparison and prepared the explicit corner override.

## Fifth GDS failure and static-mode timing correction, 2026-12-16

Run 49736031021 at e7dfc87 passes setup but fails 4,456 hold checks after the
slow-only resizer diagnostic. Fast worst hold is -1.277782 ns; typical is
-0.575370 ns. The diagnostic is superseded. Local Codex restores all-corner
optimization and bounds reset-latched usb_mode/rmii_mode settling to two
clock periods, with a hold-only exception through these two static controls
to the three RMII TX outputs. Active data retains its 20 ns checks and all
existing RMII I/O budgets. Production RTL is unchanged.

A local OpenROAD replay reproduces the failed run's timing. Paired replay
of fourth-run routing changes slow setup from -0.142727 to +0.620697 ns;
all corners pass, with worst hold +0.170311 ns. Mode settling remains
checked and has +19.857273 ns slack. The full Questa regression passes,
including 383 CRC reply bytes and new black-box reset/mode tests covering
three modes, twelve post-reset strap changes and two-clock release.
Four Tcl scope/guard cases and infrastructure/diff checks pass.

See BYTE_PACKET_STATIC_MODE_TIMING.md and its RESULTS.json for commands,
hashes, tools, limitations and provenance. Tools and full logs are under
ignored runs/. The local replay uses portable views because its OpenDB
schema predates CI; a separate exploratory repair probe crashed and supplies
no accepted result. No fresh route is claimed. Official all-corner GDS,
DRC/LVS, antenna, fanout, precheck and GL qualification remain pending user
push of codex/byte-crc-gds. Local Codex owns the isolated repair and review;
CI owns the next physical execution. KV260 job 2437 remains qualified
separately. AI contributions are recorded in the detailed report.

## GDS closure and GL declaration repair, 2026-12-16

Run 49873030226 at 5d99ae9 completes official GDS and fanout successfully.
The tt_submission archive matches the supplied Actions SHA256, its source
commit manifest and PDK revision. Reviewed metrics have worst setup
+0.897479 ns and hold +0.186202 ns, with zero setup/hold, DRC, LVS, antenna,
slew, capacitance and fanout violations at the applicable corners. The
reset-latched mode timing correction now has freshly routed evidence.

The GL job fails during Icarus 13 elaboration because start_tests is declared
after its CRC checker port connection. Local Codex reproduced both errors
with the exact CI simulator, CMOS5L models and routed netlist, then moved
the sole initialized declaration into tb.v ahead of the checker instance.
Production RTL and ASIC timing constraints remain unchanged. Both RTL and
GL configurations compile successfully under Icarus 13 after the fix.

Full routed functional simulation passes in Questa 2023.3 at
192.484303054 ms, including 383 CRC reply bytes, reset/mode startup checks,
all inherited protocols and independent pulse/UART/JTAG/SWD scoreboards.
Reviewed elaboration warnings concern unused clock-load outputs only.
Local Icarus passes reset/mode checks but its full run was stopped for
runtime; no complete local Icarus pass is claimed. A bounded verbose run
confirms slow progress. Official cocotb/Icarus GL completion remains pending
a new push, and precheck status is recorded in BYTE_PACKET_GL_RESULTS.json.
See BYTE_PACKET_GL_REVIEW.md for evidence, commands, hashes and limitations.
Infrastructure/diff checks pass. Local Codex owns this isolated harness
repair and local verification; official CI owns subsequent qualification.
AI assistance contributions are documented in the review. No FPGA changes.

## GL timeout diagnosis and isolated matrix, 2026-12-17

Local Codex owns codex/gl-shards, based on 6800afc, under the user's explicit
request to split GL checks and reuse the successful GDS. Source RTL, physical
config and info.yaml are unchanged. No new GDS or KV260 run is started.
Official GDS, precheck and fanout pass in run 49908870651. GL reaches the
six-hour limit after successful compilation and cocotb startup. Authenticated
log inspection was authorized for this log only. No assertion failure was
emitted. Completed waveform blocks reach 153.667825 ms of the known
192.484303054 ms suite, demonstrating simulation progress rather than a
startup stall. The unfinalized global FST end time is not used as evidence.

The new reusable workflow partitions all checks into 23 jobs, including five
USB scenarios and six CRC groups totaling 383 reply bytes. Each shard
elaborates one DUT, omits full-hierarchy waveform dumping, retains assertion
checks and independent scoreboards, and uploads separate results/logs and
netlist identity. The original full regression remains available. See
GL_SHARDS.md for the complete coverage map and GL_SHARDS_RESULTS.json for
reviewed verification evidence and limits.

A push to codex/gl-shards reuses tt_submission from run 49908870651 and skips
fresh GDS. Downloads are isolated from the checkout. The guard rejects
changed or new physical inputs and wrong PDK identity. The standard GDS
workflow invokes the same matrix on its own artifact for future builds.
Official IHP CMOS5L /8x4 physical flow remains authoritative. CI uses the
same Icarus 13.0, pinned PDK and cocotb version as the official GL action.
Local Questa checks are serialized because of the one-session license.
CI matrix completion/runtime remain unverified until the user pushes.
Local Codex owns testbench/CI changes and local verification; GitHub CI owns
the next matrix execution. AI assistance contributions are in GL_SHARDS.md.

Final local verification passes all 23 routed functional shards, retaining
383 CRC reply bytes and 10,745 USB trace words. The default full RTL entry
point also passes, zero compile/simulation errors or warnings. Icarus 13
compiles representative engine/USB/CRC GL configurations and completes CRC
shard 20 RTL simulation with 81 bytes through the external start/done
interface. All 117 software/model tests, artifact guard positive/negative
checks, actionlint workflow checks and infrastructure/diff checks pass.
CI matrix wall time/completion remains pending push. Exact commands, tools,
input/log hashes and reviewed limitations are in GL_SHARDS_RESULTS.json.

## Completed sharded GL qualification

Run 50156142269 at a203360 passes all 23 Icarus/cocotb GL jobs. Every XML
result, pass marker, archive digest and identical netlist identity was
inspected. Totals remain 383 CRC reply bytes and 10,745 USB trace words.
Longest job: 37 minutes 59 seconds. This resolves the CI runtime blocker.
The reused physical source is 6800afc from successful GDS run 49908870651,
whose GDS, precheck and fanout jobs passed. Qualification applies to that
production source with the a203360 harness. No merge or hardware run was
performed. Local Codex reviewed evidence and updated the handoff with AI
assistance. See GL_SHARDS_CI_RESULTS.json for the artifact record.


## Byte/CRC16 KV260 preparation, 2026-12-15

The user authorized KV260 bundle preparation using remaining usage capacity.
Local Codex owns codex/byte-crc-kv260, isolated from the GDS branch 8f8dbef.
The fixture and host now exercise the exact 59-word CRC16 image, lengths
0..16 and malformed/recovery/pressure/baud/reload cases. The same firmware
accepts command two after SPI reprogramming and restores command one.

Final Verilator/real-host simulation passed 14 scenario executions in
runs/kv260-packet-p7e6adda, clean mismatches zero, injected mismatches 221/221,
reply latency 1664 cycles. Reset regression, 116 software tests and
infrastructure checks passed. Retained clock and MMCM guards passed their
mocked Tcl tests. Job-2435 clock/reset/MMCM fixes remain in the board build.

The checksum-verified bundle is runs/kv260-byte-crc-src.tar.gz. Transfer,
fresh-extraction build, headnode submission and collection commands are in
KV260_BYTE_CRC.md. User owns ECE/Vivado execution and KV260 submission.
No new FPGA build or physical-board pass is claimed. AI contributions and
simulation limitations are recorded in KV260_BYTE_CRC_RESULTS.json.

## KV260 job 2436 evidence review, 2026-12-15

Job 2436 on kv260-19 used source c6afc4c094ad54f874197c4fdfca891bc5edd523.
The collection manifest verifies all 88 archived files. Both actual binary
hashes match the archived SHA256SUMS and the headnode manifest. The build's
source-bundle manifest matches the exact locally packaged c6afc4c bundle.
The executable SHA256 is
043f9a936a24bd6994431c24c86532578aeda5af96e8a8a1a8aed3441bb9385a.
Firmware SHA256 is
8a73fddd3ecb4853d3ab2ec5023da83eda45e2643fcefa502fb6e3fdfc41bb32.

All 14 hardware measurement rows match the Verilator/real-host simulation
exactly, including elapsed clocks, replies and the 221/221 injected mismatch
negative control. Clean cases have zero mismatches and fault 00. Measured
engine clock is 20.022 MHz. Reply latency is 1664 fixture clocks.

Vivado 2025.2.1 reports a fully routed design, build exit zero, WNS +42.106 ns,
WHS +0.015 ns and pulse slack +2.000 ns. Setup/hold/pulse failing endpoints
are zero. No unclocked, constant-clock or unconstrained internal endpoints
are reported. Packet clock period is 49.990 ns with verified clk_pl_0 ancestry.
Routed DRC and both fresh/routed methodology reports have zero checks.
LUTAR-1, CLKC-56 and TIMING-2/4 diagnostics are absent. MMCM placement is
MMCM_X0Y3 with the input driven through BUFG_PS_X0Y85.

Two Designutils 20-1307 critical warnings remain in the implementation log
for conditional if commands on lines 5 and 9 of packet_physical.xdc. These
are separate from the cleared reset/MMCM methodology diagnostics. Functional,
binary identity and routed timing checks pass. Constraint-script warning
cleanup remains open. Further diagnostics concern board-store inventory,
IP clock metadata, explicit GPIO wiring, power activity, platform device
metadata and multiple-clock timing assumptions. No power qualification is
claimed. The final clock and timing reports were inspected independently of
those messages. This checkpoint is recorded with the critical warnings visible.

Local Codex owns this evidence review. Full copied evidence is preserved in
runs/kv260-job-2436-review. Archive/input hashes and parsed acceptance are in
KV260_JOB_2436_RESULTS.json. ASIC GDS qualification is tracked separately.

## KV260 XDC critical-warning repair prepared, 2026-12-15

Local Codex owns isolated codex/byte-crc-xdc-fix from reviewed 7adeeaf.
packet_physical.xdc contains only the two declarative physical constraints.
check_packet_physical.tcl holds object-count and exact-property checks and
runs before opt_design through an absolute-path Tcl hook, then after routing.
The existing MMCM_X0Y3 and ANY_CMT_COLUMN constraint values are validated.
Eight physical guard tests and eight clock/methodology guard tests pass.
XDC-command and build-hook wiring checks and workflow.py check pass.
No new Vivado/board result is claimed. The ECE rebuild must clear both
Designutils 20-1307 critical warnings and preserve timing/DRC/methodology
acceptance. KV260_XDC_FIX_RESULTS.json records evidence. Updated source
bundle and commands are in runs/kv260-byte-crc-src.tar.gz and
KV260_BYTE_CRC.md in this worktree. User executes rebuild and submission.

## KV260 job 2437 verified checkpoint, 2026-12-15

Local Codex reviewed job 2437 on kv260-00, source
22e98538182abcbe68635a7297f5299d525fcf9f on codex/byte-crc-xdc-fix.
All 88 archived file hashes verify. Actual executable and firmware hashes
match both the archived and headnode manifests. The source-bundle manifest
matches the locally packaged 22e9853 bundle. Both binaries are bit-identical
to job 2436. Both new physical-constraint hooks printed their PASS markers.

All 14 hardware scenario measurements match simulation exactly, including
reply counts, latency and elapsed cycles. The negative control detects
221/221 deliberately corrupted replies. Clean cases have zero mismatches
and fault 00. Reply latency is 1664 fixture cycles. Engine clock measurement
is 19.988 MHz.

Vivado 2025.2.1 build 6403652 completes with exit zero and fully routed reports.
Setup slack is +42.106 ns, hold +0.015 ns and pulse +2.000 ns. All setup,
hold and pulse failing endpoint counts are zero. No unclocked, constant-clock
or unconstrained internal endpoints are reported. Packet clock period is
49.990 ns with verified clk_pl_0 ancestry. Routed DRC plus fresh and routed
methodology reports have zero checks. LUTAR-1, CLKC-56 and TIMING-2/4 are
absent from final reports.

Both Designutils 20-1307 critical warnings from job 2436 are gone. A scan
of all archived .log and .rpt files finds zero critical warnings. The XDC
conditional-warning issue is closed by this build evidence. Ordinary tool
and environment messages remain in the full logs, including board metadata
and power-activity warnings. ASIC GDS qualification is tracked separately.

Full copied evidence is in runs/kv260-job-2437-review. The archive SHA256 is
667b786df9743a74ae498eb34847c4d3a28f010bc52015ed1b33759e96c6a7c1.
KV260_JOB_2437_RESULTS.json records input and binary hashes and parsed checks.
AI assistance performed the evidence review and handoff update.

## Main-based byte/CRC16 integration preparation

Local Codex owns codex/byte-crc-integration in its isolated attached worktree.
Main was reviewed at 8d90127; PR #12 is already merged, and PR #13 supplies
the earlier FPGA baseline. Branch 1dbe652 fast-forwards from main and merges
FPGA branch 874e450. The sole conflict was append-only handoff history;
both histories were retained. Production src/ and info.yaml match qualified
ASIC source 6800afc exactly. FPGA sources plus shared Verilog match job 2437
source 22e9853. Shared test/model/tool sources match qualified GL branch
1dbe652. Physical/board results retain their original source/binary identity.

Integration passes 117 software/model tests, the full Questa pin regression
with 383 CRC reply bytes and zero compile/simulation errors or warnings,
14 FPGA fixture/host scenarios and reset-contract simulation, four ASIC and
eight FPGA Tcl guard cases, workflow lint and infrastructure checks. Guard
checks and behavioral simulation are not fresh physical qualification.
No GDS, Vivado implementation or KV260 hardware run was launched. The new
branch reuses GDS run 49908870651 on push, with physical-identity checks.
The default official flow remains authoritative for future physical builds.

BYTE_CRC_INTEGRATION.md and its RESULTS.json record evidence and ownership.
BYTE_CRC_INTEGRATION_PR.md is the prepared draft PR body. A remote draft
cannot exist until the user publishes the integration branch. No push,
merge to main or remote PR creation is claimed. AI assistance performed
integration, conflict review, local verification and documentation.

## Simultaneous RX/TX software-model study

Local Codex owns codex/duplex-model in a separate attached worktree based on
merged main 6f9e9bb. Production RTL, assembler, constraints and FPGA sources
are unchanged. No RTL, synthesis, GDS or KV260 run is part of this task.

The actual 59-word cycle program with the current two-byte RX FIFO returns
3/8 back-to-back maximum-length packet replies. RX depth 24 absorbs eight
but returns only 30/32 for a longer burst. Its measured service demand is
36,890 cycles/packet versus 36,540 wire cycles, so finite buffering cannot
sustain full nominal line rate indefinitely. A private model-only queued
TX path with RX depth 2 and TX depth 32 returns all 32; depth 18 is the
smallest tested passing TX queue in the eight-packet maximum-length burst.
The independent UART/CRC oracle checks output integrity/order. A one-word
enqueue would permit removing the shared serializer, estimating 50 program
words versus 59 today; no new binary encoding or hardware is implemented.

All 122 software/model tests pass. Receiver sampling/overrun behavior is
calibrated against the unchanged cycle model, with five new queue/decoder
boundary tests. The study also measures payload mixes, baud/phase variation,
pacing and inter-byte-gap sensitivity. Host SPI service is zero during all
runs; host CPU/OS time and scheduling proposals are unmeasured. Queued TX
is RUN-only, without a verified reset/STOP/pin ownership lifecycle, so this
is architecture evidence rather than implementation qualification.

DUPLEX_MODEL_STUDY.md and DUPLEX_MODEL_RESULTS.json contain source hashes,
commands, measurements, capacity/state estimates and limits. The recommended
next step is a software specification/encoding experiment for configurable
autonomous TX plus core enqueue, including ownership/backpressure and
STOP/reset/abort contracts before RTL. A second context and cooperative
scheduler remain alternatives requiring separate proofs. AI assistance
implemented the private models/tests, analyzed results and wrote the review.
Server execution ownership is unchanged. Nothing was pushed remotely.

## Encoded configurable autonomous TX proposal

Local Codex owns isolated codex/autonomous-tx-model based on duplex-study
420e3b2. Private E...6A operations TX_PUT, TX_RX, TX_IMM and TX_DRAIN have
validated encodings, reserved-bit rejection and old-decoder rejection.
A versioned ten-byte configuration covers pin, engine/host producer, data
width, parity, bit order, idle polarity, stop bits, integer period, gap and
wait timeout. There is no allocated production host command or RTL support.

The model defines exclusive pin/queue ownership, atomic host bursts, byte
snapshots, pre-edge dequeue/no empty bypass, full-queue stall, timeout and
explicit drain. STOP/HALT/fault abort and release TX; reset/deselection also
clear configuration. Config survives STOP/CLEAR for restart. Tests verify
abort priority at framing phases, full replacement, host ownership, framing
modes and legacy behavior when unconfigured.

The real encoded CRC16 image is 45 words /135 bytes, leaving 19 words free,
SHA256 845694e93b707ac355e4e4d2c209e5caa14ffce95f7ba861bd8f97f543fe64f5.
It passes 39 packet workloads, including all lengths, 32 maximum-length
packets (672 reply bytes, RX peak 1, TX peak 20), mixed traffic, corruption,
framing/truncation recovery and an independent bad-delimiter negative
control. Ten new contract tests and the complete 132-test software suite
pass. All 4,096 escape operand patterns and 96 framing combinations were
checked. This is software verification, without hardware timing/area proof.

AUTONOMOUS_TX_SPEC.md and AUTONOMOUS_TX_MODEL_RESULTS.json contain the exact
contract, commands, input/artifact hashes and limits. The production
assembler/model/RTL, FPGA files and constraints are unchanged. No RTL,
synthesis, GDS, Vivado or KV260 execution and no remote push occurred.
The next implementation requires production host/capability integration,
RTL equivalence and measured area/timing before physical/board execution.
AI assistance implemented and reviewed the private spec, model, encoding,
tests and report. Server execution ownership remains unchanged.

## Autonomous TX RTL and byte enqueue implementation

Local Codex owns isolated codex/autonomous-tx-rtl based on 26c620e. The
ENABLE_AUTONOMOUS_TX parameter is opt-in (default zero). A dedicated 32-byte
snapshot FIFO/frame engine implements configurable framing, exclusive
producer/pin ownership, stalls/timeouts/drain, STOP/HALT/fault abort and pin
release. Reset/deselection also clear configuration. Public v2 tools support
E...6A and capability-aware preflight. Atomic host configuration uses
0x13/14/15, with disable/status at 0x16/17, retaining four-byte SPI payloads.

The reference model and 45-word /135-byte program are unchanged. Verification
passes 3,767,611 per-edge packet/control comparisons plus 346,354 host-burst
comparisons, with disabled RTL matching the frozen pre-change core over both.
The mismatch negative control is rejected. Independent top-level SPI/UART
loads the 45-word image and checks 383 reply bytes, rollback, partial-frame,
ownership, STOP/restart and deselection behavior. Default full RTL regression
passes, zero compile/simulation errors/warnings. All 135 software tests pass,
Icarus 13 compilation passes, and infrastructure/diff checks pass. Five lint
parameter-width notices are inherited from the baseline, confirmed by lint
of that frozen source. Full logs and failed setup trials remain ignored.

AUTONOMOUS_TX_RTL.md and AUTONOMOUS_TX_RTL_RESULTS.json record commands,
tools, hashes and limits. No synthesis, GDS, Vivado, FPGA fixture or KV260
execution occurred. Older physical/board evidence does not qualify this
new feature. Independent review and measured synthesis cost/timing precede
any physical execution. Nothing was pushed. AI assistance implemented and
reviewed RTL/tools/tests and this handoff. Server EDA ownership is unchanged.

## Autonomous TX synthesis comparison

Local Codex owns isolated codex/autonomous-tx-synthesis from verified RTL
a2c4ee7, under the user's explicit authorization for local synthesis/STA.
Server ownership of physical EDA and OpenAccess workspaces is unchanged.
Runner source commit 4b0b839 records the paired experiment. All production
RTL and info.yaml match a2c4ee7 after CRLF/LF normalization; models, programs,
FPGA files, production defaults and physical constraints are unchanged.

Core enabled/disabled mapped area is 227923.6050 /184053.8322 um2, an increase
of 23.8353%. Full-chip area is 500001.2010 /457325.2656 um2, +9.3316%.
Both scopes add 454 register bits. At 20 ns, disabled/enabled worst setup
slack is -2.5704 /-6.9564 ns for the core and -20.0211 /-28.1605 ns for the
full chip. All four targets fail. Core worst paths launch at pc[0]; the new
endpoint is serializer gap_left[0]. Full-chip worst paths launch at the
unbuffered reset pipeline and end in USB idle_ticks[0]. Internal recovery
failures remain visible. No routed frequency or fit is claimed.

All eleven Yosys/ABC/OpenSTA commands exited zero. Mapping checks report
zero problems and no generic/scan cells remain. Warnings and constant
unconstrained endpoints were inspected. Tools are Yosys 0.33, ABC 1.01,
OpenSTA 2.0.17, with the same CMOS5L typical library and constraints for each
pair. This older pinned local library is comparison evidence; the selected
official flow/corner models remain authoritative. Full logs and netlists are
ignored under runs/tx-synth-qzrwccwp; reviewed hashes and measurements are in
AUTONOMOUS_TX_SYNTH_RESULTS.json and AUTONOMOUS_TX_SYNTH.md.

The area tradeoff supports a bounded isolated official-flow GDS trial to
measure physical repair, timing and utilization, given the verified 45-word
CRC16 program and sustained packet-stream benefit. Physical qualification
and integration remain unresolved. No GDS, Vivado or KV260 execution occurred.
Nothing was pushed. Infrastructure and diff checks pass separately from
EDA results. AI assistance prepared/executed/reviewed this local experiment.

## Autonomous TX isolated GDS preparation ownership

Local Codex owns codex/autonomous-tx-gds from synthesis review b69d6b1.
This candidate enables autonomous TX at the ASIC top, retaining default-off
core instantiations. A modulo-eight serializer index makes its already
consumed low three bits explicit for full-top lint. The model and program
are unchanged. Local owns setup, RTL regression and review; the user will
push and start the official GDS flow. Server EDA ownership is unchanged.
New GL shards exercise the enabled feature using a fresh same-source GDS
artifact, retaining all existing protocol shards. KV260 remains on hold.

## Autonomous TX GDS candidate ready for user push

The isolated codex/autonomous-tx-gds candidate enables TX at the ASIC top,
with the core default still off. Implementation commit 3eb7c04 includes a
lint-driven modulo-eight index cleanup and fresh-artifact GL integration.
The 45-word program/model and physical constraints are unchanged. Full
local regression checks 383 legacy and 1055 autonomous CRC16 reply bytes,
including 32 consecutive maximum-length packets. Fresh model comparison
passes 4,113,965 edges plus the negative control and disabled-core baseline.
All eight new gate-interface shards pass on behavioral RTL; all 23 existing
shards remain, with 31 fresh-netlist GL jobs pending after GDS.

All 135 software tests, Icarus compilation/FIFO edges, four constraint guards,
actionlint and infrastructure checks pass. Yosys generic synthesis without
parameter overrides retains 5769 register bits and zero check problems.
Two inherited full-top SYNCASYNCNET diagnostics remain; no new unused-index,
latch or multiple-driver warning remains. This is not new physical/GL
qualification. The earlier report omitted 927 synchronous-reset bits from
both full-chip totals, corrected at 296edd8; area/timing and net +454 bits
are unchanged.

Official action/PDK metadata was inspected; the current action's LibreLane
3.1.0rc1 PDK revision matches the existing strict artifact guard. Actual run
identities must still be inspected. GDS uses a fresh run ID; old netlist
fallbacks were removed. AUTONOMOUS_TX_GDS.md gives the explicit push command,
acceptance criteria and artifact checklist. AUTONOMOUS_TX_GDS_SETUP_RESULTS.json
records sources, tools, commands, inspected results and evidence hashes.
Local owns preparation/review, the user will push/run, and server physical
EDA ownership remains unchanged. No remote push/merge, GDS, Vivado or KV260
execution occurred. KV260 remains on hold. AI contributions are documented.

## Autonomous TX routed timing repair

Local Codex owns isolated codex/autonomous-tx-timing from 3abbeca. Uploaded
GDS evidence matches that source and shows slow setup -0.603064 ns on
pc[5] to sender.left[4]; fast/typical setup and all hold corners pass.
The repair retains immediate busy/count/pointer cancellation, but scrubs
invalid timing/data state through a registered cancellation bit. It removes
instruction abort from wide timer updates without changing public cycles.

Verification passes 4,113,965 model/RTL cycles, the full pin regression
(383 legacy plus 1055 autonomous CRC16 bytes), and 200,000 primitive cycles
against frozen pre-repair RTL, including all serializer outputs and the
cancelled-validity invariant. Latch/multiple-driver lint checks pass with
two inherited reset notices. Infrastructure/diff checks pass. Tests and
source/evidence hashes are in AUTONOMOUS_TX_TIMING_RESULTS.json; commands,
reasoning and the push instruction are in AUTONOMOUS_TX_TIMING.md.

The top stays enabled, with unchanged 8x4/20 ns/CMOS5L setup, all physical
constraints and all 31 fresh-netlist GL shards. Actual routed improvement
and physical qualification require the next official run; none was started.
The user owns push/run, server EDA ownership is unchanged, and KV260 stays
on hold. No remote push or merge occurred. AI contributions are documented.

## Storage-write timing and shared-control slew repair

Local Codex owns isolated codex/storage-write-timing from a3b1420. The second
uploaded GDS archive matches that source: slow setup -1.808671 ns, worst
pc[1] to byte_storage[4][5], and five slew violations on one shared NOR4
control net/its four sinks (3.019 ns versus 2.507 ns). The TX timer repair
preserved behavior but did not achieve physical closure.

B_STORE now uses a parallel canonical-instruction admission predicate and
sixteen local eight-bit write banks, bypassing the general priority fault
result. Yosys SAT proves admission equals the old predicate for arbitrary
instruction words and shared register cut points, serial enabled/disabled.
No unsupported combinational cell was ignored. This is a combinational
proof, not full sequential equivalence. Model comparison passes 4,113,965
cycles and the full RTL pin suite passes (383 legacy and 1055 autonomous
CRC16 bytes). ASIC-top latch/multiple-driver lint passes with one inherited
RMII reset notice. Models, programs, ISA, cycle behavior and FIFO sizes are
unchanged.

Post-global-route repair uses 200 um maximum wire length, 40 percent slew
margin and 2.5 ns setup slack reserve, versus 400/20/0.5 previously. The
20 ns clock, real signoff limits, all-corner checks, hold margins and SDC
exceptions remain unchanged. These are stricter repair targets; only the
next official route can establish zero slew violations and timing closure.
All 31 fresh-netlist GL shards remain. The user owns push/run and server
physical EDA ownership remains unchanged. KV260 is on hold; no GDS, Vivado,
remote push or merge was performed. AI assistance analyzed the archive,
implemented/proved/verified the repair and documented the handoff.

## TX FIFO timing/antenna and protocol-area review ownership

Local Codex owns isolated codex/tx-fifo-timing from 668ad6f. The user has
authorized the cycle-preserving TX FIFO repair, antenna repair preparation,
local model/logic verification and assessment of USB/RMII usefulness/cost.
Production USB/RMII remain present for this controlled GDS candidate.
Experimental synthesis wrappers tie reset mode straps to measure removal
alternatives, without changing production top RTL. The user owns push/run;
server physical EDA ownership remains unchanged. KV260 stays on hold.

## TX FIFO candidate verified; USB/RMII cost review complete

The codex/tx-fifo-timing implementation at aede6bb replaces enqueue's general
fault-decoder dependence with a proved equivalent local admission predicate,
removes abort from invalidated RAM writes, and narrows byte mux selection.
Model comparison passes 4,113,965 edges, the full pin suite passes 383 legacy
and 1055 autonomous CRC16 bytes, and 200,000 primitive cycles pass with
burst lengths through four. Enqueue SAT proof, 137 software tests, latch/
multiple-driver lint, actionlint and infrastructure checks pass. One inherited
RMII reset lint notice remains. TX_FIFO_TIMING_RESULTS.json records evidence.

Detail-route antenna repair now requests 8 passes/25 percent ratio margin,
global repair 20 percent. A final antenna-metric guard runs inside the GDS
job before GL/precheck dependencies; all three counts must exist and be zero.
The exact failed-route CSV is rejected. No signoff limit or clock was relaxed.
Actual routed timing and antenna closure still require the new official run.
All 31 GL shards and production USB/RMII remain. TX_FIFO_TIMING.md has the
push command. No GDS, Vivado, KV260, remote push or merge occurred.

Matched mode-cost probes map full/USB-only/RMII-only/engine-only at
499052.9502 /315285.7176 /419354.5230 /235830.6468 um2. Removing both saves
52.74%; Ethernet removal with USB retained saves 36.82%; USB removal with
RMII retained saves 15.97%. All unbuffered 20 ns targets fail; alternate
wrappers are cost evidence, not implemented silicon profiles. The failed
full route has 74.44 percent utilization, with 31.84 percent of standard-cell
area in timing-repair buffers. Recommend an engine-first silicon baseline
and preserve dedicated modes as reference/optional variants, with a separate
mode/SDC/verification implementation before physical evaluation. USB_RMII_COST_REVIEW.md
and USB_RMII_COST_RESULTS.json contain methodology, benefits, costs and limits. Local Codex
owns this repair/review; user owns push/run, server physical EDA ownership
is unchanged, and KV260 remains on hold. AI contributions are documented.

## TX FIFO physical and gate-level qualification reviewed

Reviewed successful official run 50549411687 at e907eeb, LibreLane 3.1.0rc1,
CMOS5L PDK e73adb4045731ddec21634146d536380057f6a26. Supplied archived
tracked RTL/config/SDC match the commit after newline normalization. Routed
netlist SHA256 eada67a60229190560b387c9d6d34fd42fce047a6f539b76f532e59495a3e601
matches every one of the 31 GL artifact identity manifests.

Fast/typical/slow setup slack is +4.152430 /+3.500890 /+1.244108 ns; hold
slack +0.176452 /+0.386519 /+0.148209 ns. All inspected final violation
metrics are zero, including antenna net/pin/route counts, slew, fanout,
capacitance, Magic DRC and LVS. Precheck has ten passing cases and three
empty KLayout DRC item reports. All 31 GL XML reports contain one passing
case, with no errors/failures/skips. Standard-cell area is 898790 um2 and
utilization 74.3925 percent. Physical closure passed; headroom remains tight.

TX_FIFO_GDS_REVIEW_RESULTS.json records exact archive/netlist identities,
corner slacks, final metrics and GL hashes. Precheck has no embedded source
commit; its association follows the supplied successful-run bundle. Local
Codex owns this review/handoff; server EDA ownership remains unchanged.
No merge/push or new physical/board execution occurred. KV260 stays on hold.
AI assistance parsed/checked supplied evidence and documented the result.

## Engine-only architecture ownership

Local Codex owns isolated codex/engine-only from 5111d6a. USB/RMII production
references remain unchanged in src/ and qualified e907eeb; their instantiation
and mode routing are removed from the new product top and source profiles.
Local owns reset/mode contract, engine constraints, model/reference checks,
and same-baseline synthesis/STA. Server physical EDA ownership is unchanged.
No GDS or KV260 is authorized; this branch is excluded from automatic GDS
push triggers. The user has not requested push or integration.

## Engine-only candidate locally verified

Implementation 7340685 on codex/engine-only retains all engine operations,
SPI/reset pipeline and program stores, and removes production USB/RMII mode
routing. ui[7:3] are ignored and uo[7:5] zero; unsupported mode commands are
rejected. References remain byte-identical at qualified e907eeb and in the
retained dedicated RTL/test files. The production manifest now has five
modules. New engine_io.sdc removes PHY budgets/mode-net exceptions, with
explicit 2 ns max/0 ns min I/O budgets at the unchanged 20 ns target.

Model comparison passes 4,113,965 edges. Retained full pin suite passes both
CRC16 images (383/1055 reply bytes), and frozen full-top engine-mode output
comparison matches 3,995,056 cycles with ignored inputs toggling. Reset/strap
and unsupported-command checks pass. All 137 software/reference tests pass,
Icarus production-profile compile passes, Verilator ASIC-top lint is clean,
and five constraint guards plus actual mapped-netlist SDC loading pass.
The obsolete mode-selection test was updated to the new contract after an
initial expected mismatch. Tests/EDA source hashes and logs are reviewed.

Matched actual-top mapping area falls 498854.3490 to 235849.8114 um2, -52.7217%.
Register bits fall 5770 to 2652. Ideal 20 ns setup slack is -28.9330 versus
-4.8791 ns: both fail in this unbuffered typical-corner estimate. No routed
closure, Fmax or fit claim follows. ENGINE_ONLY.md and ENGINE_ONLY_RESULTS.json
record sources, tools, methods, constraints, inspected results and limits.
25 engine/CRC GL shards remain; dedicated traffic shards are reference-only.
Automatic GDS push excludes this branch. Local owns this architecture study;
server physical EDA ownership is unchanged. No push, merge, GDS, Vivado or
KV260 execution occurred. AI assistance and reference preservation are recorded.

## Engine-only isolated GDS preparation

Local Codex owns codex/engine-only-gds from 2a2ce8a. The user has authorized
preparation for their isolated official GDS run; user owns push/run and server
physical EDA ownership remains unchanged. RTL, five production modules,
8x4/20 ns target, budgets, repair settings and all 25 GL shards are unchanged.

Preparation caught the powered-netlist all_outputs count including supplies:
26 versus the intended 24. The engine SDC now selects only uo_out*, uio_out*
and uio_oe*. Negative guards and actual powered mapped-netlist STA loading
pass after the correction, with no Error lines accepted. No signal timing
limit or clock exception was relaxed. Prior 4,113,965 model edges and
3,995,056 reference cycles were rebound by evidence/source identity after
CRLF/LF normalization. All 25 GL-interface shards freshly pass on behavioral
RTL; mapped GL remains pending. All 137 software tests, clean ASIC lint,
workflow lint, five SDC guards and infrastructure/diff checks pass.

The current official action metadata selects LibreLane 3.1.0rc1 with expected
CMOS5L revision e73adb4045731ddec21634146d536380057f6a26; actual run identities
must still be inspected. This branch triggers fresh GDS on push; the study
branch remains excluded. Old full-chip artifact reuse is rejected. The
antenna gate precedes dependent GL work. ENGINE_ONLY_GDS.md gives the push
command and acceptance criteria; ENGINE_ONLY_GDS_SETUP_RESULTS.json records
source/evidence identities and local checks. No push, merge, GDS, mapped GL,
Vivado or KV260 execution occurred. AI contributions are documented.

## Engine-only routed and GL qualification reviewed

Local Codex reviewed official run 50574000258 at 37d02fb on isolated
codex/engine-only-gds. All 29 downloaded artifact ZIP hashes match GitHub;
19 tracked archived RTL/config/SDC/manifest inputs match the commit after
newline normalization. LibreLane 3.1.0rc1 and CMOS5L PDK e73adb4045731ddec21634146d536380057f6a26
match the previous qualified full design. Routed logical netlist SHA256
b2b2ffe8623c9a6674ce6637b277141ed922fca78d7c7d4d05017526c15756d8
matches every successful GL artifact. All 25 retained GL XML/logs pass;
shard 25's HTTP-403 setup failure is superseded by its successful retry.
All ten precheck cases pass and three KLayout XML item lists are empty.

Fast/typical/slow setup slack is +12.413940 /+8.369531 /+1.515010 ns;
hold slack is +0.173425 /+0.387946 /+0.775004 ns. Final setup/hold,
slew/fanout/capacitance, antenna, route DRC, Magic DRC and LVS metrics are
zero. Critical disconnected pins and filtered unannotated nets are zero.
Official reset_pipe SYNCASYNCNET, unused-input, intermediate-route and
PDK/tool warnings remain and are assessed in ENGINE_ONLY_GDS_REVIEW.md;
this is not a warning-free flow or chip-level IR-drop qualification.

At the unchanged 8x4/20 ns target, standard-cell area falls 898790 to
424415 um2 (-52.7793%), utilization 74.3925 to 35.1287 percent. Slow setup
improves 0.270902 ns; the engine decode/control path still limits timing.
I/O constraints differ by product profile; no higher Fmax is qualified.
ENGINE_ONLY_GDS_REVIEW_RESULTS.json records exact identities/comparison;
raw archives remain ignored in runs/physical-review. This qualifies the
engine-only physical profile and retained GL suite, not a KV260 board image.
User/server run ownership is unchanged. No RTL change, new EDA run, remote
push or merge occurred. KV260 stays on hold. AI evidence review is documented.

## Engine-only integration ownership

Local Codex owns isolated codex/engine-only-integration from current main
6f9e9bb88f3c087f80226041201e6161d50ecaa0, fast-forwarded to reviewed b0752ec.
Main is an ancestor, so no design conflict resolution was needed. GitHub
shows no open PRs; PR #12 is closed/merged and PR #14 supplied current main.
The integration includes autonomous TX and cycle-preserving physical repairs,
engine-only top/reset/constraints, preserved dedicated references, and exact
37d02fb GDS/25-GL/precheck evidence. Only this integration branch is newly
excluded from automatic GDS push; main/manual physical runs stay enabled.
The user owns push/review; draft PR preparation is authorized, no merge is
authorized. Server EDA ownership is unchanged. KV260 remains on hold.

## Engine-only integration ready for user push

Fresh checks at 0301b38 pass 4,113,965 model/RTL edges with negative control,
full retained pin suite with 383/1055 CRC reply bytes and 3,995,056 frozen
reference cycles, 137 software tests, five SDC guards, ASIC RTL lint, demo,
infrastructure and qualified-netlist artifact guard. Captured functional
inputs match the final checkout and qualified 37d02fb. No design change
or conflict resolution was needed. Exact source/evidence identities and
commands/exits are in ENGINE_ONLY_INTEGRATION_RESULTS.json. Actionlint was
unavailable in checked environments; YAML trigger assertions passed instead.

ENGINE_ONLY_INTEGRATION.md supplies the push/draft-PR commands and final
scope. ENGINE_ONLY_INTEGRATION_PR.md is the prepared body. Remote publication
awaits the user's push, so no remote draft is claimed. Ordinary integration
CI remains pending push; existing GDS/25-GL/precheck qualification is retained
by exact physical input identity. No new GDS, mapped GL, FPGA or board run,
push or merge was performed. Main/manual physical CI stays enabled, this
integration branch skips duplicate GDS, and KV260 remains on hold.

## Programmable full-duplex software study

Local Codex owns isolated codex/full-duplex-study from merged main 4ef8613.
Production RTL/tools/model/FPGA/constraints/CI inputs remain unchanged. This
advances reusable programmability by measuring overlap, events, queue bounds
and host demand before selecting ISA additions. Server EDA ownership remains
unchanged. No RTL, synthesis, GDS, FPGA, KV260, push or merge occurred.

FULL_DUPLEX_STUDY.md and FULL_DUPLEX_STUDY_RESULTS.json document 275 scheduling
cases, 30 blackout cases, 12 long-stream cases and ten coupled UART relay
cases, plus twelve existing packed-SERIAL timing probes across all SPI modes.
The current 45-word UART model passes six mixed packets /78 reply bytes with
zero execution-time host commands. Proposed paths use byte scheduling with
synthetic processing costs, not a new encoded or pin-accurate ISA model.

At 20 MHz and synthetic PROCESS=64, 1 MHz SPI scheduling throughput is
88495.6 B/s blocking versus 124792.8 queued; event dispatch uses 512 cycles
versus 24135 polling cycles across 256 bytes. Four-byte current host framing
caps each direction at 29411.8 B/s at assumed 1 MHz host clock before polls.
UART RX8/TX32 hides slower-egress imbalance for 512 bytes but loses 39/2048;
no finite FIFO cures sustained overload. An initial 500 us UART blackout
needs five slots for the tested phase; depth eight passes, current depth two
loses three bytes. Queue data bit counts are not area/timing estimates.

Recommend a nonblocking queued SPI transfer contract reusing SERIAL profiles,
level EVENT_WAIT/BR_EVENT with sticky set-dominant errors, atomic counted queue
access and exclusive ownership, then evaluate bounded RX storage. Preserve
existing UART front ends. Avoid a second context until actual applications
justify it; tested two-context allocation is fixed half-rate, not all possible
schedulers. Proposed ownership, cancellation and timeout semantics still need
encoding and cycle-level verification before RTL. Symbolic kernels are not
program-fit evidence. Actual assembled SPI loops are 19 bit-bang /6 packed words.

All 151 software tests including 14 new event-race/boundary/framing/pressure
tests pass, plus repository infrastructure and production-source equality.
Raw logs/full measurements remain ignored in runs/full-duplex. Reviewed
summaries record commands, Python version, source/evidence hashes and exits.
An early event idle-bit precedence mistake was caught/corrected before the
accepted run. AI assistance implemented, checked and documented this study.
KV260 stays on hold. No physical or board qualification is inferred.

## Encoded queued-transfer/event ISA ownership

Local Codex owns isolated codex/full-duplex-isa from 2e19368. This phase
specifies and encodes one-byte queued SPI transfers, counted completions and
local event waits/branches, retaining one CPU and existing independent UART
front ends. Production RTL/tools/model/constraints/CI are unchanged. Private
code is under experiments/full_duplex_isa; no hardware capability is advertised.
Server EDA ownership is unchanged. No RTL, synthesis, GDS, FPGA, KV260, push
or merge is authorized or performed. AI spec/model verification is documented
in FULL_DUPLEX_ISA.md and its reviewed results. KV260 remains on hold.

## Queued-transfer/event encoding and model verified

Implementation fc3f6b5 on codex/full-duplex-isa assigns primary E-op-arg-7A
and BR_EVENT E-mask6-target6-8A private words. All 4619 assigned words reject
in the unchanged current model; 3509 primary combinations remain reserved.
Private ten-byte SPI profiles are stopped-only/canonical and choose exclusive
host or engine ownership. Eight pending bytes and eight counted completions
are separate from existing queues; completion capacity is reserved before
wire launch. Submission snapshots bytes, and never blocks the CPU on wire
completion unless admission itself lacks space. Only byte-per-CS is defined.

EVENT_WAIT/BR_EVENT use level readiness and sticky timeout/error events.
Same-edge set beats ACK and completion beats timeout expiry. Four wait reasons
soft-timeout without consuming data; recovery may branch/ACK/retry or STOP.
Inherited UART errors need RX_DISCARD. STOP/HALT/fault/reset/deselection cancel
new queues/worker/events and release pins; STOP retains program/profile,
reset invalidates them. Existing autonomous UART RX/TX are reused.

Encoded programs are 14-word SPI/UART bridge, 6-word UART relay, 13-word counted
SPI, and 53-word CRC16 plus eight nonblocking SPI submissions (11 words free).
The latter passes six UART packets /78 reply bytes and eight SPI exchanges
concurrently with zero execution-time host operations. This is bounded work,
not a continuous SPI streaming or bulk-DMA claim. Sixteen independent pin-peer
cases cover all SPI modes/orders at H=3/10 and decode UART output. Counts,
all-or-nothing host bursts and randomized 200-byte contention pass. Lifecycle
sweeps cover 537 phase/action cases plus both units active cancellation.

All 176 software tests including 25 new ISA tests pass, with deliberate RX-byte
corruption rejected, exact completion-timeout priority checked, and all count
selectors verified. Infrastructure and production input identity checks pass.
FULL_DUPLEX_ISA.md specifies encodings, timing, ownership, recovery and limits;
FULL_DUPLEX_ISA_RESULTS.json records reviewed commands/exits/source/image/log
hashes. Full logs/images remain ignored in runs/full-duplex-isa. Production
RTL/tools/model/FPGA/constraints/CI inputs are unchanged from 4ef8613. No RTL,
EDA, GDS, FPGA/KV260 run, push or merge occurred. Local Codex owns model/spec;
server EDA ownership is unchanged. AI contributions are documented.

## Queued-transfer RTL implementation ownership

The user authorized local RTL implementation/verification on isolated
codex/full-duplex-rtl from 28e0ccd. Local Codex owns this work, including
staged host configuration, capability-aware tools and model/RTL comparison;
server physical EDA ownership is unchanged. No synthesis, GDS, FPGA or KV260
run is part of this task. KV260 remains on hold. The extension defaults off
in the core and ASIC top, with explicit enabled benches and source manifests.
QUEUED_TRANSFER_RTL.md specifies transport and reviewed verification scope.

## Queued-transfer/event RTL verified

Implementation a47c467 adds the opt-in module, core/top parameter and capability
bit 5, production assembler/disassembler support and stopped-only staged host
commands 0x18..0x1E. Queue ownership, pin conflicts, atomic put/pop, counted
completions, RX reservation, event waits/branches, soft timeouts and cancellation
match the private cycle contract. A finite-width infinite-wait age saturates
at 65535 in RTL/model; timeout reasons are retained in status diagnostics.
The feature defaults off. Default source manifests include the extra module.

Main differential simulation passes 422442 edges; source-guarded supplements
pass 15002 more, totaling 437444. Every edge also compares feature-off RTL to
frozen 28e0ccd. All primary op/argument combinations and branch-mask boundary
targets are exercised, plus modes/orders, host ownership/atomicity/rejections,
RX pressure, timing byte order, timeout boundary, malformed UART stop, count
snapshots, 537 reset/STOP phase actions and infinite waits. Reservation checks
pass. Expected-output corruption fails at row zero as required. Direct RTL
set/ACK race, level readiness, timeout and abort checks pass.

Enabled top-level host-SPI regression loads the 53-word CRC16/SPI image and
independently checks 78 UART reply bytes and eight SPI frames, STOP, invalid
profile rejection and asynchronous deselection/reset. The image is 159 bytes,
11 words free, and agrees with the public assembler. The full default pin
suite passes 383/1055 CRC bytes and 3995056 frozen reference cycles. All 182
software tests, infrastructure checks and enabled-top latch/multiple-driver
lint pass; production lint has no warnings. Simulation testbench/generated
C++ notices are retained. Initial branch fault-priority and parameter-width
issues were corrected before accepted checks.

QUEUED_TRANSFER_RTL.md specifies transport, scope and reproduction commands;
QUEUED_TRANSFER_RTL_RESULTS.json binds source, tools, commands/exits and parsed
criteria to the implementation. Raw output stays ignored in runs/. No new
physical qualification, area or timing is claimed. No synthesis, GDS, mapped
GL, Vivado, KV260, push or merge was performed. Server EDA ownership remains
unchanged, local Codex owns RTL/review, and KV260 stays on hold. AI contributions
are documented. This is an isolated verified RTL candidate, not a main change.

## Maintained same-instance STOP/reprogram regression

Local Codex owns isolated codex/reprogram-regression based on queued RTL
2ec5b6708d47329208803b32b72630b7b5c99056. Server physical EDA ownership is
unchanged. Programs crc16_reply_only.asm (45 words) and crc16_forward_spi.asm
(47 words) retain the verified images. scripts/questa_reprogram.py runs the
maintained single-instance host/pin regression without scratch dependencies.
See REPROGRAM_REGRESSION.md for scope and reproduction. Independent CRC,
timing,overlap,drain,ownership,reset,host-window and stale-output checks remain;
UART-bit/SPI-edge/reset trace mutations must fail. No production RTL or
constraints changed. One-byte RTL evidence does not establish physical timing
or arbitrary-length buffering. Main fallback unchanged; no GDS,KV260,
publication or remote CI. AI-assisted promotion and review recorded here.

Validation: maintained Questa runner PASS on nominal 20ns RTL, both 45/47-word
phases, same START-to-ingress phase338 cycles, no-reset STOP/reload, consumed
loopback, 8 overlapping sampling edges and 4 early UART bytes. Actual UART-bit,
SPI-edge and reset-sample negative traces are rejected. Full software suite:
182 tests PASS. workflow.py check PASS is infrastructure only. Exact commands,
source/image hashes, tool versions and parsed results are in ignored
runs/questa-reprogram-h4eg3_ut/report.json and its verified SHA256SUMS.json.
An initial sandbox DLL-loading failure is retained in a separate failed run;
outside-sandbox Questa passed. No design/source workaround was needed.

## Isolated queued timing investigation after regression commit

Regression committed5c09c64 on codex/reprogram-regression. Separate branch
codex/queued-admission-timing preserves identical RTL while investigating
mapped shared control. QUEUED_TIMING_INVESTIGATION.md records a verified
19673-cell JSON/Verilog correspondence and broad support of the routed
witness. No source-predicate equivalence or timing gain is claimed; no new
candidate RTL or EDA run. Prior rejected variants remain rejected. Physical
qualification is still blocked; no speculative GDS. KV260 remains on hold.
Local source/review ownership only; server EDA ownership unchanged.

Queued control-function proof attempt: pinned formal tools executed; process
exits0 but no proof PASS. Original FSM recoding and three unproved unnamed
state mappings prevent accepting24 provisional SAT comparisons. See
QUEUED_TIMING_INVESTIGATION.md and ignored runs/control-predicate-proof/.
No RTL optimization,timing improvement or cycle-equivalence claimed; no
GDS/KV260. Local formal work only; server physical ownership unchanged.

Selected queued-state correspondence now PASS:16 reset-base/next-state
relations,legal-stage preservation,and rejecting wrong-mapping control with
pinned formal tools. Scope is compositional selected-state mapping,not whole
chip sequential equivalence or four-state X/Z behavior. Seven newly exposed
unnamed bits are complemented packet_timeout reset3000 bits. Corrected
control-predicate retry still has24 counterexamples and no accepted identity.
No timing fix or gain claimed; no source/constraint,STA,GDS or KV260 change.
See QUEUED_TIMING_INVESTIGATION.md and ignored
runs/state-correspondence-proof/{REVIEW.md,result.json,commands.json}.
AI-assisted formal work remains locally owned; server physical ownership and
qualified main fallback unchanged.

Actual mapped composite predicate now PROVED with rejecting omitted-term
control and both-polarity witnesses. QUEUED_CONTROL_COMPOSITE.md records the
exact expression. A direct scalar fault-presence candidate passed actual-core
SAT,50784 abstract four-state cases,422442 model/RTL cycles,537 lifecycle
cases,53-word pin/event tests and maintained45/47 STOP/reload regression.
Matched pinned three-corner ideal STA gives slow PC gain0.299496ns with
mapped area+0.4331%,no added flops. This fails the predefined1ns useful-gain
screen. Candidate is REJECTED for physical follow-up and retained only in
ignored runs/fault-presence-check/candidate_core.v. Production RTL restored.
No GDS,KV260 or physical work; no extracted timing improvement claimed.
Exact logs/commands/results/hashes remain in runs/composite-timing-review/.
Local formal/mapping ownership only; server physical ownership unchanged.

Next proved-composite experiment: queued-word local fault specialization.
Actual-core SAT proves equivalence and queued exclusion of the ten-term tail;
omitted q_bad guard is rejected.65536 actual-core X/Z probes,422442 model/RTL
cycles,537 cancellation cases,53-word pin/event and maintained45/47 no-reset
reprogram regression PASS. Fresh matched ideal PC slack regresses0.161074ns
slow,0.084997ns typical,0.058649ns fast despite mapped area-0.5247%. No added
flops. REJECTED; candidate retained ignored and production RTL restored.
QUEUED_LOCAL_FAULT_REVIEW.md records scope and exact evidence paths. No GDS,
physical closure or KV260. Local formal/mapping ownership only; server
physical ownership and qualified main fallback unchanged.

Timing-path review and new8x8 banked read: preceding logic rewrites retained
PC->fetch/control->queue worst witnesses and redistributed fanout/buffering.
New banked read passes arbitrary-memory SAT,wrong-bank negative,11520 actual
four-state cases,422442 model/RTL cycles,537 cancel cases,53-word pin/event
and maintained45/47 STOP/reload regression. Matched ideal PC gains only
0.083255ns slow,0.078474ns typical,0.049059ns fast; mapped area-0.4787%,no new
flops. Below1ns screen; REJECTED for physical follow-up. Core restored; source
retained ignored. QUEUED_BANKED_FETCH_REVIEW.md and runs/banked-fetch-review/
record full proof,measurements and path attribution limits. No GDS or KV260.

Placement/buffering review: routed queue/PC witness buffers account for about
62% of summed data-path cell arcs. Critical composite net has69.2469fF
extracted wire/coupling versus71.537fF reported load (96.8%),one receiver,
185.294um separation and504.3752ohm series path. Strong evidence for material
load/buffering contribution,not proof of sole cause or recoverable slack.
Existing post-GRT repair is already enabled at200um/40% slew/10% cap.
Supported next experiment: matched cloned pre-repair checkpoint replay,
max-wire200um vs100um ONLY,through post-GRT timing repair;no detailed route
or GDS in that pilot.10 initial-state views verified; actual pinned Tcl/CLI
support inspected. QUEUED_PLACEMENT_BUFFERING.md records exact guards,limits,
source/settings and explicitly UNEXECUTED command plan. No new timing result,
physical edit,RTL change or KV260. Unsupported limited detailed ECO stays
closed; fresh extracted qualification remains necessary after any pilot.

Matched wire-length pilot EXECUTED locally under user authorization: same
verified checkpoint/config,200um vs100um only,through post-GRT timing repair.
Stopped before detailed routing/RCX/GDS;no KV260. Fresh control slow WNS
+3.424878ns vs100um+2.461512ns (0.963366ns worse). Area496474.27->529926.36um2
(+6.73793%). Fast hold0.171539->0.154750ns,passes0.15ns but marginal. All2995
register D/CLK/reset functions and top outputs proved equivalent to common
reference;wrong-D mutation rejected. Final annotations25known/0partial,
electrical/placement checks clear,GRT overflow0 both.100um lowers local
composite-driver load but adds a3-buffer chain and worsens full paths.
REJECT100um;retain200um baseline. QUEUED_WIRE_LENGTH_PAIR.md and ignored
runs/repair-wirelength-pair/ record complete evidence. Estimates are not new
extracted closure;old-1.276192ns remains. Server signoff ownership unchanged.

Targeted buffer pilot complete on codex/queued-admission-timing, starting
be10ad9, with exact queued source 2ec5b67 unchanged. One legal candidate:
wire15632 BUF1->BUF8 moved next to _23928_, separation185.294->6.583um;
all other cells,net endpoints,pins,footprint and normalized SDC unchanged.
Matched full GRT on control and candidate,then fresh3-corner STA,not detailed
route/RCX/GDS. Slow WNS3.427182->3.717583ns (+0.290401ns);target-through
gain0.539032ns but PC[2]->queue bypass now limits. Fast hold0.171497ns,
area+16.3296um2 (+0.003289%),cell/flop counts unchanged33357/2995. All-corner
TNS0,known25/0 annotations,electrical/placement checks clear,GRT overflow0.
All2995 matched-state D/CLK/reset functions and24top outputs SAT PASS for
both netlists;wrong-D negative rejected. Prior270 evidence files,10 common
views and33 staged inputs hash-verified. REJECT promotion:shared/global
gain below0.5ns screen;retain200um reference. QUEUED_BUFFER_PILOT.md and
ignored runs/buffer-local-pilot/ preserve commands,exits,hashes and limits.
Local authorized checkpoint ownership only;server signoff unchanged. No RTL,
main,remote CI,detailed route,GDS,ECE or KV260 changes. Old extracted queue
-1.276192ns remains;qualified main fallback unchanged. AI-assisted review.

New limiting-path investigation at09c04fe:read-only fresh slow/fast diagnostic
STA on both saved pilot checkpoints,geometry and library screening only.
PC[2]->pq[7][0] was already3.731833ns in200um,now3.717583ns after buffer pilot.
All79 monitored queue/PC/RX worst paths now traverse NOR4 _23555_/Y rather than
the previous _23928_ target.40 buffers contribute9.187717ns (58.54%cell arcs);
NOR4 is largest logic arc0.701558ns,slew0.682733ns. Recommend ONE new bounded
checkpoint candidate:NOR4_1->NOR4_2 plus3.780um move into screened ROW_144 gap,
on the retained buffer-only arm;compare matched buffer-only and200um controls.
Same named function;pin ORDER differs,so explicit named-net preservation and
full2995-state miter are mandatory if implemented. Local table screen includes
extra upstream input load and suggests~0.258ns nominal3-arc gain,not candidate
STA;additional global gain needed0.209599ns,so headroom is narrow. No candidate
implemented/proved and no new closure claimed. QUEUED_LIMITING_PATH.md and
ignored runs/limiting-path-review/ retain exact reports,commands,checks and
next gates.76 prior artifact hashes verified. Production unchanged;no synth,
optimization,route,GDS,KV260 or ECE run. Prior rejects and-1.276192ns extracted
status remain. Local diagnostic ownership only;server signoff unchanged.

NOR4 pilot executed from32d3d31 under user authorization:one new NOR4_2 plus
one-row move on buffer-only image;fresh matched200um/buffer-only controls.
All2995 matched-state D/CLK/reset functions+24outputs SAT PASS for3netlists;
wrong-D negative rejected. Named power/signal pins preserved despite master
pin-order difference;only intended2instances versus200um changed. Placement,
electrical,annotation25/0 and GRT overflow0 checks pass. Fast hold0.171538ns,
area496501.488um2 (+0.005482%vs200um),33357cells/2995flops,TNS0 all corners.
REJECT:slow WNS3.304331ns vsbuffer3.717583 and200um3.427182;typical9.456326ns
also regresses. Both controls reproduce all prior metrics exactly. NOR-through
path gains0.276667ns,but unchanged _13925_ gets a long global-guide detour,
driver load18.066->48.874fF,causing PC[3] composite path to limit again. Same130
path pins;largest arc increases _23899_0.447412ns,_23926_0.171183ns. Read-only
detour review only;no further candidate. QUEUED_NOR4_PILOT.md and ignored
runs/nor4-strength-pilot/ retain commands,exits,hashes and full evidence.
Retain200um baseline;production unchanged. No detailed route,RCX,GDS,KV260,
ECE,remote CI or publication. Old extracted-1.276192ns/no final DRC/LVS status
and qualified main fallback remain. Local bounded execution ownership only;
server signoff unchanged. AI-assisted experiment/review.

_13925_ detour remedy tested frombda4aca:one routing-only trial of supported
global_route -critical_nets_percentage1 versus default ordering on identical
NOR ODB,plus fresh200um control. Cells/placement/named nets/ports/SDC unchanged
between NOR control/remedy; final netlists byte-identical to prior NOR proof.
Fresh2995-register D/CLK/reset+24output SAT PASS;wrong-D control rejected.
REJECT:guide detour unchanged;slow WNS3.304274ns vsdefault3.304331ns and200um
3.427182ns. Fast hold0.171538ns;area496501.488um2 identical to NOR control
(+0.005482%vs200um). TNS0 all corners,annotations25/0,electrical/placement
clear,GRT overflow0. Both controls reproduce previous metrics exactly. Flag
application verified;actual net-priority membership is not exported,so this
does not prove every routing approach fails. No sweep or further candidate.
QUEUED_DETOUR_REMEDY.md and ignored runs/detour-remedy/ retain full inputs,
script delta,commands,exits,hashes,proof/STA and guides. Retain200um baseline;
production/main unchanged. No detailed route,RCX,GDS,KV260,ECE or remote CI.
Old extracted queue-1.276192ns/incomplete final DRC/LVS status and qualified
main fallback remain. Local authorized pilot only;server signoff ownership
unchanged. AI-assisted investigation and verification.

Priority diagnosis atcc87430 found two corrections:installed FastRoute core
default is10% (binary constructor/setter confirmed),so previous1% narrowed
configured priority,not an enabling test. Previous script estimated RC only
AFTER GRT. Read-only pre-route replay has33370 unannotated drivers,+12.63ns
typical WNS;fresh placement RC gives2141 unannotated,+10.00ns WNS,target
slack13.19->10.07ns. Actual _13925_ selected membership and unique detour
cause remain unproven;do not use historical upstream bugs as pinned proof.
Next ONE proposed experiment:explicit10% in both NOR arms,unseeded control
versus fresh placement-RC seed before GRT,all other assumptions unchanged.
First reproduce default control and classify unannotated critical drivers;
fail fast if inadequate. No routing experiment executed this turn.
QUEUED_PRIORITY_DIAGNOSIS.md and ignored runs/priority-diagnosis/ retain
binary identity,actual Tcl,diagnostic command/exit and next acceptance gates.
No design/cycle/RTL/placement/constraint change,synth,GDS,KV260,ECE or CI.
Prior rejected candidates and200um baseline statuses unchanged;old extracted
-1.276192ns remains. Local diagnostics only;server signoff unchanged.

## Queued timing and local GDS continuation

Local Codex measured the 2ec5b67 queue in ignored runs/seed10 on the
isolated timing branch. Server signoff ownership is unchanged. Placement
RC seeding did not correct the detour. Incremental global routing through
the NOR change recovered the short _13925_ guide. Slow-corner sizing,
legalization and a complete global reroute retained it. Relative to the
200 um control, estimated slow setup improved 1.186234 ns to +4.613416 ns.
Fast hold was +0.171515 ns and area grew 0.050%. Fast global setup lost
0.011265 ns on reset to output and retained +12.643630 ns. That exception
to strict nonregression was accepted for measurement. All monitored
PC/queue/RX groups improved. SAT passed and the inverted-D control failed.

The AI-assisted local LibreLane continuation queued-gds-full entered
detailed routing on Dec 22 UTC. See runs/seed10/REVIEW.md, hashes.json
and gds-full/console.log. Check exit.txt and fresh extracted reports before
judging 50 MHz. This run stops at KLayout streamout. Final DRC/LVS, GL and
precheck remain separate. No production RTL changes, remote CI or KV260.


## Queued routed candidate verification complete

Local AI-assisted verification of the isolated 2ec5b67-based timing candidate
completed on Dec 22 UTC. QUEUED_PHYSICAL_VERIFICATION.md records source,
physical identities, commands, warnings and limits. Main remains untouched.
The routed candidate now has extracted slow setup +0.750632 ns and fast hold
+0.1909 ns, with no setup/hold, cap or slew violations. Magic DRC and the
separate KLayout DRC both have zero raw/parsed violations. Illegal overlaps
and antenna violations are zero. Official cell-level Netgen LVS matches
uniquely with zero differences or unmatched devices/nets/pins. Standard
cells are black boxes in this LVS setup.

All 25 mapped gate regression shards passed. Scratch test copies expect
0x3f capabilities for queue-enabled hardware instead of the older 0x1f.
All other protocol/byte checks were retained. The mapped 45/47-word same
instance STOP/reload replay also passed, including independent pin/lifecycle
oracles and negative trace controls. It observed eight SPI sampling edges
overlapping UART, four UART bytes before SPI drained, correct loopback and
no reset during reprogramming. Optimized-away internal flag assertions
remain covered by the RTL suite, not directly by this mapped replay.
Functional gate simulation used no SDF delay annotation.

Raw evidence remains ignored under runs/seed10 and
runs/gl-reprogram-l57v5cxs. verify_signoff.py checks the saved report criteria
and physical input hashes. Separate DRC continuations emit missing-other-
checker metric warnings, resolved by inspecting both raw reports directly.
These results qualify this saved local checkpoint. The ECO/placement recipes
have not yet been integrated into a clean source-to-layout release flow.
Official submission precheck and remote CI have not been run for this image.
Local execution was authorized by Davis, server signoff ownership remains
unchanged, and KV260 stays on hold. No publication or merge occurred.

## Clean queue rebuild and permanent regressions

Local Codex reproduced the 20 ns 8×4 candidate from tracked sources and the
official DEF template. See [the commands](QUEUED_CLEAN_BUILD.md). The isolated
verification worktree queued-clean-verify contains ignored runs/clean evidence.
Baseline staging began at 002cbd3, routing and gate tests used be7e5d7, and
the finalized scripts at 5e8c7fe regenerated the same 12 input hashes from
a fresh tt-support-tools installation. No previous layout or ODB was loaded.

The clean raw GDS SHA256 is
e5220cd0341bd539983b8543377c801136baa4e6ea45744ef3b13441e73e60a8.
Only GDS date fields differ from the prior layout. Both streams normalize to
7b764133f9fb37e0086a1cb33b4bec854944bab6b6f1f5c59cde209a0888fa68.
Routed DEF, powered and functional netlists match exactly. Extracted setup
+0.750632 ns and hold +0.190940 ns reproduce the earlier pass. Zero TNS,
router errors, final antenna, slew, capacitance and critical disconnect errors.
The prior cell-level LVS and Magic checks were not rerun.

Questa passed all 25 functional gate shards and same-instance STOP/reload
on the fresh fill-insertion netlist. The negative trace controls passed and
eight SPI sampling edges overlapped UART. Default RTL replay and shards
7, 20 and 30 passed separately. See gates.json and physical.json.

The local official precheck at a329b99 passed all ten cases with explicit
KLayout top, deep mode, two threads and batch mode. No rule was excluded.
See precheck-explicit/results.xml and precheck.json in that directory.
The default invocation remained in connectivity setup at two hours and was
stopped (143). A library-isolation retry was also stopped. Both default and
successful launches used identical input hashes. The wrapper now bounds
termination with a 30 second kill grace. The exact cause remains unknown.
This is a local opt-in recipe. GitHub Actions still uses the ordinary design
and default precheck. No remote run, publication, merge or KV260 activity.
Local execution authorized by Davis. Server signoff ownership unchanged.

## Queued GitHub build candidate � 2026-12-23

Davis authorized local preparation with AI assistance for the workflow,
regression and verification. Server signoff ownership is unchanged.
The isolated `queued-gds` branch starts at qualified main 4ef8613.
See [clean build](QUEUED_CLEAN_BUILD.md) for the push trigger, physical
identity gates and required checks. Only that push selects the new recipe.
The standard manual GDS job would build the default engine.

Local staging matched every reviewed physical input. The pinned Linux image
resolved two OpenROAD threads and Verilator reported zero errors and the
same seven warnings (six unused signals or bits and reset_pipe sync/async).
The new report checks accepted the saved clean build and prior Magic/Netgen
results, rejected a modified netlist and rejected missing or nonzero DRC/LVS
counts. The prior extracted margins remain +0.750632/+0.190940 ns. This
preparation did not rerun the entire physical flow.

Actionlint 1.7.12, workflow infrastructure checks, 182 model tests and FIFO
edges passed. Icarus 13 compiled all 25 GL shards against routed netlist
1e95bd78294e66bc196a89f32917cd9433026028e987239749c8a9e147f46346.
The earlier full 25-shard functional pass used Questa. Icarus also executed
the 45-to-47-word STOP/reload test on that netlist, with identical replies
5A 01 01 FB 96 E9, no first-phase SPI, then FB loopback with eight overlapping
sample edges. UART, SPI and reset trace mutations were rejected. See local
runs/ci-review and runs/questa-reprogram-pzs2u62m/report.json. The latter
used a disposable container checkout, so use its file hashes for provenance.
Remote reproduction and review are pending. No merge, publication or KV260.

## Queue integration candidate

Davis authorized local AI-assisted integration, verification and PR preparation.
Server signoff ownership is unchanged. See [release evidence](QUEUED_RELEASE.md)
for the qualified 98a7b69 build, job 2438 and explicit workflow selection.
The integration branch preserves the qualified RTL and physical recipe.
Local checks matched the 12 staged inputs plus info.yaml, all 28 CI archives,
GL and precheck results, the board archive and binary hashes. Infrastructure,
183 software tests, pulse demo, actionlint and Questa STOP/reload passed.
Review integration CI before merging. No new layout or board run during
integration. No submission approval is implied.

## Seven-protocol software stress test on frozen RC1

Local AI-assisted study/seven-rc1 branches directly from f836a72.
It does not include later FPGA or RX study branches. See
[workloads, limits and reproduction](SEVEN_RC1.md) and
[measurements and hashes](SEVEN_RC1_RESULTS.json). All seven bounded
profiles fit 23 to 42 words, with 4,628,640 full-model ticks and
1,290 additional cases. All 186 tests on this branch passed.
The 1-Wire peer exercises presence and read turnaround. New PS/2 device
TX interoperates with the existing receiver. SENT data still require
a new image and NEC needs external carrier modulation. No compliance,
RTL, physical or board claims. Keep RC1 frozen. Next investigate changing
SENT payloads under one program before proposing any ISA work.

## Dynamic SENT software result

Local AI-assisted study/dynamic-sent from cc50188. See [results and
service limits](DYNAMIC_SENT.md). The 50-word image sends two changing
12-bit readings from four preloaded bytes including host CRC. The
63-word image calculates CRC4 and sent 356 changing 24-bit frames
with one atomic three-byte burst per reading. The four-byte TX FIFO,
scratch-pin readback, partial-write failure and single spare word are
the main limits. All 190 model tests passed. Preserve RC1. No RTL,
physical or board work performed. SPI transport timing remains untested.

## Data-dependent transmit timing study

Local Codex implemented and checked the isolated software experiment on
study/data-timing from af3147b. See [comparison](DATA_TIMING.md) and
[image identities and measurements](DATA_TIMING_RESULTS.json). All 196
model tests passed. Proposed P0 edges matched across 1156 paired frames.
Dynamic SENT with local CRC drops from four pins to one at 63 words.
Compact SENT drops from 50 to 38 words. NEC can already use one RC1 pin
with host inversion. WS2812B and DALI gains use separate output features.
Preserve frozen RC1. Revisit just SHIFT/FOLD if single-pin local-CRC SENT
is required. No production changes, RTL work, GDS or KV260 runs.

## Minimal conditional delay study

Local Codex implemented the [isolated model study](MINIMAL_DELAY.md)
on study/minimal-delay from fc6d33c. One MSB FOLD mode yields 59 words
for single-pin, engine-CRC4 SENT and 29 for NEC with four host byte bit
reversals. 1028 SENT and 256 NEC frames matched RC1 pin timing, with
identical SENT FIFO reads. All 201 model tests passed. RX is clobbered,
and real host transport and hardware costs remain open. Preserve RC1.
No RTL, GDS or board work.

## Optional FOLD RTL and matched synthesis

Local Codex owns this isolated RTL and synthesis study on study/fold-rtl.
See [FOLD results and reproduction](FOLD_RTL.md). Production release
selection remains unchanged. RTL 4f60170 defaults off. Questa passed
7661410 compared clocks including 59-word SENT and 29-word NEC.
201 model tests passed. Queue-on paired maps cost +0.1975% area and
no new flops. Both miss ideal 20 ns timing. Reset dominates, with
worse aggregate slack but slightly better PC-to-RX slack. Keep RC1
qualified and separate. No physical run, server or KV260 work.

## Isolated FOLD GDS preparation

Local Codex prepared [fold-gds](FOLD_GDS.md) from da62d60 for Davis to
push. The official 8x4, 20 ns CMOS5L path builds queue plus FOLD without
replaying RC1-specific physical edits. Default elaboration, FOLD pin
timing, full RTL pins, STOP/reload and 201 model tests passed. Awaiting
the fresh layout, precheck and 25 GL shards. RC1 and KV260 remain untouched.

## FOLD timing repair after 51670499066

Local Codex reviewed the failed slow setup and slew reports and prepared
a config-only repair on fold-gds. See [controlled replay](FOLD_TIMING.md).
The 150 um post-GRT wire threshold and 5.5 ns repair margin keep 20 ns
and 8x4. Matched checkpoint setup improved by 2.718 ns with 2.28% more
cell area. SAT equivalence passed. One global antenna violation in each
arm still requires final route review. Davis controls the next GitHub run.
Keep RC1, storage studies and KV260 separate.

## Local optional host storage study on FOLD main

Local Codex owns study/store-rtl on 920f5d6e. Source 4fd1a6d and
[measurements and commands](STORE_RTL.md) cover stopped SPI writes to the
existing 16 bytes and cyclic GET_TX. Serial and parallel pins match. The
selected serialized path needs the protocol_spi three-clock tail contract.
The 23-word pixel loop saves 11 words and the unchanged 59-word SENT
program plays five values repeatedly without host refills. Area +1.323%
versus main. Ideal reset slack worsened. Recommend one opt-in physical
trial after review of main, with a new guarded manifest and GL checks.
Keep the extension default-off and do not promote or push this study as a
release. No qualification, branch changes to main or RC1, board or remote run.
## Isolated host storage GDS candidate

Local Codex prepared store-gds from 7e7cfca on qualified main 920f5d6e.
[Main run 51866173312](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51866173312)
was green. Its results apply to FOLD only. See [the storage study](STORE_RTL.md)
for the serial write contract and matched area and timing risks. Davis
controls publication. No new GDS, GL netlist, KV260 or board run here.

The public ASIC top enables host storage, queue and FOLD. The core
parameter still defaults off. The ordinary ttihp27a CMOS5L action runs
on push to store-gds with viewer deployment skipped. Keep the qualified
FOLD manifest separate. Only the top and core differ among its eleven
physical inputs. Retain the 8x4 footprint, 20 ns clock, 150 um wire repair
threshold, 5.5 ns setup repair margin, SDC, pins and asynchronous reset.

Local preflight from the worktree root

~~~text
python scripts/check_fold_inputs.py --storage
python scripts/workflow.py check
python scripts/workflow.py test-model
python scripts/questa_engine.py
python scripts/questa_engine.py --shard 7
python scripts/questa_engine.py --shard 20
python scripts/questa_engine.py --shard 30
python scripts/questa_reprogram.py
~~~

The guard passed and rejected temporary storage, FOLD, queue and clock
mutations. Yosys 0.33 default elaboration with the six info.yaml sources
in order confirmed both top and core feature bits and ASIC reset.
check -assert reported zero problems and only expected register expansion
warnings. See runs/elab.ys and elab.log. Actionlint passed both workflows.
Infrastructure check and 201 model tests passed. Questa 2023.3 passed
the full pin regression, the three RTL shard entry points and same-instance
STOP/reload. The initial full run exposed stale 7F expectations in byte
packet and autonomous TX benches. Both now check FF. Logs in runs/
include questa-engine-ncpt43rp, questa-engine-65pgnwsd,
questa-engine-wajw1qlr, questa-engine-ype41cpo and
questa-reprogram-revfq0uv.

Require fresh extracted setup and hold, slew, capacitance, fanout, antenna,
DRC/LVS, official precheck and all 25 GL shards from the same submission.
Shard 7 must emit STORAGE PIN CHECK PASSED and FOLD PIN CHECK PASSED
and pass the existing STOP/reload replay. The new test uses SPI alone to
load a 13-word raw byte loop, upload a padded five-byte list, reject an
incomplete commit, duplicate write, FIFO conflict and wrong length, and
check six bytes including wrap twice across STOP/replay. CLEAR must revoke
the list. This short GL target complements the longer SENT and WS2812B
RTL tests. Do not infer physical closure or change the release from these
preflight results.
