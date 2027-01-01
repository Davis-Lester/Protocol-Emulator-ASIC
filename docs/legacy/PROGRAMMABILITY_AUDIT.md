# Post-fabrication programmability audit

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

For the current engine-only design see the [competition guide](../COMPETITION.md).
This historical audit covers source revision `9c8570a`, which includes the Ethernet
reset repair at `9de4db3` and the KV260 host work through job 1816.
The historical frozen pin-engine baseline is `a44dfb0`. Its source and
routed artifact identities are recorded separately from the later USB
and Ethernet integrations. [Frozen-engine manifest](../../config/frozen-engine.json)

## Competition alignment

The supplied competition announcement makes flexibility the primary judging
consideration and gives no numerical weights. It asks whether fabricated
hardware can be programmed for protocols beyond its original examples.
Protocol demonstrations, architecture, verification and a clear write-up
contribute to the assessment. Concurrency and multiple roles are optional
advantages. The FAQ also values on-chip line coding, CRC and clock recovery
for USB and Ethernet.

UART, SPI, I²C, JTAG, SWD and PS/2 all use the same reloadable instruction
engine. PS/2 has especially clear historical evidence of reuse of identical
routed hardware. That evidence distinction applies to verification coverage,
while the other engine protocols also have programmable timing and pin
behavior.

The dedicated USB and RMII modes establish working timing and packet
handling. Their fixed policy and data paths contribute less evidence of
unanticipated protocol support than the shared instruction engine.
Changing USB descriptors alone addresses device identity and application
format. Broader flexibility needs a measured proposal for programmable
sampling and launch events, shifts, saved-data decisions, and reusable
encoding or CRC assistance. The existing blocks provide reference behavior
for assessing that proposal.

Prioritize a bounded architecture specification and an executable model
showing multiple protocol profiles on the proposed shared mechanisms.
Include buffer ownership, deadlines, host stalls and cycle budgets before
choosing ISA additions. Then measure area and timing against the current
implementation. A new-protocol demonstration on frozen hardware provides
the acceptance test for flexibility.

This historical comparison reflects the competition materials available at the time.


## What a user can change

The SPI host can stop the engine, load and commit a new instruction image,
configure open-drain outputs, and start the program. Reload after reset or
deselection. The image controls each protocol pin's value and direction,
the schedule of pin edges, shifts and sample points, wait timeouts and
branches on live pin levels. SPI FIFOs can supply new operands or return
received data while an image runs. The chip provides one instruction engine,
64 volatile 24-bit words, 16 opcodes, one eight-bit loop counter, and two
four-byte FIFOs. Its host SPI framing, supported opcodes, instruction
timing and pin input synchronization are fixed by the RTL.
[ISA and SPI contract](ARCHITECTURE.md)
[Engine RTL](../../src/protocol_core.v)
[Host SPI RTL](../../src/protocol_spi.v)

The top samples two mode straps during reset. Set `ui[3]` and `ui[4]` low for the
engine, set `ui[3]` high for low-speed USB, or set `ui[3]` low and `ui[4]`
high for Ethernet. USB takes priority if both straps are high. The engine
examples assume a 20 MHz external clock. USB uses 24 MHz. RMII uses a shared
50 MHz PHY reference. Mode selection changes which block owns the shared
protocol pins and receives SPI commands. Select the mode and its clock
with reset asserted. [Historical top](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/blob/9c8570a357e7b246a37beb599f310e0d6d40f286/src/protocol_emulator.v)
[Mode and wiring guide](../info.md)

