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
Verilator headers and generated code. No Vivado or physical result yet.
This is internal P0 monitoring at about 20 MHz. The 50 MHz SENT clock
counts are retained, so external SENT rate compliance is outside scope.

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
