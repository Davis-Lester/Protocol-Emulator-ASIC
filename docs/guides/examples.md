# Protocol examples at 50 MHz

[Documentation](../README.md) · [Host wiring](../info.md) · [Earlier pin tests](../legacy/examples.md)

One clock lasts **20 ns**. The host port stays on the same pins for every program. The eight programmable pins change roles with the image.

| Program | Pins | What to observe |
| --- | --- | --- |
| [Seven-word pulse](../SETUP.md) | P0 output | A 400 ns high interval. Change `DELAY 19` to `DELAY 49` for 1 µs. |
| [64-word SENT](../evidence/KV260_FULL_CRC.md) | P0 output | The program checks the sensor list before generating a frame. A corrupt list leaves P0 released. |
| [29-word NEC](../evidence/PROTOCOL_SWAP.md) | P0 output | The digital envelope encodes `34 CB 96 69`. An infrared transmitter still needs a carrier and driver. |
| [47-word UART/SPI bridge](host.md#configure-the-bridge) | P1 TX, P2 RX, P3 SCK, P4 MOSI, P5 MISO, P6 active-low CS | The test loops P4 back to P5. All eight SPI samples occur during the UART reply. |

## Set the wire rate

For 115,200 baud, divide 50,000,000 by 115,200 and round to 434 clocks per bit for the nearest integer setting. The verified bridge uses **435** clocks per bit, about 114,943 baud. Use 435 to reproduce its trace. The peripheral SPI profile uses 1,280 clocks per half-period, giving 19.53 kHz.

For a software-timed waveform, count every instruction between edges. A branch consumes a clock too. Changing the model clock changes the duration of each cycle without rewriting the program.

The [earlier programs](../legacy/examples.md) include I²C, PS/2, JTAG, SWD and standalone UART and SPI. Their timing depends on the original clock. Recalculate delays and timeouts and check the waveform against the peer before using those images at 50 MHz.
