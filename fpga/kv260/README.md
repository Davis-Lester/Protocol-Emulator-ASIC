# KV260 demonstrations

The FPGA supplies a host and digital peers around the programmable engine. A host loads the instructions at run time. A monitor checks pin direction, output values and timing. The test clock is approximately 20 MHz, so an interval of 50 clocks lasts about 2.5 µs here and 1 µs at the ASIC target.

| Fixture | What it exercises |
| --- | --- |
| [F3](../../docs/evidence/KV260_FULL_CRC.md) | Check the uploaded sensor list before starting SENT. |
| [F4](../../docs/evidence/KV260_SWAP.md) | Change from SENT to NEC and UART/SPI, then restore SENT without reset. |
| [F5](../validation/README.md) | Load new wire protocols and retry policies. [Job 2444](../../docs/evidence/KV260_F5.md) reports the results. |

These builds share infrastructure in this directory. Use the preparation command for the specific fixture. Keep its firmware, executable, manifest and logs together. Older [packet](../../docs/legacy/KV260_PACKET.md) and [receiver](../../docs/legacy/KV260_AUTONOMOUS_RX.md) experiments exercised earlier designs. The USB and RMII fixtures target blocks removed from the [current layout](../../docs/guides/layout.md#why-usb-and-ethernet-came-out).
