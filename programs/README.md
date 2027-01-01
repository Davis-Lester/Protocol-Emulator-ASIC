# Choose a program

[First pulse](../docs/info.md) · [Assembler](../tools/README.md) · [Pin assignments](../docs/guides/examples.md)

| Goal | Source | What changes |
| --- | --- | --- |
| See an edge | [Pulse](pulse.asm) | Seven words give 20 clocks high. |
| Send or receive UART | [Transmit from a FIFO](uart_fifo_tx.asm) · [Receive](uart_rx.asm) | The program samples or drives one bit at a time. Check the example clock before using its delays. |
| Talk to a peripheral | [SPI mode 0](spi_mode0.asm) · [I²C template](i2c.asm.in) · [PS/2](ps2_rx.asm) · [JTAG](jtag.asm) | Each image defines its own wiring. Files ending in `.in` need the corresponding host helper. |
| Reply to a checked packet | [45 words](crc16_reply_only.asm) · [47 words](crc16_forward_spi.asm) | The second program also forwards the validated byte over SPI. |
| Keep SPI moving | [56 words](crc16_forward_drain.asm) | Read completed transfers while forwarding 1–16-byte payloads. |
| Suppress an immediate retry | [64 words](crc16_transaction.asm) | Retain the last transaction within a running session. See the [sender rules](../docs/evidence/TRANSACTIONS.md). |
| Change pulse lengths with data | [SENT](../experiments/full_crc/sent.asm) · [NEC](../experiments/minimal_delay/nec.asm) | Use the [FOLD encoder](../docs/ARCHITECTURE.md#vary-a-pulse-with-data). |

The CRC programs use ISA 2. Loading the words alone leaves the engine stopped. [Configure the required peripherals](../docs/guides/host.md) before starting.
