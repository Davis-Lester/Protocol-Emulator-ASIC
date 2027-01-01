# Programming the 50 MHz engine

[Documentation](README.md) / Instruction set · [Host commands](guides/host.md) · [Pinout](info.md)

A program tells eight pins **what to do and when to do it**. You can set a pin yourself, wait for a peer, or hand a stream of bytes to a hardware transmitter while the program does something else. All three approaches use the same 64 words of program memory.

At 50 MHz, **one clock is 20 ns**. Most instructions take one clock, including a taken branch. Delays, waits, serial transfers, CRC steps and operations waiting for data or space can take longer. The clock comes from outside the macro. A program that counts 20 clocks takes 400 ns.

## Signal paths

```text
 Fixed host port          Engine                   Pin functions
                     +------------------+      +-----------------+
 ui[2:0] --> Loader->| 64 x 24 program  |      | Direct I/O      |
 uo[0]   <-- Reply   | Decode / execute |<---->| Timed RX and TX |<--> P7..P0
 uo[4:1] <-- Status  | TX, RX registers |      | SPI controller  |     uio[7:0]
                     | 16-byte store    |      +-----------------+
                     +------------------+
```

The host supplies SCK, MOSI and active-low select on `ui[0]`, `ui[1]` and `ui[2]`. The chip returns MISO on `uo[0]`. Status outputs `uo[1]` through `uo[4]` indicate running, fault, RX data and TX space, in that order. Each programmable pin can drive, sample or release a wire. The [host interface](guides/host.md) remains available while a program uses its own SPI pins.

