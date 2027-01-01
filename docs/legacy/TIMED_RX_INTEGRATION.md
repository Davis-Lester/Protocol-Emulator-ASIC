# Independent timed serial receive

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

The shared engine can transmit from a loaded program while a separate
receiver samples asynchronous frames. The host can change the input pin,
bit period, data width and polarity after fabrication. The same receiver
handles normal UART-style 8N1 and shorter or inverted profiles. It uses
the existing two-flop pin synchronizer and leaves pin direction under
program control. Use an input pin the running program leaves released.

The instruction set, existing FIFO commands and pin assignments are
unchanged. Timed RX has its own two-byte FIFO. `uo[3]`, legacy `STATUS`,
`READ_RX` and `READ_RX_BURST` keep their original meaning.

| Engine SPI command | Request payload | OK response |
| --- | --- | --- |
| `0x0E CONFIG_TIMED_RX` | Three bytes `ticks_hi ticks_lo control`. Stopped only. | No data. Flush and apply the profile. |
| `0x0F TIMED_RX_STATUS` | None. Available while stopped or running. | One flag byte. Bits 1:0 count, 2 enabled, 3 framing error, 4 overrun. Bits 7:5 zero. |
| `0x10 READ_TIMED_RX` | None. Available while stopped or running. | One byte from the FIFO head. |

Control bit 0 arms the receiver, bits 3:1 select P0–P7, bits 6:4 encode
data width minus one, and bit 7 selects the physical idle level. Enabled
profiles require a bit period of 4–65,535 system clocks. An idle-low profile
inverts the start, stop and data levels. Data is always LSB first and
zero-extended. The receiver requires one start and one stop bit. Parity
and majority-voted sampling are outside this implementation.

The same SPI status values apply. `0x0E` returns 2 for a wrong length, 3
if running, and 4 for an enabled period below four. An empty read returns
6. An older build returns 1 to the status probe. Normal `SERIAL_CAPS`
remains compatible with previous packed-serial builds. USB and RMII use
their own SPI command spaces when selected at reset.

Configuration, including reapplying the same profile, flushes pending
data, sticky flags and any partial frame. The receiver starts by
observing idle. An accepted STOP or CLEAR disables and flushes it. Reset
and deselection also disable and flush it. START, natural HALT, an engine
instruction fault and packed-ISA selection leave the receiver independent.
The host can disable it with `0E 03 00 00 00` followed by the two reply
clocks, or arm it with a new profile while the engine is stopped.

An invalid stop discards the frame and latches framing error. A valid
frame that arrives without FIFO space is dropped and latches overrun.
Older queued bytes are preserved. A simultaneous accepted read frees a
slot for a completing frame, but an empty read never returns a byte that
completes on the same cycle. The SPI response and dequeue are committed
at request acceptance, so a lost response can consume a byte.

## Host service

Python hosts can use [tools.timed_rx_host](../../tools/timed_rx_host.py)
with the existing SPI exchange callback. For nominal UART RX at 20 MHz,
`configure(exchange, pin=2, bit_ticks=174)` rounds 115,200 baud to a
whole number of clocks. Load and commit the TX image, configure RX
after any CLEAR, then issue START and feed TX as usual. Call
`status(exchange)` and `read(exchange)` to service the separate RX FIFO.

At 174 ticks per bit an 8N1 frame takes 87 µs. At 1 MHz host SPI each read
requires 40 µs of wire time plus CS and host overhead. A status query
also takes 40 µs on the wire. A continuous sender requires a mean drain
rate of one byte per frame and bounded service gaps. Starting empty, the
first two frames can queue; the third needs a slot by its stop sample.
Polling before every read at 1 MHz leaves little timing margin, so drain
all entries reported by each successful poll. These are service budgets,
with end-to-end host throughput dependent on the adapter and scheduler.

## Verification

Run the focused pin regression from the integration worktree:

```powershell
python -m experiments.programmable_serial.run_rtl --timed-rx-pins --verilator-root C:/msys64/ucrt64/share/verilator
```

The same test is included in the official RTL and gate-level pin
regressions. It clocks real SPI requests, checks all four UART TX bytes
against a separate testbench decoder, and supplies consecutive RX
frames from an independent clock with positive and negative baud
offsets. It also checks false starts, overflow, bad stops, reconfiguration,
FIFO isolation, STOP, CLEAR and reset. A second pin and an inverted
three-bit profile exercise runtime configuration without changing RTL.

The KV260 UART profile includes a same-clock P1-to-P2 loopback test of
timed receive while TX is active. The fixture still checks the last TX
byte with its separate UART monitor. A clean test reports
`PASS KV260 timed RX during UART TX` alongside the existing UART and SWD
checks. Use the [KV260 build and submission instructions](../../fpga/kv260/README.md).
The independent-clock tests and physical ASIC validation are separate
from that same-clock FPGA loopback.

### Local validation

The input hashes in the run records match source commit `6958d7b`.

| Check | Result | Run directory |
| --- | --- | --- |
| Independent timed RX through the chip pins | Passed concurrent UART TX/RX, error recovery and runtime profile change | `runs/packed-rtl-67au3ls9` |
| Packed engine comparison | Passed 24,419 RTL/model cycles and SPI wire checks | `runs/packed-rtl-igud6h6w` |
| KV260 UART fixture in simulation | Passed FIFO bursts, UART, all five SWD outcomes and concurrent timed RX | `runs/kv260-timed-rx-sim` |
| Python verification suite | 101 tests passed | `python -m unittest discover -s verification -q` |

The simulation runs used Verilator 5.026 and GCC 14.2. Questa failed to
launch with Windows DLL relocation error 623. The full local Verilator
regression was stopped during C++ compilation. The GitHub `test` job
should run the complete pin suite with Icarus. KV260 hardware execution
and GDS, fanout, precheck and gate-level results are pending for this RTL.

## Mapped cost

Yosys 0.62 (7326bb7d6) mapped the packed-enabled programmable core from
`f956a2d` and the integrated core with both features enabled. The
same pinned IHP CMOS5L revision, `89d42ee6d2fd9b50b86a1aada6fee6673c3e6008`,
and typical 1.20 V, 25 °C standard-cell Liberty were used for both. Its
SHA-256 is
`6f3008e464f55d3813b9d1caecda3ac9d64fcc4fe850e2d36f329b57fcfc45f5`.

| Programmable core | Mapped cells | Flip-flop bits | Mapped cell area |
| --- | ---: | ---: | ---: |
| Packed serial baseline | 8,402 | 1,784 | 154,384.54 µm² |
| With independent timed RX | 8,886 | 1,860 | 161,691.99 µm² |
| Increase | 484 | 76 | 7,307.46 µm² (4.73%) |

Read both Verilog sources for the integrated case, set
`ENABLE_PACKED_SERIAL=1` and `ENABLE_TIMED_RX=1` with `chparam`, then
run `synth -top protocol_core -flatten -run begin:fine`, `memory_map`,
`opt`, `techmap`, `opt`, `check -assert`, `dffunmap`, `dfflibmap`,
`abc`, `opt_clean` and `stat -liberty`. Set only
`ENABLE_PACKED_SERIAL=1` for the baseline. Use the same Liberty in the
three mapping and reporting steps. The local WASM build was supplied
the matching Yosys `techmap.v` explicitly. Commands, hashes and parsed
results are in `runs/timed-rx-synth/result.json` in this worktree.

With timed RX built out, Yosys proved the integrated core equivalent
to the packed-enabled baseline. The mapped area is for the core before
clock-tree synthesis and repair. Routed timing, congestion and total
chip utilization require the official physical flow.
