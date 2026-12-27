# KV260 F4 single-bitstream demonstration

This test replays the [four program loads](PROTOCOL_SWAP.md) from an
ARM executable. The fixture has no protocol program ROM. The driver
uploads 31,075 peer tokens to FPGA memory while the engine is held in
reset. One start releases the engine after the six initial reset clocks.
The fixture clocks the host SPI pins and UART peer, loops P4 back to P5,
and captures changes in running state, OE and driven values. The engine
remains selected and out of reset through all four loads. The operator
uses a fresh job for each demonstration.

The executable checks F4, the measured 19.6 to 20.4 MHz clock range, the
upload count, 14,304 MISO bits including capabilities FF, faults, elapsed
clocks and all 228 captured state transitions. It deliberately mutates
one captured state per phase to exercise its comparator. The saved gate
trace supplies pin expectations. Running transitions follow START, STOP
and the NEC model HALT. Internal memory, queue retirement and loopback
data were inspected in simulation. This FPGA fixture observes public
signals only. The sample clock scales the original 50 MHz intervals by
about 2.5. This is an internal digital demonstration, without a physical
UART peer or IR carrier.

## Local reproduction

From study/kv260-swap use Python with assertions enabled and the Windows
UCRT64 Verilator setup. Supply the passing gate directory from Task 2.

~~~powershell
python -m fpga.swap.prepare ../protocol-swap-gl/runs/swap-gl-h52uu_hw
~~~

The archive is source-only. SOURCE_REVISION identifies base 0d47d21.
BUNDLE_SHA256SUMS identifies the staged files including the F4 wrapper,
generated images and checker. Keep the exact archive paired with the
build. The simulator also inverts the expected final capability bit in a
separate run. Require FAIL at cycle 774 in negative.log and a positive
PASS in simulate.log. No injection is present in the Linux transport.

## Attended ECE run

Transfer kv260-swap-src.tar.gz and its .sha256 file to the ECE home
directory. Use a fresh extraction on linux.ece.ufl.edu.

~~~bash
(
  set -eo pipefail
  cd "$HOME"
  sha256sum -c kv260-swap-src.tar.gz.sha256
  d=$(mktemp -d "$HOME/kv260-swap-build.XXXXXX")
  tar -xzf kv260-swap-src.tar.gz -C "$d"
  cd "$d/kv260-swap-src"
  bash fpga/kv260/ece.sh
)
~~~

Wait for Build preserved. The helper runs the existing Vivado timing
checks, rejects critical warnings and transfers the pair to recon2.
Copy the printed Submit directory name. On ece-b312-recon2 use

~~~bash
(
  set -euo pipefail
  read -rp 'Submit directory name: ' dir
  [[ "$dir" == kv260-swap-submit-kv260-build-?????? ]]
  cd "$HOME/$dir"
  sha256sum -c SHA256SUMS
  cat SHA256SUMS
  kv-submit -s ./protocol_demo -b ./protocol_demo.bin 2>&1 | tee swap-job.log
)
~~~

Require cycles=3980576 samples=14304 events=228 first_error=0 and
PASS KV260 single-bitstream protocol swap. Preserve swap-job.log and
SHA256SUMS from that directory. On the build server collect the reports
before building again.

~~~bash
(
  set -euo pipefail
  read -rp 'Scheduler job number: ' job
  [[ "$job" =~ ^[0-9]+$ ]]
  build=$(cat "$HOME/kv260-swap-last-build")
  cd "$build/../.."
  python3 fpga/kv260/collect.py "$build" --job "$job" --output "$HOME/kv260-job-$job-build.tar.gz"
)
~~~
