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

## Job 2443 review

Davis ran build YtCP1r on kv260-05. The downloaded swap-job.log records
one firmware programming event, F4 at 20.003 MHz, capabilities FF,
64/29/47/64 words, 3,980,576 clocks, 14,304 SPI samples, 228 transitions,
first_error=0 and four rejected comparator mutations. The matched trace
covers the two initial SENT frames, NEC envelope, malformed packet
silence, six-byte valid UART reply, FB on MOSI with eight overlapping
sample edges and three final SENT frames. This is internal peer evidence.
The board does not independently expose the queued receive register.

| Evidence | SHA-256 |
|---|---|
| Collected archive | 4df541d855326fef20295231093a03694a49926a76445c970efddbdca3e8daa3 |
| F4 source archive | 960b9fbfa057c2d5ae1d009d3d15d7e6ea39629469c8e3aa84763fcd30be72f2 |
| protocol_demo | 7b6797f98da10ca607fb62b32cf1e89a25d738994b5a16be8dbffce4c0cf6a94 |
| protocol_demo.bin | beaf612d505be2c8cf2f156855cf5a8b8b67975b1400c9f2439a21aef76eef96 |

Local Codex verified all 88 collection entries under Downloads/kv260-job-2443.
The build and submit manifests and the pasted submission hashes match the
AArch64 executable and firmware. The implementation output design_1_wrapper.bin
is byte-identical to protocol_demo.bin. Regeneration at fixture 772d59b
using the qualified gate trace reproduced all 24 source archive members.
The archived manifest, wrapper, header, cases, XDC and SOURCE_REVISION
match that bundle. SOURCE_REVISION identifies the pre-fixture baseline
0d47d21b24b805cc5ba14fdbbcfeb9e4c952407c. This establishes consistency
with the submitted files via the scheduler log and hashes. No independent
readback of programmed FPGA configuration was performed.

The ECE packet build exited 0 with Vivado 2025.2.1 and GCC 13.4.0.
Both physical placement and clock ancestry guards passed. The routed
clock period was 49.990 ns. Both timing summaries agree on setup
+37.091 ns and hold +0.023 ns across 9,093 endpoints. The narrowest
hold path is inside AXI interconnect. Pulse-width slack was +2.000 ns.
No failing endpoints, negative slack totals or unconstrained internal
endpoints. Full wrapper usage was 4,189 LUTs (3.58%), 2,774 registers
(1.18%), 15 block RAM tiles (10.42%), one MMCM and zero DSPs.

The 43 logs, journals and reports contained no critical warnings or
errors. Routed DRC and methodology reported zero checks found.
Noncritical WARNING::74 flagged the device name before write_bitstream.
Vivado selected kv260_som 1.4 and xck26-sfvc784-2LV-c, completed
write_bitstream and the scheduler ran the matching firmware. The warning
remains unresolved. Power 33-332 limits confidence in estimated power.
No power or external line-rate claim is made. Local review records are
runs/review2443.py and runs/review2443.log.
