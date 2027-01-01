# Autonomous timed RX hardware test

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

This KV260 profile instantiates the autonomous RTL from 40c9e3d and an
independent FPGA UART peer. Local Codex owns fixture and host development
on local/kv260-autonomous-rx. The test runs through the ASIC host SPI
interface and uses internal P2 RX and P1 TX connections.

The host loads and starts each program, enables the peer, then waits
10 ms without host SPI transfers. The peer sends three requests A5, 11
and A5, decodes the UART responses and checks byte values and stop bits.
The host then checks the completed reply count, peer error flag, engine
fault and legacy FIFO counts. It verifies engine ownership rejects host
reads, and STOP flushes RX and returns host ownership.

| Case | Peer behavior | Expected chip outcome |
| --- | --- | --- |
| Dynamic echo | 174 clocks/bit, three requests | A5, EE, A5 replies |
| Reloaded fixed reply | 177 clocks/bit, same requests | 5A, EE, 5A replies |
| Bad stop | One request with low stop | Fault 0x81, zero replies |
| Bounded timeout | Silence | Fault 5, zero replies |
| Overflow | Three frames while program waits 65,535 clocks | Fault 0x82, zero replies |
| Reset recovery | Reset during first request, reload and retry | Three correct replies |
| Monitor self-test | Deliberately corrupt one sampled bit in each reply | Peer error asserted |

The dynamic and fixed reply cases change only the program on the same
configured FPGA. Each case resets the emulator and peer before loading.
The two UART peers share the 20 MHz FPGA clock. The fixed-reply sender's
177-clock period exercises a different input bit interval. External
electrical interoperability and independently drifting oscillators need
additional hardware measurements.

## Build and run

Source the normal ECE reconfigurable-computing environment, then run
bash fpga/kv260/build.sh autonomous from this source tree. The build
generates autonomous_images.hpp from the checked assembler, compiles
the AArch64 host, and runs Vivado for the KV260 design. Its standard
timing and utilization reports and binary hashes are saved in the
printed runs/kv260-build directory.

Use a fresh source directory when building so that the generated build
directory can be selected unambiguously. Copy protocol_demo,
protocol_demo.bin and SHA256SUMS to a dedicated headnode submission
directory. Verify SHA256SUMS there and run
kv-submit -s ./protocol_demo -b ./protocol_demo.bin, saving all output.

The fixture signature begins with A. The final acceptance marker is
PASS KV260 autonomous timed RX command/reply. All six ordinary case
markers and the deliberately injected reply-error detection must precede
it. The host measures the engine clock and requires 19.6–20.4 MHz.

Use fpga/kv260/collect.py with the actual generated build directory and
the new job number to archive the build. Compare the saved binaries to
the hashes taken on the headnode. The collector includes the generated
autonomous_images.hpp.

## Verification boundary

All six functional cases and the monitor self-test passed locally with
Verilator 5.026 and GCC 14.2. Reproduce on a Linux Verilator installation
from the repository root with the following commands.

```bash
out=runs/autonomous-local-sim
mkdir -p "$out"
python3 fpga/kv260/autonomous_images.py > "$out/autonomous_images.hpp"
verilator --cc --exe --build --top-module kv260_autonomous --Mdir "$out/obj" \
  -CFLAGS "-DKV260_AUTONOMOUS -DVL_TIME_CONTEXT -I$PWD/$out" \
  fpga/kv260/kv260_autonomous.v \
  src/protocol_emulator.v src/protocol_spi.v src/protocol_core.v src/timed_rx.v \
  src/usb_hid_device.v src/usb_ls_device.v src/usb_ls_rx.v src/usb_ls_tx.v \
  src/usb_report_spi.v src/rmii_mac.v src/rmii_packet_spi.v \
  "$PWD/fpga/kv260/sim_main.cpp" "$PWD/fpga/kv260/autonomous_demo.cpp"
"$out/obj/Vkv260_autonomous"
```

Local simulation runs the same C++ host against the RTL fixture at its
GPIO boundary. It excludes Linux MMIO, Zynq vendor IP, Vivado placement
and routing and scheduler execution. Physical board results remain
pending. The simulation log and input hashes are saved under
runs/autonomous-fixture-sim.
