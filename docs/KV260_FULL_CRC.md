# Full CRC-16 SENT regression and attended KV260 demonstration

RTL baseline 38cb31e6b459d493d30bfd337c1a469901118155. The public ASIC
top is unchanged. The board build selects synchronous FPGA reset, storage,
queue and FOLD. Keep the F3 firmware and executable together. The older F2
storage fixture cannot check the two admission failures.

## Permanent regression

From the repository root, without Python optimization, run in order

~~~text
python scripts/workflow.py test-model
python -m experiments.full_crc.rtl
python -m experiments.full_crc.audit runs/full-crc-4al4ih7v
python -m fpga.full_crc.prepare
~~~

Replace the audit path with the printed RTL run directory. The three new
model tests run automatically under test-model. The five RTL suites use
Questa locally. The last command uses the Windows UCRT64 Verilator setup
and writes a tested source bundle and checksum under a new runs directory.
The cyclic model starts at PLAY. The RTL regression checks actual SPI
transactions. Neither depends on another checkout.

[Program](../experiments/full_crc/sent.asm) SHA-256 over 64 big-endian
24-bit words is 277e2cde583fbfd672d7591174e99f946bd5dfc437ac0d5fc8d2d24a62569922.
Use wire(values) from experiments.full_crc.study, load and PLAY cyclically.
One to four samples, singleton duplicated, zero-seeded CRC-16/XMODEM
residue across the full list. The two skipped check bytes are at offsets
-5 and -1. Validate shape on the host. The image relies on empty RET
and the nonwrapping PC past word 63. Changing the tail can break rejection.

## Local evidence

204 model tests passed. Questa 2023.3, nominal 20 ns, no PDK. The five
suites and audit passed over 13,772,490 clocks and 13,649 SPI requests.
All 1,184 negative trials kept outputs released, including all 288
one-bit errors, 384 sampled pairs, 510 isolated residue-byte errors and
two smoke cases. Verified 69 frames, every CRC4 value, 22 interrupts and
four deliberately altered trace controls. A deliberate four-bit CRC
collision passed as expected. See runs/full-crc-4al4ih7v/report.json
and runs/audit.log for commands, hashes, exit codes and scoreboard totals.

The board driver and capture fixture passed Verilator 5.026 simulation
in runs/full-crc-fpga-g9d1w1mf. The build emitted compiler warnings in
Verilator headers and generated code.
This is internal P0 monitoring at about 20 MHz. The 50 MHz SENT clock
counts are retained, so external SENT rate compliance is outside scope.

## Job 2442 review

Davis ran kv-submit on kv260-08 with the F3 fixture and capability FF.
Local Codex checked Downloads/kv260-job-2442 against the prepared archive,
the submitted hashes and the local driver simulation. The results from
the capability line through PASS matched exactly. At 19.986 MHz, high
residue fault 0x93 at PC 13 took 109 ticks. Low residue fault 0x02 at
PC 64 took 108. Both reported zero edges and zero drive. After recovery
and again after STOP, the driver checked 80 edges over four frames with
correct CRC4 and first timestamp 2955. No reupload was needed for replay.

Vivado 2025.2.1 build 6403652, xck26-sfvc784-2LV-c, packet profile,
build exit 0. Both timing summaries and build log agreed. Setup slack
+38.621 ns and hold +0.013 ns across 7,115 endpoints, zero total negative
slack, pulse-width slack +2.000 ns. No unconstrained internal endpoints
or clockless registers. MMCM_X0Y3 and 49.990 ns clock ancestry passed.
All 6,285 routable nets routed, zero routing errors, DRC or methodology
findings. No critical warnings or errors found. Ordinary warnings included
generated IP connectivity, multiple clocks, GPIO overrides, reset activity
in power estimates and Tcl hook packaging. The physical hook ran and is
in the verified source bundle. Retain the bundle for reproduction.
Recheck the narrow 13 ps AXI GPIO hold path on any rebuild.

The complete fixture used 3,795 CLB LUTs (3.24%) and 2,664 registers
(1.14%), zero BRAM, URAM or DSP. The increase over job 2441 of 52 LUTs
and one register includes a different capture fixture.

All 88 collection hashes passed. The submitted manifest matches the build
manifest, both archived binaries match those hashes and the firmware
matches the routed wrapper BIN. All 23 source entries plus the manifest
reproduced from fixture commit ef5b5aa9c30c8d7e77a8ebe1f237747b27deff94.
The six staged RTL files match 38cb31e, with queued_transfer renamed .sv.
The returned image matches the 64-word digest above. This verifies source
and artifact identity without a separate Vivado rebuild.

~~~text
c33cae4bbb6246bd3d5f1cb831af0e0125538ff6ce4b946c9bb6268217de405b  protocol_demo
96d7403bf1f0b6479b59dd62b342f75fb52f94923d0eba1d04c80e06f479c47c  protocol_demo.bin
2897f1bdebe972f6d380fdfa7f9b9491f6af25393595f654f8acdcb931c6c56d  kv260-job-2442-build.tar.gz
27cc67367c554f5992b669f530af4b202b17dc94474ec2f7a72c6ab215ccb0ef  full-crc-job.log
~~~

