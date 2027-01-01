# Programmable serial engine experiment

> Historical experiment. See the [current engine](../../docs/guides/engine.md) and [50 MHz instruction set](../../docs/ARCHITECTURE.md) for the implemented design.

The same Python engine interprets packed SPI, JTAG and SWD programs. Programs choose the clock and data pins, bit order, clock phase and polarity, number of bits, pin direction, and what happens after receiving data. The new branch lets a program act on input without a round trip to the host. The experiment uses the production v1 model for all existing instructions and host FIFO operations.

## Results

Python 3.12.7, 20 MHz modeled engine, 10 engine cycles per packed half-period. The v1 comparison uses the checked-in program images and an independent digital peer for each protocol. SPI and JTAG use ideal host servicing at the engine boundary.

| Workload | Program words, v1 → trial | Framed host bytes, v1 → trial | Engine cycles, v1 → trial |
|---|---:|---:|---:|
| SPI modes 0 and 2, one duplex 8-bit frame | 19 → 9 | 10 → 10 | 185 → 175 |
| SPI modes 1 and 3, one duplex 8-bit frame | 18 → 9 | 10 → 10 | 185 → 177 |
| JTAG, 32-bit DR scan from Idle through Update and back to Idle | 14 → 19 | 163 → 27 with bursts, 370 → 50 with singles | 816 → 758 |
| SWD, one direct DPIDR read with OK and good parity | 50 → 56 | 365 → 9 using a single four-byte read after the trial runs, or 365 → 20 with single-byte commands | 2,452 → 2,284 with ideal servicing |

The SPI image loops and keeps CS high while waiting for TX data or space to publish the previous RX result. Both implementations produced exactly 16 edges, 10 cycles apart. SPI already used one FIFO entry for a full byte. JTAG went from 37 entries each way to five and produced the same 37 target clocks. The 19-word JTAG image is specialized to a fixed 32-bit DR scan. V1 can vary TMS and interleave TAP operations by changing per-clock host tokens. The trial handles navigation in microcode and uses a separate packed one-bit transfer on the exit clock.

The SWD peer passed all eight ACK encodings plus a bad parity case. The trial branches in 11–13 engine cycles after the last ACK rising edge (0.55–0.65 µs). It clocks the first data, guard or turnaround bit 23–25 cycles after the last ACK edge (1.15–1.25 µs). V1 took 25–36 cycles with ideal service and 1,600–1,611 cycles (80.00–80.55 µs) with a modeled 1 MHz host SPI. The paced v1 run charges clock cycles for each complete request and response and starts reads once data is ready. It excludes polling wire traffic, CS gaps and host software scheduling. The trial's response after ACK requires zero host commands.

The host-byte counts cover the data-plane commands of one workload. They exclude program loading, START, completion polling and CS gaps. Burst estimates partition independent JTAG TX and RX into runs of up to four bytes and use the shorter command for an isolated byte. The checked-in v1 SWD host alternates writes and reads, so this comparison charges one command per token or reply. The SWD cycle counts stop after terminal pin release and completion of interleaved host activity. The trial's deferred RX read is outside the cycle count.

## Trial instruction contract

Construct `SerialEngine` explicitly to use the experimental decoder. Legacy `Engine` continues to reject the new operands. The trial keeps the 24-bit word, the same 64-word capacity, and all legacy encodings, including `0xE00000` (`CLEAR_RX`). The model supports a stopped-only half-period and admission-timeout API and preserves these settings across reset. Hardware version selection, capability discovery, and the on-wire configuration command still need a contract.

| Word or field | Semantics |
|---|---|
| Packed transfer, opcode `0xE`, operand bit 0 set | Bits 19:17 clock pin, 16:14 TX pin, 13:11 RX pin, 10:8 bit count minus one, 7 MSB-first, 6 CPOL, 5 CPHA, 4 TX enable, 3 RX enable, 2 TX from latch, 1 RX capture-only |
| Captured-data branch, opcode `0xE`, operand bits 2:0 equal `100` | Bits 19:18 must be zero, 17 selects parity when set or RX byte when clear, 16:9 equality operand, 8:3 target. Parity operand must be 0 or 1. The target is bounds-checked even when the comparison fails. |
| `CLEAR_RX` | Zero the v1 RX shifter and the trial's running RX parity. |

