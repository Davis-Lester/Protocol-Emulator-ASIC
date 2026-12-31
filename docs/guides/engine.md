# How a program changes the chip’s behavior

[Project](../../README.md) / [Documentation](../README.md) / Architecture

A sensor sends a valid packet over UART. The chip replies. Now suppose a second device needs the same reading over SPI. What has to change?

In the [same-instance RTL experiment](../REPROGRAM_REGRESSION.md), **two extra instructions** turned a UART responder into a bridge. The host loaded the new program into the same running simulation, restored the serial settings and sent the same packets again. The chip stayed selected and the clock kept running.

| Program | Bad checksum | Valid packet carrying `FB` |
| --- | --- | --- |
| [45-word responder](../../programs/crc16_reply_only.asm) | Silent | Replies on UART. SPI stays idle. |
| [47-word bridge](../../programs/crc16_forward_spi.asm) | Silent | Sends the same UART reply and forwards `FB` over SPI. |

## What the program controls

![Host SPI, storage, instruction engine and protocol pins](../images/diagrams/engine.svg)

The host has its own SPI port. It writes up to 64 instructions, configures the serial hardware and supplies data. Once execution starts, a program counter selects one 24-bit instruction at a time. A branch can change which instruction runs next based on a pin, a received byte or a transfer event.

The eight protocol pins have separate output values and enables. A program can prepare a value before it takes control of a wire, then release that wire to listen for a reply. Dedicated timing hardware handles repetitive work such as shifting out a UART byte while the program makes its next decision.

## What the two instructions do

![A valid packet on P2 triggers a UART reply on P1 and a separate SPI exchange on P3 through P6](../images/diagrams/bridge.svg)

After the checksum passes, both programs read the payload from storage and queue it for the UART reply. The two lines marked `+` are the entire change to the assembly source.

```diff
 BUF_READ_RX
+XFER_RX
 TX_RX
 JMP reply
 trailer:
 CRC_TX 0
 TX_PUT
 CRC_TX 1
 TX_PUT
+XFER_POP
 JMP seek
```

`XFER_RX` copies the byte into the SPI request queue. The SPI controller starts clocking the byte out on its own. Meanwhile the program queues the UART payload and checksum. `XFER_POP` collects the byte shifted back in by SPI before the program returns to listening.

All eight SPI sampling edges fell inside the UART reply. That overlap came from two independent hardware units working alongside one instruction stream. The test used a **one-byte payload** and looped SPI output back to input. Longer packets need a different schedule.

## Where the hardware sets limits

| Limit | What it means for a program |
| --- | --- |
| 64 instruction words | The bridge leaves 17 words free. The [retry-aware program](../../programs/crc16_transaction.asm) uses all 64. Adding another rule means reclaiming instructions or moving work to the host. |
| 16 bytes of shared data | A program that needs to buffer an entire payload before acting can hold at most 16 payload bytes, fewer if other data shares that space. |
| One clock for instruction timing | At 50 MHz, one clock is 20 ns. A timed loop must budget its branches and pin updates as well as its explicit delays. |
| One active program | Reloading interrupts service. In the 45-to-47-word test, 58,020 clocks (1.1604 ms) elapsed from STOP to the next input. That interval includes the test host’s loading and setup time. |

## When a queue fills

An SPI controller receives a bit every time it sends one. Even a program that only cares about the outgoing byte has to make room for the incoming result.

| Resource | Capacity | What it holds |
| --- | ---: | --- |
| Host TX and RX | 4 bytes each | Bytes exchanged with the host |
| Autonomous TX | 32 bytes | Data waiting for the serial transmitter |
| SPI requests | 8 bytes | Work waiting for the SPI shifter |
| SPI completions | 8 bytes | Received bytes waiting for the program |

Once all eight completion slots are occupied, the controller cannot launch another byte until a result is consumed. Blindly waiting for more transmit space can leave a program stuck.