| Protocol | Changed with a program image | Changed while using that image or mode | Hardware and example limits |
| --- | --- | --- | --- |
| Timed GPIO | Pins, levels, direction, pulse widths, and response to pin inputs. The pulse example takes 7 words. | Open-drain mask while stopped. Host loads, starts and stops the sequence. FIFO data is available to images that use it. | One timed sequence controls eight shared pins. Delay and input sampling resolution follow the system clock. [Pulse example](../../programs/README.md) |
| UART | TX or RX, pin selection, bit timing and framing logic. The literal TX, FIFO TX and RX images each take 13 words and use 8N1. | FIFO TX accepts new bytes. RX returns decoded bytes. The literal transmit image embeds its byte in microcode. | The supplied TX and RX images run separately. Other rates or framing require recomputing and testing instruction timing. [UART images](../../programs/uart_tx.asm) · [FIFO TX](../../programs/uart_fifo_tx.asm) · [RX](../../programs/uart_rx.asm) |
| Peripheral SPI | CPOL/CPHA, bit order, pin assignments, clock timing and chip-select policy. Modes 0 through 3 take 19, 18, 19 and 18 words. | New TX bytes and paired RX bytes. | The examples clock 1 MHz from the 20 MHz engine and assert CS separately for each byte. The host loading link uses its own fixed SPI mode 0. [Peripheral SPI guide](../guides/examples.md#talk-to-an-spi-peripheral) |
| I²C | The generator selects 100 or 400 kHz and write-only or read-ending behavior. The images take 46 or 64 words respectively. Pin timing, timeout and bus control are in the image. | Seven-bit address, data, transfer length, and control tokens for repeated START and ACK/NACK. A compatible loaded image can serve different targets and payloads. | The examples implement a single controller and bounded clock stretching. Target mode, multi-controller arbitration and ten-bit addressing would require additional work. Open-drain operation needs compatible pull-ups. [I²C guide](../guides/examples.md#talk-to-an-i2c-target) · [Generator](../../tools/i2c.py) |
| JTAG | TCK edge timing, pin roles and one TCK pulse per FIFO token in a 14-word image. | FIFO tokens select TMS and TDI per clock. Host code selects TAP path, IR or DR, scan width and data, and extracts TDO from replies. | One FIFO token and one reply per TCK. The engine can wait with TCK low during host service. [JTAG guide](../guides/examples.md#scan-a-jtag-target) · [Token generator](../../tools/jtag.py) |
| SWD and SWJ | The 50-word direct image handles line reset, turnaround and DPIDR reads. A 64-word image adds JTAG-to-SWD selection. | Host tokens clock sample bits and end reception. Host software decodes ACK, checks parity and can retry WAIT up to its configured attempt limit. | The examples cover a single-drop DPIDR read with default turnaround. The request byte is embedded in the image. General DP/AP transactions, writes and multidrop would require new software and validation. [SWD guide](../guides/examples.md#read-a-serial-wire-debug-port-id) · [Host logic](../../tools/swd.py) |
| PS/2 | The 28-word receive image checks framing and odd parity. A 60-word image adds open-drain request-to-send, a literal Echo command and electrical ACK handling. | Scan codes and the Echo reply are read through the RX FIFO. The keyboard supplies the serial clock. | Transmitting a different command requires a new image and review of its parity and stop handling. The supplied image sends `EE`. [PS/2 receive guide](../guides/examples.md#receive-ps2-keyboard-scan-codes) · [Echo guide](../guides/examples.md#send-a-ps2-keyboard-echo) |
| USB low-speed HID device | Uses the dedicated USB mode. The SPI front end exposes report staging and commit at `0x40` and `0x41`. | SPI controls the eight report bytes. The USB host can assign an address, select configuration, change HID idle rate, and set or clear interrupt endpoint halt within the implemented request set. | The USB serializer, timing, VID/PID, descriptors, single vendor-defined HID interface, eight-byte input-report format and 10 ms endpoint interval are compiled into RTL. A different device identity, report layout or USB class requires an RTL extension. An external transceiver provides electrical signaling. [USB SPI interface](../../src/usb_report_spi.v) · [HID RTL](../../src/usb_hid_device.v) · [Pinout](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/blob/9c8570a357e7b246a37beb599f310e0d6d40f286/docs/info.md#low-speed-usb-hid-mode) |
| 10 Mb/s Ethernet RMII MAC | Uses the dedicated RMII mode. SPI packet commands are `0x60` through `0x66`. | Host chooses TX header and payload bytes, including source and destination MAC fields, then commits 14–124 bytes before padding and FCS. Host can read, seek and release accepted RX frames and run higher-layer packet logic in software. | RTL fixes full duplex, ten 50 MHz clocks per dibit, padding, CRC-32, preamble, interframe gap, 64–128-byte on-wire length including FCS and excluding preamble, and one slot per direction. External PHY supplies synchronous RX_DV and needs its own link configuration. [RMII mode and commands](../../experiments/ethernet_rmii/README.md#integrated-asic-mode) · [MAC RTL](../../src/rmii_mac.v) |

## What the evidence supports

**PS/2 Echo is the clearest frozen-hardware extension.** The reviewed Echo
commit `759216b` has identical `src/`, `info.yaml` and GDS workflow inputs
to `a44dfb0`. Its archived routed Verilog and OASIS match the reviewed
I²C baseline byte for byte. The gate-level pin test exercised the new
program, including request-to-send, Echo readback, error handling and
recovery. Physical keyboard interoperability remains open.
[PS/2 Echo gate-level and physical review](README.md#the-first-layout-reuse-test)

**Timing can change through an image alone.** At a constant 20 MHz the v1
cycle model transmitted the same `0x96` 8N1 frame at 174 and 347 clocks per
bit, approximately 114,943 and 57,637 baud. Both images used 13 words.
The slower variant adds 173 to each of the four `DELAY` operands in
`uart_tx.asm`. The model matched every driven clock and confirmed HALT
released P1. The variant is a cycle-model check. The existing 115200-baud
UART demo and SWD reads also have internal KV260 evidence.
[UART program](../../programs/uart_tx.asm)
[KV260 UART and SWD evidence](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/blob/cd0ee558502e92863050afbb81aa2e70c6501ccb/docs/HANDOFF.md#verified-job-1800-build-evidence)

**USB and Ethernet expose application data on their dedicated wire
engines.** The USB ASIC candidate `e5973aa` passed its reviewed GDS,
precheck and gate-level tests. USB job 1809 verified an internal FPGA
HID link. Ethernet job 1816 used build source `486298f` and verified
internal FPGA RMII at a measured 50.018 MHz, including SPI packet
readback, overlap, corrupt FCS rejection, and reset recovery. Both
external cable demonstrations remain open. The reviewed Ethernet ASIC
run at `dd68487` passed physical timing and failed at functional gate
level. Qualification for reset repair `9de4db3` awaits its matching
routed and gate-level results.
[USB physical and internal FPGA evidence](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/blob/cd0ee558502e92863050afbb81aa2e70c6501ccb/docs/HANDOFF.md#usb-fast-corner-hold-repair)
[USB job 1809](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/blob/cd0ee558502e92863050afbb81aa2e70c6501ccb/docs/HANDOFF.md#kv260-internal-usb-hid-experiment)
[Ethernet hardware evidence](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/blob/cd0ee558502e92863050afbb81aa2e70c6501ccb/docs/HANDOFF.md#job-1816-build-archive-review)
[Ethernet gate-level reset repair](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/blob/cd0ee558502e92863050afbb81aa2e70c6501ccb/docs/HANDOFF.md#rmii-gate-level-reset-repair)

## Gaps to track

- **Program space.** I²C read and SWJ selection plus DPIDR already use
  all 64 words. New behaviors in those images need fewer instructions or
  a larger engine. The pin engine branches on live synchronized pins.
  Host code handles decisions on saved values such as SWD ACK and parity.
- **Host service.** Four-byte FIFOs buffer short gaps. JTAG and SWD still
  use one FIFO item per wire bit or clock in the checked examples.
  At a 1 MHz host SCK, four-byte burst writes and reads require 136
  SPI clocks for four request/reply pairs. That sets a theoretical
  ceiling of about 29,412 pairs/s before CS gaps, polling and host latency.
  Peak pin clock speed and sustained service rate are separate measurements.
  [Transport calculation](../../tools/transport_candidates.py)
- **USB customization.** The existing eight-byte report supports new
  application payload meanings on the host. Configurable descriptors and
  endpoint policy would be a separate architectural feature. One candidate
  is a bounded descriptor table that the SPI host can load before attach.
- **Ethernet customization.** Packet bytes and host-side packet handling
  support different traffic patterns. New line rates, larger buffers and
  a different PHY interface need changes to the MAC datapath and a fresh
  timing and interoperability review. The internal demo exercises the
  64–128-byte framing window.

For the post-fabrication demonstration, load the I²C controller and PS/2
Echo images through the same host SPI port and show each on its respective
bus. Cite the identical routed OASIS and netlist alongside the gate-level
protocol results. Show USB report updates and RMII packet exchanges as
separate examples of application data controlled after fabrication.
