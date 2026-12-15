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
$bundle = "C:\Users\Lester\.codex\worktrees\byte-crc-kv260\protocol-emulator-asic\runs\kv260-byte-crc-src.tar.gz"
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
