# KV260 protocol demos

The [programmable packet demonstration](../../docs/KV260_PACKET.md) uses
`bash fpga/kv260/build.sh packet` for the 35-word checked two-byte reply
program, malformed-packet recovery, latency measurements and program reload
on one bitstream.

The [autonomous timed RX test](../../docs/KV260_AUTONOMOUS_RX.md) uses
`bash fpga/kv260/build.sh autonomous` for independent UART requests,
program-controlled replies, malformed traffic and recovery checks.

## Packed serial and program reload demo

Use `bash fpga/kv260/build.sh packed` on the ECE build host. The build
prints the executable and bitstream transfer commands. The
[readiness plan](../../docs/SERIAL_V2_READINESS.md) lists the scheduler
command and per-case acceptance criteria.

To run the demo locally with Verilator:

```sh
out=runs/verify-kv260-packed
mkdir -p "$out"
python3 fpga/kv260/packed_images.py > "$out/packed_images.hpp"
verilator --cc --exe --build --top-module kv260_packed --Mdir "$out/obj" \
  -CFLAGS "-DKV260_PACKED -DVL_TIME_CONTEXT -I$PWD/$out" \
  fpga/kv260/kv260_packed.v fpga/kv260/kv260_swd_peer.v \
  src/protocol_emulator.v src/protocol_spi.v src/protocol_core.v src/timed_rx.v \
  src/rmii_mac.v src/rmii_packet_spi.v src/usb_report_spi.v src/usb_hid_device.v src/usb_ls_*.v \
  "$PWD/fpga/kv260/sim_main.cpp" "$PWD/fpga/kv260/packed_demo.cpp"
"$out/obj/Vkv260_packed"
```

## Internal 10 Mb/s Ethernet RMII demo

On the ECE development server, source `/apps/reconfig/enable` and run
`bash fpga/kv260/build.sh rmii` from the source tree. The build uses a
50 MHz reference clock and prints SCP commands that stage
`ethernet_rmii_demo` and `ethernet_rmii_demo.bin` on the headnode.

```sh
kv-submit -s ./ethernet_rmii_demo -b ./ethernet_rmii_demo.bin
```

The Arm program sends commands over the same SPI pins as the ASIC.
The internal PHY peer checks all 5,440 clock samples of a maximum-size
prototype TX frame and sends a separate frame during transmission.
The demo checks TX staging and overflow, RX seek and readback, the
occupied-slot drop, corrupt FCS rejection, reset during RX, and switching
between RMII and the programmable engine. It prints
`PASS KV260 internal Ethernet RMII/SPI` only after those checks pass.
An external PHY and cable are a separate hardware test.

Run the same Arm demo logic locally against the fixture's GPIO interface.

```sh
out=runs/verify-kv260-rmii
mkdir -p "$out"
verilator --cc --exe --build --top-module kv260_rmii --Mdir "$out/obj" \
  -CFLAGS "-DKV260_RMII -DVL_TIME_CONTEXT" \
  fpga/kv260/kv260_rmii.v fpga/kv260/kv260_rmii_peer.v \
  src/protocol_emulator.v src/protocol_spi.v src/protocol_core.v src/timed_rx.v \
  src/rmii_mac.v src/rmii_packet_spi.v src/usb_report_spi.v src/usb_hid_device.v src/usb_ls_*.v \
  "$PWD/fpga/kv260/sim_main.cpp" "$PWD/fpga/kv260/rmii_demo.cpp"
"$out/obj/Vkv260_rmii"
```

## Internal USB low-speed HID demo

Use `bash fpga/kv260/build.sh usb` in the ECE development environment.
This profile builds a 24 MHz FPGA fixture with the USB packet engine in
HID mode, a synthesizable device controller, and a scripted host. All USB
signals stay inside the FPGA. The Arm executable uses the scheduler-staged
firmware and the existing `kv260-mmio` mapping. The build prints two SCP
commands that use distinct USB filenames on the headnode.
The build generates the checked host ROM with Python 3.10 or later.

```sh
kv-submit -s ./usb_hid_demo -b ./usb_hid_demo.bin
```

The host ROM records timed line symbols, expected device drive and release,
and application report changes from five checked HID scenarios. The device
controller handles SETUP, descriptor segmentation, address and configuration
changes, endpoint halt, GET_REPORT and idle timing in hardware. It receives
only the host line and application report. The monitor checks each clock
against the expected reply. Test cases cover reset, address preemption,
enumeration, report polling, lost ACK retries, malformed status and halt
recovery. The build log maps ROM word offsets to each scenario.

