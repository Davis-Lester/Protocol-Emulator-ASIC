# KV260 variable-length CRC16 experiment

This separate codex/byte-crc-kv260 branch carries the extension-enabled
ASIC source from codex/byte-crc-gds and adapts the existing packet fixture.
The fixture explicitly enables byte operations and FPGA synchronous reset.
The previously reviewed job-2435 clock constraints, reset repair and MMCM
placement remain the FPGA baseline. Vivado and physical board evidence are
pending this new build.

The host loads the exact 59-word image over SPI. Independent ROMs use Python
binascii.crc_hqx for request integrity and expected replies. Scenarios cover
lengths 0..16, bad CRC in both bytes, command rejection, length 17/255,
truncation and bad stops at all 21 maximum-request positions, two baud offsets,
receiver pressure, zero/FF/A5 payloads and checker mismatch injection.
The same firmware is reprogrammed over SPI for command two, including its
reply command and CRC constant, then restored, without resetting the ASIC.
Latency is sampled only at the first reply byte of each expected packet.

The generated bundle has a source revision, per-file SHA256 manifest and
outer archive checksum. ECE builds in a fresh extraction, keeps the existing
Vivado timing/DRC/methodology checks, verifies the AArch64 executable, and
copies executable/firmware/checksums together to the headnode. The submit
directory is kv260-byte-crc-submit to identify this experiment.

## Transfer from Windows

Run in PowerShell.

```powershell
$bundle = "C:\Users\Lester\.codex\worktrees\byte-crc-xdc-fix\protocol-emulator-asic\runs\kv260-byte-crc-src.tar.gz"
scp $bundle "$bundle.sha256" davislester@ece-lnx-03:~/
```

## Build on ece-lnx-03

```bash
(
  set -euo pipefail
  cd "$HOME"
  sha256sum -c kv260-byte-crc-src.tar.gz.sha256
  work=$(mktemp -d "$HOME/kv260-byte-crc-build.XXXXXX")
  tar -xzf kv260-byte-crc-src.tar.gz -C "$work"
  bash "$work/kv260-byte-crc-src/fpga/kv260/ece_packet.sh"
)
```

The script verifies source hashes, sources /apps/reconfig/enable, invokes
build.sh packet and transfers the complete submit directory to
ece-b312-recon2.ad.ufl.edu. It records the completed build directory in
~/kv260-byte-crc-last-build.

## Submit on ece-b312-recon2

```bash
(
  set -euo pipefail
  cd "$HOME/kv260-byte-crc-submit"
  sha256sum -c SHA256SUMS
  kv-submit -s ./protocol_demo -b ./protocol_demo.bin 2>&1 | tee packet-job.log
)
```

A passing board run must report 59-word programs, all 14 scenario executions,
the expected mismatches in the injected negative control, zero mismatches in
normal cases and PASS KV260 programmable CRC16 variable packet replies and
recovery. Archive the log and SHA256SUMS together.

## Collect after completion

Run on ece-lnx-03, entering the scheduler job number.

```bash
(
  set -euo pipefail
  read -rp "KV260 job number: " job
  [[ "$job" =~ ^[0-9]+$ ]]
  build=$(cat "$HOME/kv260-byte-crc-last-build")
  root=$(dirname "$(dirname "$build")")
  python3 "$root/fpga/kv260/collect.py" "$build" --job "$job" --output "$HOME/kv260-byte-crc-job-$job-build.tar.gz"
)
```

Transfer the collection archive plus headnode packet-job.log and SHA256SUMS
back for review of timing, DRC/methodology, reset/MMCM diagnostics and exact
submitted binary hashes. The board's functional pass alone leaves physical
build acceptance pending.

Local Codex owns fixture and bundle preparation. User owns ECE build and
scheduler submission. AI assistance adapted the existing source/checker,
host program, packaging and these commands.

## Local verification evidence

runs/kv260-packet-p7e6adda passed all 14 expected scenario executions with
the real host executable, simulated board interface and production RTL.
Every clean case had zero mismatches and fault 00. Negative-control injection
produced 221 mismatches for 221 reply bytes, as required. Reply-start latency
was 1664 fixture clocks. Reloaded command-two and restored command-one images
passed on the same simulated FPGA instance. The reset contract bench passed.

116 software tests and scripts/workflow.py check passed. Retained Tcl
clock/methodology guards passed eight mocked cases and physical-placement
guards passed four mocked cases. These Tcl tests exercise guard logic.
Bash syntax passed after LF normalization. The source packager also normalizes
shell files for transport. The first board simulation caught an omitted
command-two reply literal in the reloaded image. The final generator updates
the accepted command, transmitted command and CRC input together.

Exact tool commands, source hashes, exits and parsed measurements are in
KV260_BYTE_CRC_RESULTS.json. Vivado timing and actual board execution remain
pending the supplied ECE commands.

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

## Constraint-script warning repair

The isolated codex/byte-crc-xdc-fix branch starts from reviewed job-2436
checkpoint 7adeeaf. packet_physical.xdc now contains only set_property LOC
and CLOCK_DEDICATED_ROUTE assignments. Conditional object-count and property
validation lives in check_packet_physical.tcl, executed through the
STEPS.OPT_DESIGN.TCL.PRE implementation hook after link and XDC processing,
and again after open_run impl_1. Both stages require exactly one MMCM, site,
PS output pin and PS output net, plus MMCM_X0Y3 and ANY_CMT_COLUMN properties.
The hook path is absolute, as implementation runs use a separate directory.
See AMD's [Tcl hook documentation](https://docs.amd.com/r/2024.2-English/ug894-vivado-tcl-scripting/Defining-Tcl-Hook-Scripts).

All eight physical guard cases and eight existing clock/methodology guard
cases pass under local Tcl. Tests include absent/ambiguous objects, wrong
LOC and a disabled dedicated route. Structural checks verify declarative XDC
commands, pre-implementation hook ordering and post-route validation wiring.
The repository infrastructure check passes. These are Tcl/configuration
checks. Vivado is exercised by the supplied ECE rebuild commands.
Detailed source hashes and acceptance are in KV260_XDC_FIX_RESULTS.json.

Use the transfer/build/submission commands above with the updated bundle.
The next build must retain the clock, timing, DRC and methodology checks
and clear both Designutils 20-1307 critical warnings. Review the actual new
binary hashes and reports before associating its scheduler job with this
repair. The collected archive should preserve build.log and SOURCE_REVISION.
Local Codex owns this repair; user owns the ECE rebuild and board submission.
AI assistance implemented the declarative constraints and Tcl guard hook.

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