[Encoding](#instruction-encoding) · [Pins](#set-and-sample-pins) · [Timing and branches](#control-time-and-execution) · [Host data](#move-bytes-between-the-host-and-pins) · [Receive](#receive-a-packet) · [Storage and CRC](#count-store-and-check-bytes) · [UART](#send-a-uart-reply) · [SPI and events](#clock-a-peripheral) · [FOLD](#vary-a-pulse-with-data) · [Faults](#diagnose-a-stopped-program)

## Instruction encoding

```text
 23        20 19                                          0
 ┌───────────┬─────────────────────────────────────────────┐
 │  Opcode   │                   Operand                   │
 └───────────┴─────────────────────────────────────────────┘
    [23:20]                       [19:0]
```

One word occupies three bytes, most significant byte first. Opcode values are hexadecimal. Set unused bits to zero. Pin indices are 0–7, direction 0 shifts LSB first and 1 shifts MSB first. A branch address selects a word in the loaded image.

### Primary opcodes · ISA 1 and 2

| Class | Hex | Instruction | Operand bits |
| --- | --- | --- | --- |
| Pins | `1` | `OUT` | mask [15:8], value [7:0] |
| Pins | `2` | `OE` | mask [15:8], value [7:0] |
| Pins | `4` | `WAIT` | pin [19:17], level [16], count [15:0] |
| Pins | `D` | `BRPIN` | pin [9:7], level [6], address [5:0] |
| Control | `0` | `HALT` | All zero |
| Control | `3` | `DELAY` | count [15:0] |
| Control | `5` | `JMP` | address [5:0] |
| Control | `6` | `LOOP` | count [7:0] |
| Control | `7` | `DJNZ` | address [5:0] |
| Control | `F` | `TRAP` | value [7:0] |
| Bytes | `8` | `GET_TX` | count [15:0] |
| Bytes | `B` | `PUT_RX` | count [15:0] |
| Bytes | `C` | `LOAD_TX` | value [7:0] |
| Bytes | `E` | `CLEAR_RX` | All zero |
| Bits | `9` | `TXBIT` | pin [2:0], direction [3] |
| Bits | `A` | `RXBIT` | pin [2:0], direction [3] |

### Extended encodings · ISA 2 only

`E00000` still clears RX. Other `E` words select an operation by their low bits. `FOLD` instead uses a reserved part of the `9` space. For example, `900004` shifts one bit onto P4, while `940004` shifts internally and adds four clocks if the outgoing bit was one.

| Selector | Operation | Remaining fields |
| --- | --- | --- |
| [23:16] = `94` | FOLD | Extra clocks [15:0] |
| E, [0] = 1 | SERIAL | SCK [19:17], TX [16:14], RX [13:11], bit count minus one [10:8], MSB first [7], CPOL [6], CPHA [5], TX and RX enables [4] and [3], latch source [2], capture only [1] |
| E, [2:0] = `100` binary | BRRX / BRPARITY | [17] = 0 compares byte [16:9], [17] = 1 compares parity [9]. Target [8:3] |
| E, [3:0] = `2` | GET_TIMED_RX | Timeout [19:4] |
| E, [7:0] = `06` / `1E` | MOV_RX_TX / RX_DISCARD | None |
| E, [7:0] = `3A` | XOR_RX_IMM | Byte [15:8] |
| E, [7:0] = `0E` / `4E` / `4A` | RX_OR / RX_OR_IDLE / BR_TX_RX | Target [13:8] |
| E, [7:0] = `8A` | BR_EVENT | Mask [19:14], target [13:8] |

Three more E families use **subopcode [19:16]**, **argument [15:8]** and **tag [7:0]**. The argument is zero for an operation without an operand. See the operation tables below for accepted values and blocking behavior.

| Tag | Class | Subopcode and operation |
| --- | --- | --- |
| `5A` | Count and buffer | `0` COUNT_RX, `1` BR_RX_GT_CAP, `2` BR_COUNT_ZERO, `3` COUNT_DEC, `4` BUF_APPEND_RX, `5` BUF_REWIND, `6` BR_BUF_END, `7` BUF_READ_RX |
| `5A` | Length, CRC and calls | `8` LEN_TX, `9` CRC_INIT, `A` CRC_FEED, `B` CRC_STEP, `C` CRC_TX, `D` CALL, `E` RET, `F` CRC_FEED_IMM |
| `6A` | UART transmit | `0` TX_PUT, `1` TX_RX, `2` TX_IMM, `3` TX_DRAIN |
| `7A` | Transfers and events | `0` XFER_PUT, `1` XFER_RX, `2` XFER_IMM, `3` XFER_POP, `4` XFER_COUNT, `5` XFER_DRAIN, `6` EVENT_WAIT, `7` EVENT_ACK, `8` EVENT_TIMEOUT |

See the [assembler](../tools/assembler.py), [serial fields](../tools/isa_v2.py) and [hardware decoder](../src/protocol_core.v) for the encoding rules.

## Read your first program

This [seven-word example](../programs/pulse.asm) starts with the pins released. Count from the first instruction after START.

```asm
OUT 0x01, 0x00
OE  0x01, 0x01
OUT 0x01, 0x01
DELAY 19
OUT 0x01, 0x00
DELAY 4
HALT
```

Clock 1 prepares a low value. Clock 2 connects the driver. P0 rises on clock 3 and falls on clock 23. The falling `OUT` accounts for one of the 20 clocks high. `HALT` releases P0 on clock 28. For 1 µs high at 50 MHz, use `DELAY 49`.

## Choose the decoder

The chip starts in **ISA 1** after reset. It accepts the base instructions below. To use the whole chip, read `SERIAL_CAPS`, select **ISA 2** with `CONFIG_SERIAL` **before loading**, then assemble for the same mode. Both modes use the same clock and the same 24-bit words. The storage build reports capability flags `FF`.

```sh
python -m tools.assembler programs/pulse.asm -o runs/pulse.hex
python -m tools.assembler programs/crc16_forward_spi.asm --isa 2 -o runs/bridge.hex
```

The second image needs [peripheral setup](guides/host.md#configure-the-bridge) before START. The [SENT and NEC encoder](#vary-a-pulse-with-data) also handles FOLD.

Each line encodes one word. Labels occupy no space. Put a label such as `again:` on its own line and use `JMP again` to return to it. Addresses are **word indices** from 0 to 63 within the loaded image. Falling off the end faults, even at 64 words. Use `HALT` or branch explicitly.

## Set and sample pins

In masks, bit 0 selects P0 and bit 7 selects P7. A zero mask bit leaves the corresponding pin alone. Set the output value before enabling a driver. For an open-drain pin, writing a one releases the wire to its pull-up.

| Instruction | Effect |
| --- | --- |
| `OUT mask,value` | Update the selected output latches together. |
| `OE mask,value` | Enable selected drivers where the value has ones and release them where it has zeros. |
| `WAIT pin,level,n` | Check the synchronized input for up to n clocks. A match on the last check succeeds. |
| `BRPIN pin,level,label` | Test once and jump on a match. |
| `TXBIT pin,order` | Write one end bit of TX to the output latch, then shift TX toward that end. |
| `RXBIT pin,order` | Shift a pin sample into RX. `MSB` shifts left into bit 0, `LSB` shifts right into bit 7. |

TX and RX are separate eight-bit working registers. Use `P0` through `P7`, levels `0` or `1` and order `MSB` or `LSB`. Sampling sees the synchronized level, so a short asynchronous edge can escape detection. Leave time for turnaround before sampling a wire you just released.

## Control time and execution

| Instruction | Effect |
| --- | --- |
| `DELAY n` | Occupy 1–65,535 clocks, up to 1.3107 ms at 50 MHz. |
| `JMP label` | Continue at the target. |
| `LOOP n`, `DJNZ label` | Load the single loop counter with 1–255. Decrement and jump if the result is nonzero. Decrementing zero faults. |
| `HALT` | End execution and release pins. Drain outstanding work first if the last byte matters. |
| `TRAP code` | Stop with a user fault code from 1 to 255. |

## Move bytes between the host and pins

The four-byte host TX FIFO carries data **to** the engine. The four-byte host RX FIFO carries results **back**. For `WAIT`, `GET_TX` and `PUT_RX`, zero means wait indefinitely. A nonzero budget of up to 65,535 clocks ends in a fault if the condition never arrives.

| Instruction | Effect |
| --- | --- |
| `LOAD_TX byte` | Put a literal in TX. |
| `GET_TX n` | Pop a host byte into TX. During cyclic playback, read the next stored byte and wrap at the list length. |
| `CLEAR_RX` | Zero RX and its parity accumulator. |
| `PUT_RX n` | Copy RX into the host RX FIFO when space is available. |

## ISA 2

Everything above still works. The following operations use the extended decoder. The chip can run the timed receiver, autonomous transmitter and queued SPI controller alongside the instruction stream. Give each peripheral its own pins and select the engine as owner when the program services it.

**Pin ownership matters.** An `OUT` or `OE` mask that touches a reserved TX or SPI pin faults even if the value would stay the same. `TXBIT` also needs an unreserved output. While autonomous TX is configured, use the enqueue instructions instead of `GET_TX`. While queued SPI is configured, the blocking `SERIAL` instruction is unavailable. To return to direct control, stop the program and [disable those profiles](guides/host.md#configure-the-bridge).

### Receive a packet

The timed receiver samples a configured serial input into a two-entry FIFO. The [bridge](../programs/crc16_forward_spi.asm) uses `RX_OR_IDLE` to wait for a header and `RX_OR` inside the frame. An idle sender can stay silent indefinitely. A sender that disappears halfway through a packet cannot hold up the parser forever.

| Instruction | Effect |
| --- | --- |
| `GET_TIMED_RX n` | Pop into RX. Zero waits indefinitely. Timeout, framing error or overrun faults. |
| `RX_OR label` | Pop into RX or branch on packet timeout or receiver error. |
| `RX_OR_IDLE label` | Same error branch, with no deadline for the next byte. |
| `RX_DISCARD` | Flush queued receive data and clear receiver errors. A recovery branch alone leaves them pending. |
| `BRRX byte,label`, `BRPARITY bit,label` | Jump on RX equality or matching accumulated capture parity. |
| `MOV_RX_TX`, `XOR_RX_IMM byte` | Copy RX to TX or XOR a literal into RX. |
| `BR_TX_RX label` | Jump when TX equals RX. |

### Count, store and check bytes

Keep the declared length, remaining count and read cursor separate. For example, after receiving a length of 5, `COUNT_RX` remembers 5 while five `COUNT_DEC` instructions take the remaining count to zero. `LEN_TX` can still recover the original 5.

| Instruction | Effect |
| --- | --- |
| `BR_RX_GT_CAP label` | Jump if RX exceeds 16. Check before accepting a length. |
| `COUNT_RX` | Set length and remaining count from RX. Start a new ordinary receive buffer. Lengths over 16 fault. |
| `BR_COUNT_ZERO label`, `COUNT_DEC` | Test remaining count or subtract one. Underflow faults. |
| `BUF_APPEND_RX` | Append RX to the 16-byte store. A full or host-reserved store rejects the write. |
| `BUF_REWIND`, `BR_BUF_END label` | Return to the first byte or test for the end of valid data. |
| `BUF_READ_RX`, `LEN_TX` | Read and advance into RX, or copy the declared length to TX. |
| `CRC_INIT 0` or `CRC_INIT 1` | Seed CRC-16 with `0000` or `FFFF` respectively. |
| `CRC_FEED k`, `CRC_FEED_IMM byte` | XOR a byte into the high half. Select RX (0), original length (1), TX (2) or a literal. |
| `CRC_STEP` | Process the fed byte in eight clocks, MSB first, polynomial `0x1021`. |
| `CRC_TX 0` or `CRC_TX 1` | Copy the high or low CRC byte to TX respectively. |
| `CALL label`, `RET` | Save one return address or return. Nested calls and unmatched returns fault. |

Feed and step once per byte. The chip does not automatically check a host upload. The [64-word SENT program](../experiments/full_crc/sent.asm) checks the list before driving the output and computes a different CRC-4 for each sensor frame.

### Send a UART reply

Configure the autonomous transmitter first. Its 32-byte queue lets the program return to parsing before the stop bit leaves the pin.

| Instruction | Effect |
| --- | --- |
| `TX_PUT`, `TX_RX`, `TX_IMM byte` | Enqueue TX, RX or a literal. Wait if full. |
| `TX_DRAIN` | Wait for the queue and transmitter to finish. |

The transmit profile supplies the wait limit. Zero allows an indefinite wait. A missed nonzero deadline faults.

### Clock a peripheral

Choose `SERIAL` for a transfer that must finish before the next instruction. For example, `SERIAL P3,P4,P5,8,MSB,0,FIFO,CAPTURE` clocks eight bits on P3 in mode 0, sends a FIFO byte on P4 and captures P5 into RX. Set up pin directions and manage chip select yourself.

The operands are clock, output, input, bit count (1–8), order, mode (0–3), source (`FIFO` or `LATCH`) and destination (`FIFO` or `CAPTURE`). A dash disables a data direction. Enable at least one direction and use distinct pins. The configured half-period sets the clock rate. Budget for admission and completion as well as the wire time.

Choose the queue to work on another byte while SPI runs. The controller gives each byte its own chip-select interval and returns a byte even when the peripheral sends nothing useful.

| Instruction | Effect |
| --- | --- |
| `XFER_PUT`, `XFER_RX`, `XFER_IMM byte` | Queue TX, RX or a literal. Wait for a free slot if necessary. |
| `XFER_POP` | Wait for a completed transfer and put its result in RX. |
| `XFER_COUNT k` | Read into RX the pending count (0), completion count (1), free request slots (2) or active flag (3). |
| `XFER_DRAIN` | Wait until no request is pending or active. Completed bytes remain queued. |
| `EVENT_WAIT mask` | Wait for any selected event. |
| `BR_EVENT mask,label` | Jump immediately if any selected event is present. |
| `EVENT_TIMEOUT n` | Replace the initial queue deadline with 0–255 clocks. Zero disables it. |
| `EVENT_ACK mask` | Clear latched timeout or error bits. Service the source of a persistent error too. |

**Event masks** add together. Use 1 for a completed byte, 2 for request space, 4 for idle SPI, 8 for timeout, 16 for error and 32 for timed RX data. For example, `EVENT_WAIT 33` wakes for either incoming UART data or a completed SPI byte. Only mask values 8 and 16 can be acknowledged.

A queue timeout advances past a blocked instruction **without doing the transfer**. Test mask 8 before relying on the result. Eight unread completions can stop the next transfer from launching. Pop results while submitting work. Waiting for idle first can deadlock a long burst. See the [worked example](guides/engine.md#when-a-queue-fills).

### Vary a pulse with data

`FOLD n` takes the old high bit of TX, shifts TX left with a zero entering, and shifts that bit into the low end of RX. A zero takes one clock. A one takes **1 + n** clocks. The output latch stays unchanged, so a program can stretch a pulse without reading its own pin. The extra delay ranges from 0 to 65,535.

The hardware recognizes `0x940000 | n` in ISA 2. The general assembler does not parse this mnemonic. Use the encoder shared by the two examples below from the repository root.

```python
from pathlib import Path
from experiments.minimal_delay.model import compile_image

for name in ("full_crc/sent", "minimal_delay/nec"):
    source = Path("experiments", name + ".asm").read_text(encoding="utf-8")
    words = compile_image(source)
    print(name, len(words))
```

Expect 64 words for SENT and 29 for NEC. The [switching test](evidence/PROTOCOL_SWAP.md) shows how to load both images and supply their data.

## Diagnose a stopped program

Read `STATUS` before issuing `CLEAR`. Command status describes the SPI request. The fault byte describes program execution. Both use hexadecimal codes.

| Fault | Where to look |
| --- | --- |
| `01`, `02` | Invalid instruction, peripheral ownership or pin conflict (`01`), or address outside the loaded program (`02`). |
| `03`, `04`, `05` | Pin wait, transmit or receive deadline expired. Check the peer and whether a FIFO needs service. |
| `06` | Loop counter already zero at `DJNZ`. |
| `81`, `82` | Timed receiver saw a framing error or overrun. |
| `90`, `91` | Buffer bounds or remaining count underflow. |
| `92`, `93` | Nested call or return without a saved address. |
| `94`, `95` | Length above 16 or incompatible storage operation. |

`TRAP` can also emit a code in this range. Inspect the instruction at the reported PC. The [decoder](../src/protocol_core.v) and [assembler](../tools/assembler.py) give the exact word fields.
