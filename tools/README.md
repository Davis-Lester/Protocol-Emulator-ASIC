# Software tools

## Assembler

Use Python 3.10+ from the repository root; no dependencies need installation:

```text
python -m tools.assembler programs/pulse.asm -o runs/pulse.hex
python -m tools.assembler programs/pulse.asm -o runs/pulse.bin --format bin
```

Source uses the mnemonics and operand order in `docs/ARCHITECTURE.md`.
Separate operands with commas. Decimal, `0x` hexadecimal and `0b` binary integers
are accepted. Pin operands may be `P0` through `P7`; shift direction may be `LSB`
or `MSB` (equivalent to 0 or 1). Mnemonics/labels are case-insensitive. `#` or `;`
starts a comment. Forward/backward branch labels are supported. There are no
expressions, macros or executable source directives.

```text
again:
    OUT 0x01, 0x01
    DELAY 19
    OUT 0x01, 0x00
    JMP again
```

The assembler enforces instruction ranges, nonzero DELAY/LOOP/TRAP operands,
the 64-word limit, and branch targets inside the loaded program. Output masks
do not restrict which value bits may be present; only masked bits take effect.
Errors include source line numbers and produce a nonzero exit code.

Hex images contain one exactly six-digit word per line, in increasing word
address order. Binary images contain exactly three big-endian bytes per word,
with no header or padding. Both encode opcode[23:20] and operand[19:0] from the
version-one contract. Binary images are instruction data, not complete SPI
request frames. The model CLI reads hex, not binary images.

Assembler and model tests run via `python scripts/workflow.py test-model`.
The SPI pin driver in `test/engine_checks.vh` sends assembled words to the RTL.
The UART and SPI programs use the same assembler and host loading format.
See the [SPI mode and wiring guide](../docs/guides/examples.md#talk-to-an-spi-peripheral).

## USB HID reports

This section and the RMII example below cover historical hardware. The
[current design](../docs/info.md) has no dedicated USB or Ethernet mode.

Select USB mode at reset and supply the 24 MHz ASIC clock. Given an SPI
adapter whose `exchange` callback sends and receives a complete frame with
its own chip-select assertion, publish eight report bytes with

```python
from tools.usb_hid_host import write_report

write_report(exchange, bytes.fromhex("01 02 03 04 05 06 07 08"))
```

The helper stages four bytes and commits the full report in the next frame.
Use one writer on the SPI link. If a transfer fails, a fresh call stages and
commits the entire report again. See the [USB pinout and status codes](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/blob/9c8570a357e7b246a37beb599f310e0d6d40f286/docs/info.md#low-speed-usb-hid-mode).

## RMII packet slots

Select RMII mode at reset and supply its shared 50 MHz clock. The SPI
adapter's `exchange` callback clocks one complete transaction under its
own chip-select assertion.

```python
from tools.rmii_host import commit_tx, read_frame, release_rx, stage_frame, status

if status(exchange).tx_ready:
    stage_frame(exchange, tx_frame)
    commit_tx(exchange)

received = read_frame(exchange)
if received is not None:
    release_rx(exchange)
```

`tx_frame` is 14 to 124 bytes without padding or FCS. Staging replaces
any uncommitted bytes and is separate from commit. If a commit reply is
lost, inspect `status(exchange)` before deciding whether to send a new
frame. `read_frame` starts at byte zero and leaves the RX slot owned, so
a failed read can be retried before release. Use a single owner for the
SPI link while staging or reading a packet.

## Packed serial ISA v2

Assemble with `python -m tools.assembler --isa 2 programs/serial_command_reply.asm -o runs/serial_reply.hex`.
Add `--isa 2 --disassemble` to turn a hex image into source suitable for
reassembly. The version selector defaults to v1.

`SERIAL clock, tx, rx, bits, order, mode, tx_source, rx_destination`
sets clock/data roles, a width of 1–8 bits, MSB/LSB order and SPI mode
0–3. Use `-` for an unused data pin, FIFO or LATCH for the TX source,
and FIFO or CAPTURE for the RX destination. A disabled direction uses
FIFO in its corresponding field. `BRRX value, label` compares the last
RX byte with a value. `BRPARITY value, label` compares accumulated packed
RX parity with 0 or 1. Use CLEAR_RX to begin a new parity calculation.

On a wired FT232H using the same pin mapping as the SWD host, run
`python -m tools.serial_host runs/serial_reply.hex --half-period 10`
with the chip selected, reset released and the required external peer.
Use `--result-bytes 4` for a finite program returning four bytes. The
Python functions in serial_host also accept an existing SPI exchange
callback. Streaming applications must service their FIFOs during execution.

## Packet extension (opt-in ISA v2)

XOR_RX_IMM, BR_TX_RX, RX_OR, RX_OR_IDLE and RX_DISCARD require packet
capability bit 2 in addition to packed/autonomous RX. The loader checks
capabilities before modifying a device and accepts packet_timeout=3000.
See [the instruction and host contract](../docs/PACKET_RTL.md).

## Autonomous TX (opt-in capability bit 4)

ISA-v2 TX_PUT, TX_RX, TX_IMM and TX_DRAIN require autonomous TX capability.
The public assembler/disassembler supports the E...6A encoding. The serial
loader checks capability before modifying state. Use tools.tx_ops.configuration
and configure to stage/commit the versioned record while stopped; disable
and status wrap commands 0x16/0x17. The legacy four-byte FIFO and autonomous
queue have distinct ownership. See docs/AUTONOMOUS_TX_RTL.md for commands,
backpressure, drain and STOP/reset rules. Production default-off hardware
rejects the feature. Host tests use simulated transports only.
