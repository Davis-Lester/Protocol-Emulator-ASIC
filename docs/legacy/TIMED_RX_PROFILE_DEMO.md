# Timed RX profile switch on the job 1847 bitstream

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

The demo programs the job 1847 bitstream once. It first runs standard 8N1
near 115,200 baud on P2, then loads a 13-word program that produces inverted
5N1 on P1 at 3,125 baud at 20 MHz. The new program drives an idle-low line
and transmits the complemented low five bits. The host changes the RX
configuration over SPI, reads the received bytes, and restores 8N1 on P2.
Both profiles loop the transmitting pin back to a receiver input inside
the FPGA. During the inverted profile the fixture holds P2 at replay
idle. The fixture's separate 8N1 monitor also checks the first profile.
The engine uses STOP and SPI reloads between profiles.

The stream test primes the TX FIFO, receives 64 frames and replenishes
the TX FIFO as it reads. Throughput uses the elapsed time between the
first and last completed SPI reads. The maximum interval between completed
reads is reported separately. Each inverted frame takes 44,800 clocks.

The pause test sends four consecutive frames per trial. After draining
the first byte, the host waits for a measured interval before its next
status poll and then drains the remaining bytes. The status poll and
first read add service latency after the reported pause. Every trial
checks byte ordering, overflow status and STOP cleanup. The longest
passing and shortest overflowing observed pauses are workload
measurements and can vary with host scheduling and SPI transaction time.

## Local results

The engine model checked P1 output and drive enable for every cycle of
four contiguous inverted frames. The Verilator 5.026 simulation of the
job 1847 fixture ran the same C++ demo used by the Arm application.

| Check | Simulation result |
| --- | --- |
| 8N1 → inverted 5N1 → 8N1 | Passed |
| Inverted stream | 64/64 frames at 446.31 frames/s |
| Longest read completion interval | 2,342 µs |
| Longest tested pause that passed | 5,600 µs, all three trials |
| Shortest tested pause that overflowed | 6,720 µs, all three trials |

The 7,840 µs pause also overran in all three trials. Every overflowing
trial preserved the first three bytes in order. Local logs, commands and
source hashes are under `runs/timed-rx-profile-sim`. Board measurements
for this host executable are pending.

## Run on KV260

On the ECE build host, extract the source bundle and run from its root.
The script verifies the original bitstream hash and compiles the Arm
executable with GCC.

```bash
source /apps/reconfig/enable
bash fpga/kv260/build_timed_rx_demo.sh \
  ~/kv260-timed-rx-build.9MtGsT/kv260-timed-rx-a65ecd9/runs/kv260-build-WpAGMy/protocol_demo.bin
```

Transfer the printed build directory's `timed_rx_profile` and
`timed_rx_profile.SHA256SUMS` to `~/kv260-timed-rx-a65ecd9-submit`
on the headnode, where job 1847 left `protocol_demo.bin`.

```bash
cd ~/kv260-timed-rx-a65ecd9-submit
set -o pipefail
sha256sum -c timed_rx_profile.SHA256SUMS &&
  kv-submit -s ./timed_rx_profile -b ./protocol_demo.bin 2>&1 | tee timed-rx-profile-job.log
```

The pass marker is `PASS KV260 timed RX profile switch on one bitstream`.
