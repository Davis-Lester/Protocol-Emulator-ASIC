# Packed serial v2 readiness and hardware test plan

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

## Local results

The v2 assembler supports SERIAL, BRRX and BRPARITY with labels, operand
validation and disassembly. The existing assembler entry point selects
ISA v1 unless given `--isa 2`. The loader probes capability, stops and
clears the engine, configures timing, verifies ISA v2, commits the image,
and checks terminal status before reading a finite result. This prevents
a parity trap from being mistaken for a successful read with data in the
FIFO.

The packed KV260 profile uses one 20 MHz emulator bitstream and two
independent internal peers. Its Arm demo first runs packed SWD with OK,
WAIT, FAULT and corrupt parity. It then loads a fresh command/reply
program and tests headers A, 5 and 0. The peer checks bit order, clock
count, pin ownership and the response selected from the received header.
The final SWD OK case reloads the first program. The emulated board
passed the demonstration using the same C++ transaction code and FPGA
RTL that the board build uses. FPGA Manager, actual clocking and the
physical board remain to be exercised.

The generated command/reply program also runs inside the official
RTL and gate-level testbench. It checks reset capability discovery,
rejection of an invalid half-period, activation of v2, two received
headers and their respective wire replies, a malformed header and trap,
terminal pin release, then return to v1 on reset.

The 101-test model suite and focused SPI pin regression passed locally.
The FPGA fixture and pin regression used Verilator 5.026 with GCC 14.2.

| Workload | Image words | Model result |
|---|---:|---|
| Four-bit command and eight-bit response | 15 | 258 cycles for a valid command. Invalid header traps in 88 cycles. |
| Four nine-bit words with per-byte parity | 17 | 908 cycles for four bytes, filling the RX FIFO. Corrupt third word traps after 722 cycles with three tentative entries. |
| Direct packed SWD | 56 original, 47 factored | All eight ACK values and a bad parity case retained their result, target clock count and RX count. Factored code holds the ACK or parity across the turnaround and shares cleanup code. |
| Existing space pressure | I2C read 64, SWJ DPIDR 64, PS/2 Echo 60 | The new examples fit. Use workload-specific measurements before expanding memory or adding data movement instructions. |

The four-word profile illustrates the value of result checks. The
payload already occupies RX storage when its parity arrives. A fifth
byte requires draining while running or different result storage.
The SWD factoring case provides a measured program-size improvement
using today's instruction set. It remains an alternate modeled image.
The KV260 demo uses the established 56-word direct image.

At a 1 Mbit/s continuous packed stream, four FIFO bytes cover 32 µs.
The existing four-byte SPI write and read commands take 136 host clocks
for 32 payload bits in each direction. At a 1 MHz host clock this gives
about 235 kbit/s per direction under ideal service, before polling,
chip-select gaps and host scheduling. FIFO depth helps bursts, and
sustained throughput needs a faster or more efficient host transport.

## Events and concurrency

At a modeled 20 MHz with H=10, an eight-bit packed instruction held
execution through cycles 2–162. WAIT first evaluated the external pin at
cycle 163. In the offset sweep, 140 of 161 one-microsecond input pulses
were missed by WAIT. A held level survived until WAIT ran. This
distinction matters when a peer signals a brief event while the engine
is busy.

Two pulses reached the existing synchronizer at cycles 22 and 82.
A modeled one-entry capture would lose the second. A two-entry capture
would preserve both timestamps, with 141 and 81 cycles respectively
until the main execution thread could first service them. This model
uses cycle-aligned digital inputs. Actual CDC, pulse width and analog
sampling still require verification. A queue is a candidate for buffered
notification. An externally paced receiver with a faster deadline needs
an independently timed sampling or shift path. Select a workload and
deadline before choosing that hardware or opening an event-architecture
GDS run.

Reproduce the software and board-pin checks from the repository root.

```powershell
python scripts/workflow.py test-model
python -m experiments.programmable_serial.readiness --output runs/serial-v2-readiness.json
python -m experiments.programmable_serial.run_rtl --verilator-root C:/msys64/ucrt64/share/verilator --packed-pins
```

## KV260 test

Transfer the committed source tree to the ECE build host. A local Git
bundle can transfer this branch without a GitHub push triggering GDS.

```powershell
git -C .\runs\serial-v2-readiness bundle create ..\serial-v2-readiness.bundle local/serial-v2-readiness
```

On the ECE build host, where the uploaded bundle is available:

```bash
git clone -b local/serial-v2-readiness serial-v2-readiness.bundle serial-v2-readiness
cd serial-v2-readiness
source /apps/reconfig/enable
bash fpga/kv260/build.sh packed
```

Require routed Vivado setup and hold slack of at least zero and keep
the clock, utilization and timing reports. Use the two SCP commands
printed by the build. On the scheduler headnode:

```bash
sha256sum packed_serial_demo packed_serial_demo.bin
kv-submit -s ./packed_serial_demo -b ./packed_serial_demo.bin
```

Collect the source revision, the two SHA-256 hashes, reports, scheduler
job ID and complete console output. Expect a measured 20 MHz clock,
successful packed DPIDR, the specified WAIT/FAULT/parity traps, the
A→96 and 5→69 replies, rejection of header 0, then packed DPIDR again.
The acceptance marker is
`PASS one KV260 bitstream: packed SWD, new serial program, packed SWD`.
A separate externally connected peer can establish electrical and
clock-tolerance evidence.

## GDS and routed gate-level tests

1. Use the existing f0c43b2 layout as the enabled baseline. The source
   under src/ and the floorplan are identical on the readiness branch.
   The expanded gate regression can run against the archived f0c43b2
   netlist and matching CMOS5L cell models without a new placement. In
   the local Tiny Tapeout simulator setup, copy the archived functional
   gate netlist to test/gate_level_netlist.v, enter test/ and run
   `make GATES=yes` with the pinned PDK_ROOT and the existing dependencies.
   Require the complete engine suite, including
   `PACKED SERIAL PIN CHECKS PASSED`. This baseline still has the reviewed
   fanout failure.
2. Run the official full-chip workflow on an enabled candidate once a
   physical fanout repair is in place. The archived driver _30549_/X is
   an sg13cmos5l_buf_2 driving ten NAND input pins on _13146_, with no
   antenna cell on that net. The repair target is splitting those sink
   loads while keeping the sign-off limit at eight. Refresh the
   diagnosed instance/net after resynthesis, since generated names can
   change. A new physical run is required to establish that the repair
   survives routing. Keep the current 20 ns constraint and all modes
   active in sign-off. Require zero setup, hold, fanout, slew and
   capacitance violations at all corners, zero route and antenna
   violations, clean LVS and precheck, and the v2 gate regression.
3. If a later workload justifies an RTL change for program capacity,
   streaming or event capture, run local verification and synthesis
   first. Route the selected candidate as a new comparison against
   the enabled baseline, with the new workload and the compatibility
   tests. The modeled alternatives above can reuse the current hardware.

The GitHub gds workflow starts on push. Use the bundle for the FPGA-only
transfer if the routed run should wait until the repair is ready.
