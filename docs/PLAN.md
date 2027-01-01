# How the design evolved

[Current design](ARCHITECTURE.md) · [Engineering history](legacy/README.md)

The original engine changed pin levels one instruction at a time. That made it flexible, but receiving a byte could occupy the whole instruction stream. The design evolved around the work each program needed to do concurrently.

| Constraint | Design response | Demonstration |
| --- | --- | --- |
| Software sampling ties up the engine. | Give the receiver and transmitter their own timing. | [UART and SPI overlap](guides/engine.md) |
| A transfer can finish while the program is busy. | Queue requests and completions, then let software choose when to service them. | [Backpressure](guides/engine.md#when-a-queue-fills) |
| A pulse length depends on changing data. | Shift a bit and add a conditional delay in one instruction. | [FOLD](ARCHITECTURE.md#vary-a-pulse-with-data) |
| A four-byte FIFO needs frequent host service. | Reuse the 16-byte store for stopped uploads and replay. | [Protected SENT playback](evidence/KV260_FULL_CRC.md) |
| A sender can retry a write after losing its reply. | Remember the immediately preceding transaction in software. | [Retry behavior](evidence/TRANSACTION_GATE.md) |

The [physical design](guides/layout.md) shows the area and routing cost of these choices.