Consider a 16-byte payload. If the program queues all the transfers before reading a single result, the first eight completions fill the queue. The remaining transfers cannot finish until the program starts reading. The [56-word forwarder](../../programs/crc16_forward_drain.asm) makes room as it goes.

## What happens after a lost reply?

If the sender repeats a 16-byte write, the forwarder sends another 16 bytes to the peripheral. The [64-word program](../TRANSACTION_GATE.md) recognizes an immediate retry and sends the acknowledgment again without repeating the SPI write. That protection depends on an ordered session with one outstanding request. A restart can erase the history of a successful write.

## Load a new behavior

![Sequence of mode 0 host SPI commands with hexadecimal opcodes](../images/diagrams/load.svg)

The diagram assumes a selected, initialized chip. Command numbers are hexadecimal. For a complete startup sequence, including CLEAR, serial configuration and electrical connections, see the [pin and loader guide](../info.md).

The host sends a command byte, a payload length and the payload under one active-low chip select. It keeps clocking to read status, response length and any response bytes. To install the bridge, BEGIN_LOAD announces 47 words. The host sends one WRITE_WORD command per instruction, then COMMIT_LOAD. The engine has one program memory, so the previous program cannot keep running during the upload.

The [switching test](../../experiments/protocol_swap/replay.py) also configures the peripherals each program needs. It waits for work to finish **before** issuing STOP. STOP aborts pending work. It cannot undo a byte a peripheral has already received.

## Change data without changing code

The instruction memory holds the rules. A separate 16-byte store holds data. In the SENT demonstration, a list contains 24-bit sensor readings and a CRC-16. The same program can play different lists.

The host writes the list while stopped, commits it and starts playback. The program verifies the uploaded list before it drives the pin. It then calculates a smaller CRC-4 for each outgoing sensor frame. These checks protect two different transfers. The [storage specification](../STORE_RTL.md) describes the block commands and cyclic playback. The [corruption test](../KV260_FULL_CRC.md) shows what happens when either upload check fails.

## Read the implementation

- [Host command decoder](../../src/protocol_core.v) and [SPI transport](../../src/protocol_spi.v)
- [Instruction execution](../../src/protocol_core.v), [ASIC top](../../src/protocol_emulator.v) and [assembly syntax](../../tools/README.md)
- [Timed receive](../../src/timed_rx.v), [autonomous transmit](../../src/autonomous_tx.v) and [queued transfers](../../src/queued_transfer.v)
- [Original instruction contract](../ARCHITECTURE.md) and [later extensions](../README.md#instruction-reference)

## Change the pulse

For a small timing exercise, run `python scripts/workflow.py demo` from the repository root. Open `runs/pulse.csv` and look at `uio_out` and `uio_oe`. Bit zero of each field belongs to P0.

| Cycle | Value | Enable | What an observer sees |
| ---: | ---: | ---: | --- |
| 1 | 0 | 0 | The latch is low. P0 is still released. |
| 2 | 0 | 1 | The chip takes the wire and drives low. |
| 3 | 1 | 1 | Rising edge |
| 23 | 0 | 1 | Falling edge |
| 28 | 0 | 0 | HALT releases the wire. |

![The pulse lasts 20 clocks. Z denotes high impedance.](../images/diagrams/pulse.svg)

At 50 MHz each clock takes 20 ns. To make a 1 µs high interval, count 50 clocks. One belongs to the falling `OUT`, leaving 49 for `DELAY`. In a copy of [pulse.asm](../../programs/pulse.asm), replace `DELAY 19` with `DELAY 49`. The falling edge moves to cycle 53. The example below does the edit in memory and leaves the original file alone.

```python
from pathlib import Path
from tools.assembler import assemble

source = Path("programs/pulse.asm").read_text()
words = assemble(source.replace("DELAY 19", "DELAY 49"))
print([f"{word:06X}" for word in words])
```

The assembler produces seven 24-bit words. The host sends each as three bytes, high byte first. A delay counts **engine clocks**, so changing the host SPI frequency changes loading time without changing the pulse.
