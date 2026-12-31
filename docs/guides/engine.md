# From assembly to a wire

[Project](../../README.md) / [Documentation](../README.md) / Architecture

Imagine a peripheral that recognizes a short pulse on one wire. You need to decide three things. Which pin will the chip drive? How long will it hold the level? When must it let go so another device can answer?

The instruction engine makes those decisions on clock edges. Each of the eight protocol pins has a value and a separate output enable. Setting the value while the driver is off lets the program choose a safe initial level.

![Host SPI, storage, instruction engine and protocol pins](../images/diagrams/engine.svg)

## Change the pulse

Run `python scripts/workflow.py demo` from the repository root. Open `runs/pulse.csv` and look at `uio_out` and `uio_oe`. Bit zero of each field belongs to P0.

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

## Load a new behavior

![Sequence of mode 0 host SPI commands with hexadecimal opcodes](../images/diagrams/load.svg)

The diagram assumes a selected, initialized chip. Command numbers are hexadecimal. For a complete startup sequence, including CLEAR, serial configuration and electrical connections, see the [pin and loader guide](../info.md).

The host sends a command byte, a payload length and the payload under one active-low chip select. It keeps clocking to read status, response length and any response bytes. For the pulse program, BEGIN_LOAD announces seven words. Seven WRITE_WORD commands follow. COMMIT_LOAD finishes the image.

The [switching test](../../experiments/protocol_swap/replay.py) also configures the peripherals each program needs. It waits for work to finish **before** issuing STOP. STOP aborts pending work. It cannot undo a byte a peripheral has already received.

## Change data without changing code

The instruction memory holds the rules. A separate 16-byte store holds data. In the SENT demonstration, a list contains 24-bit sensor readings and a CRC-16. The same program can play different lists.

The host writes the list while stopped, commits it and starts playback. The program verifies the uploaded list before it drives the pin. It then calculates a smaller CRC-4 for each outgoing sensor frame. These checks protect two different transfers. The [storage specification](../STORE_RTL.md) describes the block commands and cyclic playback. The [corruption test](../KV260_FULL_CRC.md) shows what happens when either upload check fails.

## When a queue fills

![The bridge checks the UART packet and starts two independent output engines](../images/diagrams/bridge.svg)

An SPI controller receives a bit every time it sends one. Even a program that only cares about the outgoing byte has to make room for the incoming result.

| Resource | Capacity | What it holds |
| --- | ---: | --- |
| Host TX and RX | 4 bytes each | Bytes exchanged with the host |
| Autonomous TX | 32 bytes | Data waiting for the serial transmitter |
| SPI requests | 8 bytes | Work waiting for the SPI shifter |
| SPI completions | 8 bytes | Received bytes waiting for the program |

Once all eight completion slots are occupied, the controller cannot launch another byte until a result is consumed. Blindly waiting for more transmit space can leave a program stuck. The [forwarding program](../../programs/crc16_forward_drain.asm) services completions as it works.

The [47-word bridge](../../programs/crc16_forward_spi.asm) provides a smaller example. Find `XFER_RX`, which queues the validated byte. Then find `XFER_POP`, which collects the result. In between, the program can keep building its UART reply.

## Read the implementation

- [Host command decoder](../../src/protocol_core.v) and [SPI transport](../../src/protocol_spi.v)
- [Instruction execution](../../src/protocol_core.v) and [ASIC top](../../src/protocol_emulator.v) and [assembly syntax](../../tools/README.md)
- [Timed receive](../../src/timed_rx.v), [autonomous transmit](../../src/autonomous_tx.v) and [queued transfers](../../src/queued_transfer.v)
- [Original instruction contract](../ARCHITECTURE.md) and [later extensions](../README.md#instruction-reference)
