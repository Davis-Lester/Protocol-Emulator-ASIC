## How it works

The Protocol Emulator ASIC lets a host change the behavior of eight digital pins by loading a small program over SPI. The same pins can send sensor readings, generate a remote-control envelope or forward a UART packet to an SPI peripheral. Changing protocols takes a pause to stop, reload and restart. The chip stays powered and selected.

The engine holds **64 instructions of 24 bits each** and **16 bytes of data**. At 50 MHz a clock lasts 20 ns. Instructions can set pin levels, release a wire, wait for an input or start a transfer. Hardware can receive UART data, send a reply and clock an SPI peripheral while the program continues running.

| Pin | Connection |
| --- | --- |
| `clk`, `ena`, `rst_n` | System clock, chip selection and active-low reset |
| `ui[0]`, `ui[1]`, `ui[2]` | Host SPI clock, MOSI and active-low chip select |
| `ui[7:3]` | Ignored |
| `uo[0]` | Host MISO. Drives zero outside replies. |
| `uo[1]`, `uo[2]` | Program running and latched fault |
| `uo[3]`, `uo[4]` | Receive data available and transmit FIFO space |
| `uo[7:5]` | Always zero |
| `uio[7:0]` | P7 through P0. Each program chooses the role and direction of each pin. |

The fixed host SPI port stays available when the program uses a second SPI bus on the programmable pins. In the bridge example, P1 sends UART, P2 receives it, and P3 through P6 carry clock, MOSI, MISO and active-low chip select respectively.

## How to test

Start with one pulse on P0. It needs no peripheral or extended instructions. Trigger a logic analyzer on the rising edge before sending START.

1. Select the chip with `ena` high. Keep host CS high and SCK low. Hold `rst_n` low for six system clocks, then release it and allow the reset synchronizer to settle. Repeat the reset after deselection.
2. Use mode 0, MSB first. Leave at least eight system clocks between CS and clock transitions and at least eight clocks with CS high between commands. At 50 MHz, use an SCK of 3.125 MHz or slower.
3. Send each row below under its own CS assertion. After each request, **keep CS low and send two zero bytes** to read status and reply length. Both must be zero for these commands. Stop on any error.

| Request bytes in hex, before the two zeros | Purpose |
| --- | --- |
| `02 01 07` | Begin a seven-word program. |
| `03 03 10 01 00` | Prepare a low output. |
| `03 03 20 01 01` | Enable P0. |
| `03 03 10 01 01` | Raise P0. |
| `03 03 30 00 13` | Wait 19 clocks. |
| `03 03 10 01 00` | Lower P0. |
| `03 03 30 00 04` | Hold low for four clocks. |
| `03 03 00 00 00` | Release the pins and halt. |
| `04 00` | Commit the complete image. |
| `06 00` | Start execution. |

P0 rises on instruction clock 3, falls on clock 23 and returns to high impedance on clock 28. Expect **400 ns high at 50 MHz**. The program can finish before the host reads the START reply. Send `06 00 00 00` again to repeat it. If the fault pin is high, read STATUS before clearing it.

See the [instruction set](ARCHITECTURE.md) for the assembly source and the [host guide](guides/host.md) for extended programs, status and storage playback.

## External hardware

Use a compatible SPI host and logic analyzer. Keep other drivers off P0 during this test. Isolate MISO if another target shares the bus. Use pull-ups on open-drain wires and the appropriate interface for the load. The NEC example generates the digital envelope only. An infrared emitter needs a carrier and driver. Reset loses the program and stored data.