The Arm program measures the clock, requires detection of an injected
line error, resets the fixture and runs the clean trace to completion.
Successful board output ends with
`PASS KV260 internal USB low-speed HID enumeration and reports`.
This fixture exercises digital behavior with a common clock. PC host
enumeration, external clock tolerance and USB electrical behavior require
separate hardware measurements.

For a local simulation with a Verilator toolchain:

```sh
out=runs/verify-kv260-usb
mkdir -p "$out"
python3 fpga/kv260/usb_vectors.py "$out"
verilator --cc --exe --build --top-module kv260_usb --Mdir "$out/obj" \
  -I"$out" -CFLAGS "-DKV260_USB -DVL_TIME_CONTEXT" \
  fpga/kv260/kv260_usb.v src/usb_hid_device.v \
  "$out/usb_peer_rom.v" src/usb_ls_*.v \
  "$PWD/fpga/kv260/sim_main.cpp" "$PWD/fpga/kv260/usb_demo.cpp"
"$out/obj/Vkv260_usb"
```

## UART and SWD fixture

One frozen emulator sends a byte using its FIFO UART program. A separate 8N1 receiver captures it. The Arm application then loads the UART receive program over the same SPI interface, triggers the peer to replay its captured byte, and compares FIFO readback. The FPGA stays configured throughout. The four patterns are 96, 00, FF and 53 (hex). The internal peer exercises logic on the board without external wiring.

After UART, the same FPGA fixture connects P3/P2 to a single-drop SWJ test peer. GPIO control bit 5 selects this peer and bits 8:6 select OK, WAIT once, persistent WAIT, FAULT, or corrupt parity (0 through 4). Engine and peer reset between cases. Each case loads the existing 64-word SWJ image over SPI. The peer checks the initial clocks, selection key, DPIDR request, pin ownership and recovery clocks. Only WAIT triggers a retry, using the direct SWD image, with three total attempts allowed. The application checks the target's completed transaction count and requires DPIDR 0x2BA01477 on success. A final A6 UART echo verifies switching back. The peer is internal to the FPGA.

The burst-capable build starts with a P1 feedback program. The host checks
four-byte echoes, FIFO wraparound, invalid lengths, full and empty rejection,
a partial TX request and an interrupted RX reply. It prints
`PASS KV260 FIFO bursts` before running the UART and SWD cases. Job 1798 is
the earlier UART and SWD checkpoint.

The timed RX build also loops P1 TX back to P2 without changing the program
while it runs. The independent fixture monitor checks the last of three TX
bytes, and the new SPI commands read the first two bytes from the timed RX
FIFO, observe overrun on the third, and verify that STOP clears the queue.
The additional pass marker is `PASS KV260 timed RX during UART TX`.

On the ECE development server, extract the source archive, source `/apps/reconfig/enable`, and run `bash fpga/kv260/build.sh` from its root. Use UF's Vivado 2025.2.1 with KV260 board support and the AArch64 Linux compiler. If the compiler has another name, set CXX to its path. Each build creates a fresh directory under runs with the log, timing and utilization reports, and the two scheduler inputs. The script prints the transfer command on success.

On the headnode run `kv-submit -s ./protocol_demo -b ./protocol_demo.bin` from the directory holding those files. The scheduler stages the firmware and sets KV260_FIRMWARE_NAME. Before mapping registers the application writes that name to FPGA Manager, checks for operating state, and discovers the UIO device named kv260-mmio at 0xA0000000. This follows the supplied Lab 2 Board.cpp startup sequence. The processing system supplies a fixed platform clock. The clock wizard expects approximately 100 MHz PL0 and derives approximately 20 MHz, which the application measures before sending SPI commands.

Success requires all four peer captures and engine readbacks to agree, both FIFOs to empty, all five SWD outcomes and attempt counts to match, and the final A6 echo to print before `PASS KV260 UART/SWD/UART`. The Verilator test uses the same C++ transaction code at the AXI GPIO channel boundary. Local simulation excludes the vendor IP, Linux memory mapping, and board clock setup.

[UF board project](https://eel5721-reconfigurable-computing.github.io/documentation/software/vivado/vivado-kv260-project.html) Ã‚Â· [UF scheduler](https://eel5721-reconfigurable-computing.github.io/documentation/kv260-cluster-headnode/kv260-cluster-headnode.html)