## Attended steps

PowerShell from the study worktree

~~~powershell
Set-Location "$HOME\Documents\Codex\full-crc-kv260\runs"
scp .\kv260-full-crc-src.tar.gz .\kv260-full-crc-src.tar.gz.sha256 davislester@linux.ece.ufl.edu:~/
ssh davislester@linux.ece.ufl.edu
~~~

ECE compute server

~~~bash
(
  set -eo pipefail
  cd "$HOME"
  sha256sum -c kv260-full-crc-src.tar.gz.sha256
  d=$(mktemp -d "$HOME/kv260-full-crc-build.XXXXXX")
  tar -xzf kv260-full-crc-src.tar.gz -C "$d"
  cd "$d/kv260-full-crc-src"
  cat SOURCE_REVISION
  bash fpga/kv260/ece.sh
)
~~~

The source archive SHA-256 is
244750d94cf208e5fb9c42856d9c01cd9b29667aed008e3d877e3547c654889c.
The script verifies the bundle, enables the ECE environment, builds and
transfers to recon2. Wait for Build preserved. Never submit stale files
after a failed build. Compare the two printed hashes with recon2.

~~~powershell
ssh davislester@ece-b312-recon2.ad.ufl.edu
~~~

On recon2

~~~bash
(
  set -euo pipefail
  cd "$HOME/kv260-full-crc-submit"
  sha256sum -c SHA256SUMS
  cat SHA256SUMS
  kv-submit -s ./protocol_demo -b ./protocol_demo.bin 2>&1 | tee full-crc-job.log
)
~~~

Expect FF and 64 words, hex fault 93 at PC 13 after 109 ticks and
02 at PC 64 after 108 ticks. Both must show zero edges and no drive.
The driver clears and uploads a valid pair, then stops and replays it
without a new upload. Each run must check all 80 transitions for
123456, ABCDEF, 123456, ABCDEF. The first timestamp is 2955 measured
from running, equivalent to instruction-relative index 2954.
Require PASS KV260 full CRC16 SENT.

On ECE Linux before rebuilding

~~~bash
(
  set -euo pipefail
  read -rp "Job number: " j
  [[ "$j" =~ ^[0-9]+$ ]]
  b=$(cat "$HOME/kv260-full-crc-last-build")
  python3 "$b/../../fpga/kv260/collect.py" "$b" --job "$j" --output "$HOME/kv260-job-$j-build.tar.gz"
)
~~~

PowerShell for evidence return

~~~powershell
$j = Read-Host 'Job number'
$d = New-Item -ItemType Directory -Force "$HOME\Downloads\kv260-job-$j"
scp "davislester@linux.ece.ufl.edu:~/kv260-job-$j-build.tar.gz" $d.FullName
scp davislester@ece-b312-recon2.ad.ufl.edu:~/kv260-full-crc-submit/full-crc-job.log davislester@ece-b312-recon2.ad.ufl.edu:~/kv260-full-crc-submit/SHA256SUMS $d.FullName
Get-FileHash "$($d.FullName)\kv260-job-$j-build.tar.gz"
~~~

## Functional gate replay of the CRC-16 SENT image

This local check uses [GDS run 51892101097](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51892101097),
artifact 17893989347 from 142a12e. The 11 ASIC inputs are identical to
merged main a117d3c. Only the routed Verilog from the tt_submission
subdirectory is compiled alongside the CMOS5L functional models and the
bench. No ASIC RTL files from the ZIP are compiled.

To reproduce, use Python with assertions enabled and Questa on PATH.
Use the exact archived ZIP and a directory containing sg13cmos5l_udp.v
and sg13cmos5l_stdcell.v (hashes pinned in [the driver](../experiments/full_crc/gl.py)).
Keep the cell models and archive outside version control. Set $rtl to the
directory printed by the full RTL run. Supply $zip and $models as paths.

~~~powershell
python scripts/check_fold_inputs.py --storage
python -m experiments.full_crc.rtl
python -m experiments.full_crc.audit $rtl
python -m experiments.full_crc.gl $zip $models $rtl
~~~

The last command regenerates all five suites, requires identical vectors
and compares the ordered event logs to RTL. It scores the gate trace with
the software model and SENT waveform checker. It also checks every SPI
reply, storage write, fault, PC and output release in the bench. The
mapped monitor observes entry into REPLY (all three retained phase bits
low) and reads the registered response after the acceptance edge.
It samples the payload before the shift. The original SPI acceptance
cycle assertion is retained. These internal names and encodings are
specific to this netlist. Do not reuse them on a different layout.

Use report.json in the printed GL directory for exact source and model
identities, command arguments, exit codes and group results. Require
passed=true and all five groups. This is functional simulation at 20 ns
without SDF. Physical timing remains covered by the original routed STA.