- At least one data direction is required. Clock and enabled data roles must use distinct pins. Disabled pin fields are zero. Output enables, open drain, transaction framing, and bidirectional ownership stay under program control. Establish the clock's idle level before driving the clock or selecting a device. Admission sets the clock latch to CPOL and can otherwise change a driven non-idle clock as it settles.
- An enabled TX normally takes one FIFO byte. The latch option reads the existing `LOAD_TX` or `GET_TX` value and leaves that latch intact. LSB-first sends the low bits of the byte. MSB-first sends from bit 7 down. A receive is right-justified, with zeros in the unused high bits. Each completed packed receive replaces the RX shifter and XORs its bit parity into the running parity, including capture-only transfers. Legacy `RXBIT` updates the shifter alone.
- Host actions happen before execution on each tick. TX availability and one RX FIFO slot are checked together at admission, unless the latch or capture-only option removes that FIFO dependency. A blocked instruction leaves the pins and FIFO contents alone. A deadline tick can still admit if the host frees a slot or supplies TX in time. On timeout, the current blocker selects the existing TX or RX timeout, with TX winning when both are blocked. A successful admission consumes TX and owns the slot for the duration. The engine has one executing instruction and the host only removes RX entries, so nobody else can consume that slot. The reply becomes visible to host reads on the tick after retirement.
- Half-period H is 3–65,535 ticks in this digital model. The first active edge occurs H ticks after admission. The instruction emits exactly 2B phase edges for B bits at H-tick spacing. CPHA=0 launches the first TX bit at admission, samples on leading edges, and launches later bits on trailing edges. CPHA=1 launches on leading edges and samples on trailing edges.
- A qualifying edge captures the pin value present going into that engine tick. The existing synchronizer makes the matching sample available two ticks later. Retirement follows the final trailing edge for CPHA=0 and occurs two ticks after that edge for CPHA=1 with RX enabled. Subsequent instructions can see gaps between packed chunks. The modeled minimum H establishes neither physical setup/hold nor maximum supported speed.
- STOP, reset and deselection release pins and cancel the in-flight reservation before a partial RX result can appear. A TX byte already consumed at admission is spent. A completed RX entry survives STOP and can be read while stopped. Reset and deselection follow the existing model's FIFO invalidation. START and CLEAR reset trial parity.
- The SWD image captures ACK without occupying RX FIFO space. WAIT and FAULT take turnaround and terminate with distinct program traps. All malformed ACKs leave the line released for a possible 33-bit data phase, then turn around and trap. OK resets parity before collecting the 32 data bits and receives the parity bit capture-only. It then releases the bus at completion and returns success or a parity trap. The host must wait for successful completion before trusting the four DPIDR bytes, which remain in the FIFO on a parity trap. The example performs one attempt and uses the existing host's restart policy for retry.

## Reproduce and decide

From the checkout root:

```text
python scripts/workflow.py test-model
python -m experiments.programmable_serial.benchmark --output runs/programmable-serial.json
```

The benchmark JSON records the checked-out Git revision, model-input hashes, modeled clock rates and per-case results. The 97-test model suite includes 64 phase/order/length combinations with pin stimulus that changes immediately around the intended capture tick, simultaneous FIFO events, starvation, and STOP/reset/deselection at 42 in-flight positions. The image builders in `images.py` return the actual 24-bit program words used in the comparison. These are trial images for the model.

The local ACK-controlled turnaround and parity decision justify a bounded RTL feasibility study. Define the version handshake and safe FIFO/result semantics first. Use differential pin traces and early synthesis to quantify shifter, branch, and FIFO control cost at the existing target clock. Then use the same frozen RTL or bitstream for a new program whose timing or control flow can be checked independently. USB and RMII need separate timing-profile studies. Routed area, silicon timing, and external interoperability require hardware measurements.
