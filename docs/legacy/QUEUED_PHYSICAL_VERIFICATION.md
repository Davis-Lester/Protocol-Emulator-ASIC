# Queued design physical and gate-level verification

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

The isolated timing investigation qualifies the saved candidate from queue RTL
`2ec5b6708d47329208803b32b72630b7b5c99056`. It measures the physical feasibility
of programmable UART/SPI overlap. Local Codex executed these checks with user
authorization. Server signoff ownership is unchanged. The qualified main fallback
remains `4ef86139834e754ab8f5b9796c3df81aee0739d9`.

The candidate includes the buffer/NOR ECO, sizing of 78 cells, legalization and
routing saved in `runs/seed10/full`. RTL cycle behavior was preserved by the
previous arbitrary-state mapped equivalence proof and negative control. These
ECOs currently reproduce through the saved scratch checkpoint scripts. They have
not been integrated into a clean source-to-layout release flow.

## Physical identity and timing

The pinned image is LibreLane 3.1.0rc1 at
`ghcr.io/librelane/librelane@sha256:d90af780ed57005a767946aeb1f354a19c93097cfa09f31c09140146cf096701`,
with OpenROAD `lln-26.4.post5` and CMOS5L PDK revision
`e73adb4045731ddec21634146d536380057f6a26`. The clock remains 20 ns and
footprint remains 8x4. `runs/seed10/verification-inputs.json` pins the GDS,
netlist, ODB, DEF and SDC hashes. Primary GDS SHA256 is
`00d9f3a2e2099ce64c4b9f1b7a8ed530f1313a57d30147322d2d535220e31436`.

The saved routed checkpoint is under
`runs/seed10/gds-full/design/enabled/runs/TIMING`. Extraction and post-PNR STA
completed before this verification continuation. Worst setup is +0.750632 ns,
fast hold +0.1909 ns, with zero setup/hold TNS and no max cap/slew violations.
Router DRC and antenna violations are zero. Five unused inputs are disconnected,
with zero critical disconnected pins. These results replace the older queued
-1.276192 ns setup result for this exact candidate.

## Gate-level results

All 25 existing shards passed with Questa Intel Starter 2023.3 using the routed
fill-insertion netlist and the pinned CMOS5L functional cell/UDP models. This is
functional gate simulation without SDF delay annotation. Extracted STA provides
the separate timing assessment. Logs, commands and exits are in
`runs/seed10/gl/result.json`. The simulator needs one session at a time.

The scratch test copies change only capability expectations from 0x1f to 0x3f
for the enabled queue feature, in packed serial and both CRC benches. Initial
failures identified those outdated expectations. No response bits were masked.
Independent byte, protocol and pulse checks were retained. Warnings concern the
20 known dummy clock-load cells with intentionally unused output ports.

The additional mapped 45/47-word same-instance STOP/reload replay passed in
`runs/gl-reprogram-l57v5cxs/report.json`. Both phases returned the exact UART CRC
reply and rejected malformed CRC traffic. Only the forwarding program produced
SPI, transferring payload 0xfb with loopback. Eight sampling edges overlapped
UART, and four UART bytes completed before SPI drained. No reset or deselection
occurred during the swap. STOP-to-START downtime was 57682 clocks. Wrong UART,
SPI-edge and reset trace controls all failed as expected.

The mapped harness uses retained named register probes for PC, receive data,
configuration and queue counts. Completion observation is specific to each
program's address map. The initial observer incorrectly treated the 45-word
recovery address as a completion and was corrected. Optimized-away timed RX flag
and TX drain observations are not checked directly in this mapped replay.
External silence, release, no-host-assistance, exact timing, CRC, loopback,
overlap, remaining count/busy probes and lifecycle checks were retained.
The original RTL regression retains the full internal assertions.
An initial simultaneous simulator launch failed license checkout, and broad
signal visibility timed out. The successful run uses only referenced probes.

## Physical checking

KLayout DRC completed with exit zero and zero violation items in the raw
`KLAYOUT_DRC/01-klayout-drc/reports/drc.klayout.lyrdb` report. Its parsed metric
is also zero. It uses the installed CMOS5L deep-mode rule deck. This separate
continuation intentionally omitted Magic, so its missing Magic metric warning
does not describe the independent Magic run.

Magic DRC and LVS completed with exit zero in 83 minutes. Magic's raw report
has COUNT 0, with zero illegal overlaps. Netgen reports that circuits match
uniquely, comparing 33367 devices and 33367 nets on each side. All parsed
LVS difference, unmatched device/net/pin and property failure counts are zero.
The official Netgen setup treats standard cells as black boxes. This qualifies
cell connectivity without comparing each cell's internal transistor layout.
The five disconnected pins are the previously identified unused inputs.

The manufacturability report passes antenna, DRC and LVS. It warns that KLayout
DRC is missing from that continuation's metrics, because KLayout ran separately.
The separate raw KLayout report and its parsed zero count were verified directly.
The reciprocal missing Magic metric warning in the KLayout-only continuation
likewise does not invalidate the separately completed Magic check.
Magic is 8.3.706, KLayout 0.30.14 and Netgen 1.5.333. A standalone Netgen version
probe printed its version and then rejected the unsupported -version argument.
The actual LVS command completed successfully and its report was inspected.

## Evidence and limits

`runs/seed10/verify_signoff.py` rechecks saved physical input hashes, all 25
shard statuses, queued replay artifact hashes, its negative controls and raw
KLayout DRC. Launch scripts record exact commands and bounded exits. Raw files
remain ignored. This AI-assisted local verification does not include official
Tiny Tapeout precheck, remote CI or a KV260 run. No publication or merge occurred.

The final evidence inventory verified 1349 saved file hashes. Three Linux XML
report links cannot be opened by Windows. check_links.py verified their targets
and SHA256 values inside the pinned image, recorded in linked-reports.json.
No required DRC/LVS report was left unread because of these links.
