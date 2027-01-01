# Loading programs and data over SPI

[Documentation](../README.md) / [Pinout and first pulse](../info.md) / Host commands

The host sends **commands** on fixed pins. The chip executes **instructions** on P0–P7. Sending `03` over SPI appends a word to program memory. The chip only executes that word after the host commits the program and starts it.

## Read a reply

Use mode 0, MSB first. Keep CS low across the request and response. Allow at least eight system clocks between CS and SCK edges, including each SCK half-period and the gap between frames. Each row below is a complete transaction. All wire bytes are hexadecimal.

| MOSI | MISO after the request | Meaning |
| --- | --- | --- |
| `0C 00 00 00 00 00` | `00 02 01 FF` after reset | Success, two bytes, base decoder active, all features present. |
| `0D 04 00 0A 00 40 00 00` | `00 00` | Select ISA 2 with a 10-clock serial half-period and a 64-clock FIFO timeout. |
| `0C 00 00 00 00 00` | `00 02 02 FF` | Confirm extended decoding before loading. |

The request starts with an opcode and a payload length in **bytes**. Send that many data bytes. Clock out the status and reply length with two zeros, then send one more zero per reply byte. [The Python helper](../../tools/spi_host.py) checks both fields. An accepted command can take effect before the host finishes reading its reply.

Status `00` means success. `01` means unknown command, `02` bad length, `03` wrong state, `04` bad count or setting, `05` FIFO full and `06` FIFO empty. Read `00` STATUS for the separate [execution fault](../ARCHITECTURE.md#diagnose-a-stopped-program).

## Replace the program

Wait for an application boundary before STOP. For example, wait for the final UART stop bit and SPI chip-select release. STOP aborts pending work immediately. It does not drain the queues.

| Command | Payload and effect |
| --- | --- |
| `00` STATUS | No payload. Returns decoder version, flags, fault, program counter, TX count and RX count. Flag bits 0–3 mean running, fault, RX data and TX space. |
| `01` STOP | Release the pins and abort execution. The fault remains readable. |
| `09` CLEAR | While stopped, clear faults, working state, host FIFOs and stored data. Preserve the committed program and open-drain mask. |
| `0C` SERIAL_CAPS | Read version and capabilities. Bits 0–7 indicate packed serial, engine receive, packet recovery, byte/CRC, autonomous TX, queued SPI, FOLD and host storage. |
| `0D` CONFIG_SERIAL | Two big-endian 16-bit counts. Half-period ≥ 3 and FIFO timeout ≥ 1. **Invalidates the current program**, even a partial load. |
| `02` BEGIN_LOAD | Send the word count (1–64). This replaces the previous image. |
| `03` WRITE_WORD | Send three bytes, high byte first. Repeat in program order. If uncertain whether a write succeeded, begin the load again. |
| `04` COMMIT_LOAD | Accept only a complete image. Count checking does not verify the contents. |
| `05` CONFIG_OD | Set one mask byte while stopped. A one selects open drain for that pin. |
| `06` START | Run from word zero. Preload any required data and configure peripheral ownership first. |

Use `07` to enqueue one byte or `0A` for a burst of 1–4. Read a byte with `08` or send a count of 1–4 to `0B`. The ordinary host FIFOs each hold four bytes. Read STATUS before retrying a transaction with an uncertain outcome.

## Configure the bridge

The [47-word forwarder](../../programs/crc16_forward_spi.asm) accepts a one-byte payload. It checks the frame before starting SPI. The [switching replay](../../experiments/protocol_swap/replay.py) uses the following settings after installing the program and before START.

| Commands | Settings |
| --- | --- |
| `12` then `11` then `0E` | Packet deadline `1D 4C` (7,500 clocks), engine owner `01`, arm P2 with `01 B3 F5` (435 clocks per bit, eight bits, idle high). |
| `13`, `14`, `15` | Stage then commit the [TX profile](../../tools/tx_ops.py) for P1, engine owned, 435 clocks per bit, 8N1. |
| `18`, `19`, `1A` | Stage then commit the [SPI profile](../../tools/queued_ops.py) for P3–P6, engine owned, 1,280 clocks per half-period. |

For this exact example, the profile writes carry the following payloads. Each cell starts a separate command. Add the length and reply clocks as above.

| Profile | First four bytes | Next four bytes | Final two bytes |
| --- | --- | --- | --- |
| TX | `13` → `01 29 08 00` | `14` → `B3 01 00 00` | `15` → `00 00` |
| SPI | `18` → `01 23 35 0C` | `19` → `00 05 00 00` | `1A` → `08 08` |

The two profiles each occupy **4 + 4 + 2 bytes**. Their multibyte timing fields are little-endian. Use the helpers rather than copying the byte order of `0D`. At 50 MHz these settings give approximately 114,943 baud and a 19.53 kHz peripheral clock.

Read timed RX flags with `0F`. Bits 0–1 give occupancy, followed by armed, framing error, overrun and engine ownership. With host ownership, `10` pops a byte. [Receiver helpers](../../tools/timed_rx_host.py) encode pin, width and idle level. Read TX or SPI status with `17` or `1C`. For host-owned SPI, `1D` submits bytes and `1E` reads completions by count.

After STOP, reselect the receive owner and arm the receiver for another bridge run. Disable persistent TX and SPI profiles with `16` and `1B` before reusing their pins for SENT.

## Replace data without changing instructions

For stored playback, install an ISA 2 program, keep autonomous TX disabled and empty the host TX FIFO. The host and program share **one 16-byte store**. A reservation excludes ordinary START, host TX writes and transmitter configuration.

| Command | Payload and effect |
| --- | --- |
| `24` BEGIN | Send a length from 1 to 16. Replacing a list discards the previous reservation. |
| `20` through `23` BLOCK | Send four bytes per command in ascending order. Pad the last block with zeros. |
| `25` COMMIT | Accept the declared bytes only after all required blocks arrived. |
| `26` PLAY | Send the same length for counted buffer reads, or set bit 7 for cyclic `GET_TX`. Start at word zero and the first byte. |
| `27` STATE | Read owner, declared length and bytes filled. Owner values 0–4 mean empty, uploading, ready, buffer run and cyclic run. |

Counted playback uses `BUF_READ_RX` and the committed length. Cyclic playback uses `GET_TX` with automatic wrap. Mixing these read modes faults with `95`.

For example, five bytes require BEGIN `05`, two blocks with three padding bytes in the second, COMMIT, then PLAY `85` for cyclic replay. A lost reply calls for STATE before retrying. Duplicate blocks and early commits fail. COMMIT checks completeness. It cannot detect a flipped data bit. The [SENT program](../evidence/KV260_FULL_CRC.md) checks the uploaded CRC-16 itself.

STOP cancels an unfinished upload. STOP and HALT preserve a committed list for replay. CLEAR, a new program load, serial reconfiguration, execution faults, reset and deselection invalidate it. After deselection, reset while selected before loading again. See the [storage codec](../../experiments/store_wire/host.py) for an example host implementation.
