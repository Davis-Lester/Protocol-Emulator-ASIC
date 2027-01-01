# Independent timed receive experiment

> Historical experiment. See the [current engine](../../docs/guides/engine.md) and [50 MHz instruction set](../../docs/ARCHITECTURE.md) for the implemented design.

The workload is 115200 baud 8N1 UART receive on P2 while the existing
FIFO transmit program sends on P1 at a 20 MHz engine clock. The receiver
should keep two back-to-back bytes when the host leaves both unread.
This exercises a program-loadable serial function that can accept data
while the main engine runs another task.

## Scheduling result

The existing transmit program produced the expected bits for both
bytes. Their start edges were at cycles 178 and 1918, 1,740 cycles
(87 µs) apart. The transmit image never samples P2. For the notification
comparison, assume one queued start notice and allow immediate sampling
at the next transmit-byte boundary, including the existing two-cycle
input synchronizer in the receive timeline. Each phase trial contains
one incoming frame. The queue retains its start time alone.

| Peer baud | Start offsets tested | Notification serviced after first data center | Notification serviced after first data bit ends | Independently timed byte decoded |
|---:|---:|---:|---:|---:|
| 112,896 | 1,740 | 1,473 | 1,384 | 1,740 |
| 115,200 | 1,740 | 1,478 | 1,391 | 1,740 |
| 117,504 | 1,740 | 1,483 | 1,398 | 1,740 |

The 5,220 digital receive cases cover every cycle offset of an incoming
start within one transmit-byte interval and three constant peer rates.
The peer waveform uses integer edge times derived from the exact baud
ratios. The receiver uses 174 cycles per bit. An event notification alone
leaves the first data bit unrecoverable in most phases after the transmit
interval. A timed receive path can sample while the transmit program is
busy. A separate combined model run drove those incoming samples through
the actual engine synchronizer. It transmitted 0x96 and 0x25 on P1 and
received 0x69 and 0xA7 on P2, with both bytes retained in order.

## Prototype contract

The receiver consumes one already synchronized input. Configuration
sets 4–65,535 engine ticks per bit, 1–8 bits LSB first, and the idle
level. Keep those inputs stable while enabled and program them while
disabled. The receive input must first reach its idle level. An active
start level begins a half-bit qualification interval, rounded down to
whole engine cycles. If the level remains active at qualification, the
first data sample comes one bit period later. A sample one period after
the last data bit must be at the idle level to commit the byte. The
configured polarity applies to the frame and received data.

The two-entry FIFO preserves both bytes from the specified host pause.
A third completed byte with a full FIFO sets sticky overrun and drops
the newest byte. A read and completion on the same cycle can free space
for the new byte. A read against an empty FIFO observes the old state.
An invalid stop sets sticky framing error, discards the frame and waits
for idle. Reset or one disabled cycle clears the FIFO and both flags.

The RTL passed 34,405 model-comparison cycles. The cases cover
back-to-back frames, a false start, invalid stop and recovery, a full
FIFO, simultaneous read and publish with a full or empty FIFO, disable
during reception, inverted seven-bit reception, and alternate bit
periods of 4 and 261 cycles. The baud-offset sweep and combined
transmit/receive run are Python experiments. The RTL scoreboard compares
the standalone receiver and FIFO against the reference model.

## Synthesis cost and decision

| Flow | Cells | Flip-flops | Mapped cell area |
|---|---:|---:|---:|
| Yosys generic | 594 primitives | 52 | — |
| CMOS5L typical | 366 standard cells | 52 | 5,635.30 µm² |

The estimate covers the standalone timer, receiver, two-entry FIFO and
error flags. It uses input ports for configuration and the synchronized
pin. Integration needs a pin selector, configuration storage, host FIFO
access and defined interactions with START, STOP and reset. Physical
timing and integrated area remain open. External clock jitter,
metastability and electrical UART compatibility also require separate
verification.

The next RTL decision is whether to integrate the sampled receive path
with the shared engine and provide a documented host-service contract.
The two-byte FIFO serves the measured workload. Sustained traffic needs
a host service rate above the incoming byte rate with bounded gaps.

## Reproduction and evidence

The experiment files match source commit
`3bc0c397af7d4d78abb71c32d65a25e7d7e8d6cf`. Local output is under
`runs/serial-rx/`. The model and RTL comparison exited zero. Verilator
5.026 with GCC 14.2 printed `PASS timed receiver RTL, 34405 cycles`.
Yosys 0.62 at 7326bb7d6 exited zero, checked the generic design and
mapped every cell to the typical library. The PDK is IHP CMOS5L at
89d42ee6 using sg13cmos5l_stdcell_typ_1p20V_25C.lib, SHA-256
`6f3008e464f55d3813b9d1caecda3ac9d64fcc4fe850e2d36f329b57fcfc45f5`.
The source file supplied to synthesis, timed_rx.v, has SHA-256
`dffdbf5400732871a766c255c89523492936a3d82637f4295584c7f68f1ccb47`.

From the repository root in the existing Windows tool environment:

```powershell
$out = 'runs/serial-rx'
python -m experiments.serial_rx.study --vectors "$out/vectors.txt"
$env:VERILATOR_ROOT = 'C:/msys64/ucrt64/share/verilator'
$inc = "$env:VERILATOR_ROOT/include"
& "$env:VERILATOR_ROOT/bin/verilator_bin.exe" --cc --main --timing --top-module timed_rx_tb -Wno-TIMESCALEMOD --Mdir "$out/obj" src/timed_rx.v experiments/serial_rx/timed_rx_tb.sv
$cpp = Get-ChildItem "$out/obj/*.cpp" | ForEach-Object { "$out/obj/" + $_.Name }
g++ -std=gnu++20 -O0 -DVL_TIME_CONTEXT "-I$out/obj" "-I$inc" "-I$inc/vltstd" $cpp "$inc/verilated.cpp" "$inc/verilated_timing.cpp" "$inc/verilated_threads.cpp" -lws2_32 -o "$out/timed_rx_tb.exe"
Push-Location $out
& ./timed_rx_tb.exe
Pop-Location
```

For synthesis, stage timed_rx.v, the pinned typical library as typ.lib
and Yosys's matching techmap.v in a scratch directory. From that
directory run the same mapping command as the recorded trial.

```powershell
yowasp-yosys -Q -T -p 'read_verilog timed_rx.v; synth -top timed_rx -run begin:fine; memory_map; opt; techmap -map techmap.v; opt; check -assert; tee -o generic.json stat -json; dffunmap; dfflibmap -liberty typ.lib; abc -liberty typ.lib; opt_clean; tee -o mapped.json stat -json -liberty typ.lib'
```
