## Engine-only profile

This branch implements only the programmable engine. ui[7:3] are reserved
and ignored; uo[7:5] are reserved zero. All uio pins belong to loaded engine
programs. No USB or Ethernet mode can be selected; their SPI opcodes return
BAD_COMMAND. Dedicated USB/Ethernet documentation below is retained as
reference for qualified full-chip revision e907eeb and does not describe
this product. See [the engine-only review](ENGINE_ONLY.md).

## How it works

The pulse engine stores up to 64 instructions of 24 bits each. The host loads
them through a mode-0 SPI target on ui[2:0] and reads responses on uo[0].
OUT sets selected output values, OE sets the corresponding output enables,
DELAY occupies a specified number of clock cycles, and HALT releases all eight
bidirectional pins. STOP, reset and execution faults also release the pins.
The initial system clock target is 20 MHz. The UART TX example uses LOAD_TX, TXBIT, LOOP and DJNZ to send 0x96
on P1 at nominal 115200 baud (8N1). A second UART program fetches SPI-loaded
bytes from a four-byte TX FIFO and drives idle high between frames.
The UART RX program receives 115200-baud 8N1 on P2. Read a byte with
SPI command 0x08 when uo[3] is high. See
[the architecture](ARCHITECTURE.md) for command bytes and timing.

The four SPI controller programs exchange one MSB-first byte per CS assertion
on P0 (CS_N), P1 (MOSI), P2 (MISO) and P3 (SCK). Load the image for the
peripheral's mode, queue bytes with WRITE_TX and read corresponding replies
with READ_RX. A 20 MHz system clock produces a 1 MHz peripheral clock.

## How to test

With the chip selected, clock reset low then release it with host CS high.
Send BEGIN_LOAD with the image length, WRITE_WORD for each assembled word in
big-endian order, COMMIT_LOAD, then START. With the supplied pulse program,
P0 should rise on execution edge 3, fall on edge 23 and release on edge 28.
RUNNING is uo[1] and FAULT is uo[2]. The simulator test drives this sequence
and compares every output edge to the Python reference.

## Low-speed USB HID mode

Select USB with `ui[3]` high while clocking reset low. Supply a 24 MHz
system clock for this mode. Drive both `ui[3]` and `ui[4]` low and use
20 MHz for the engine examples, which count system-clock ticks. The chip latches the mode during
reset. In USB mode `uo[5]` indicates the mode is active and `uo[0]` still
returns host SPI responses.

| ASIC pins | External low-speed transceiver signals |
| --- | --- |
| P0, P1 | VPO, VMO |
| P2 | Active-low transmit enable |
| P4, P5 | VP, VM |
| P6 | SOFTCON |

The board transceiver drives the USB bus. When ASIC output enables drop
during reset or deselection, the board must hold transmit enable inactive
and SOFTCON low. The pin tests model digital transceiver signals. Electrical
compliance and PC interoperability require a board test.

The device sends eight-byte vendor-defined HID input reports. On the
existing mode-0 host SPI interface, send `40 04 b0 b1 b2 b3 00 00`
to stage the first four report bytes. Send `41 04 b4 b5 b6 b7 00 00`
to publish all eight together. The last two returned bytes are status and
response length. Status is 0 for success, 1 for an unknown USB-mode
command, 2 for a length other than four, or 3 for a commit without a staged
first half. A USB retry repeats the pending report until acknowledged.
On ASIC reset the report returns to eight zero bytes.

## 10 Mb/s Ethernet RMII mode

Select RMII with `ui[3]` low and `ui[4]` high during reset. Supply the
ASIC and an external PHY with a common 50 MHz reference. The MAC uses the
PHY's synchronous RX_DV and exchanges 64–128 byte frames including FCS.
Host SPI stages and commits each TX packet and reads and releases each
validated RX packet. `uo[6]` indicates that RMII mode is active.
See the [RMII pinout and SPI commands](../experiments/ethernet_rmii/README.md#integrated-asic-mode).

## External hardware

A host microcontroller or FPGA supplies SPI. A logic analyzer can observe P0,
RUNNING and the system clock. A pull-up or pull-down on P0 allows the released
level to be distinguished from a driven level with an appropriate test pattern.
