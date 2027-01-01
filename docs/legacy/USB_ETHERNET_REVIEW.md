# USB and 10BASE-T architecture review

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Baseline 4eebc99 records the verified KV260 build for four-byte FIFO bursts.
The ASIC has a 20 MHz design target, 64 × 24-bit program memory, four bytes per
host SPI FIFO and eight programmable pins. The first prototypes below use one
protocol profile at a time and retain the existing dedicated host SPI pins.
Select the external clock for the profile before releasing reset. Retain
the 20 MHz operating point for existing programs and their timing assumptions.
The proposed clocks and packet memories need separate CMOS5L area and timing
evidence. [Current architecture](ARCHITECTURE.md)

## USB target

Prototype a USB 2.0 low-speed device at 1.5 Mb/s with one vendor-defined HID
interface. Demonstrate enumeration on a PC through control endpoint EP0, then
return an eight-byte report from interrupt IN endpoint EP1. Use a captive
cable and an external low-speed transceiver, with a TUSB1106-Q1-class part as
the electrical reference. Full-speed at 12 Mb/s is a later experiment. Low
speed supports eight-byte control and interrupt payloads. [USB 2.0, §§5.5.3, 5.7.3 and 7.1.6](https://www.usb.org/document-library/usb-20-specification)

| ASIC pin | Proposed transceiver hookup |
| --- | --- |
| P0, P1 | Drive VPO and VMO for transmit line states |
| P2 | Drive active-low OE. Arrange for the board to hold it inactive when the ASIC releases its pins. |
| P3, P4, P5 | Read differential RCV and single-ended VP and VM |
| P6 | Drive SOFTCON to control attach |
| P7 | Spare, or conditioned VBUS-valid input if required by the board power design |
| clk | Proposed external 24 MHz prototype clock |

Strap the transceiver for low speed and define its suspend and attach behavior
in the board design. The transceiver handles the cable-facing levels and
drive. The ASIC classifies J, K and SE0 from the receive signals, uses SE0 to
recognize EOP, keep-alive or bus reset in context, and generates the transmit
line states. Verify actual pad voltage compatibility, signal propagation and
pin release with the chosen board. [TI transceiver pinout and application diagrams](https://www.ti.com/lit/ds/symlink/tusb1106-q1.pdf)

Receive has to recover phase from the incoming transition stream. Start with
a 16-samples-per-bit clock-enable scheme at 24 MHz. Detect SYNC, keep a phase
counter aligned to qualified J/K transitions, and sample near bit center.
Check the window across phase, drift, jitter, transceiver skew and digital
synchronizer latency. On TX, run a deterministic 16-tick bit timer and
form EOP on the wire. The 20 MHz baseline yields 13⅓ ticks per low-speed
bit and 1⅔ per full-speed bit. A full-speed design at 48 MHz would have
four sample ticks per bit, as in OpenTitan's full-speed implementation.
[USB 2.0, §§7.1.8, 7.1.11–7.1.13](https://www.usb.org/document-library/usb-20-specification) · [OpenTitan clocking](https://opentitan.org/book/hw/ip/usbdev/doc/theory_of_operation.html)

Use a streaming NRZI codec and bit stuffing counter that continues across
byte boundaries. Validate PID complement, token address and endpoint, CRC5
on the token fields and CRC16 on data. Keep the stuffed bits outside the CRC.
Recognize and generate the proper EOP and reject invalid packets before
publishing bytes. Handle reset to address zero, SETUP with its reserved
buffer, SET_ADDRESS after the status stage, descriptor and configuration
requests, DATA0/DATA1 and retransmission. Retain an IN packet until ACK.
Re-ACK a valid duplicate OUT without delivering a second copy. Return NAK or
STALL where the endpoint and transaction state call for one. Budget a
dedicated eight-byte SETUP slot, separate eight-byte EP0 RX and TX slots and
an eight-byte EP1 TX slot. Allow separate space for descriptor data and
endpoint state. [USB 2.0, Chapters 7–9](https://www.usb.org/document-library/usb-20-specification)

The response deadline is measured from incoming EOP's SE0-to-J transition
to outgoing J-to-K. USB 2.0 specifies a two-bit minimum at the responding
device and a less-than-7.5-bit captive-cable maximum at the Series A plug.
Those nominal values are 1.333 µs and 5.000 µs at 1.5 Mb/s, or 32 and 120
ticks at 24 MHz, at their respective measurement points. Target a 3–5-bit
response in the digital prototype, 48–80 nominal ticks from the modeled
line boundary. Verify the actual window including phase, cable, transceiver
and pad delays at the specified observation points. Schedule handshake or
preloaded IN data locally. One byte on the 1 MHz host SPI alone takes
8 µs. [USB 2.0, §7.1.18.1](https://www.usb.org/document-library/usb-20-specification)

## Ethernet target

Prototype a 10 Mb/s full-duplex 10BASE-T MAC with a DP83848I-class PHY in
RMII mode. Exchange tester-generated raw Ethernet frames with a configured
10 Mb/s full-duplex link partner and verify RX and TX independently, then
overlap them. The PHY handles cable signaling, including Manchester coding,
link pulses and the receive clock recovery. Configure speed, duplex and
interface through board straps and external MDIO access as needed. The test
fixture needs a peer that can actually operate in the selected mode.
[TI PHY datasheet, §§4.3–4.5, 4.9 and 6.4](https://www.ti.com/lit/ds/symlink/dp83848i.pdf)

| Interface | Pin and clock budget | Prototype implications |
| --- | --- | --- |
| RMII, selected | Six data/control signals plus shared 50 MHz REF_CLK. One extra pin for optional RX_ER. | Fits the eight programmable pins plus dedicated clock with the host SPI pinout intact. One shared synchronous clock. |
| 10 Mb/s SNI on DP83848I | Seven signals including COL and separate PHY-driven 10 MHz TX_CLK and RX_CLK | Fits the raw pin count. Requires source-synchronous clock capture in two domains and crossings to the host domain. |
| 10 Mb/s MII | At least 12 signals for four TX and four RX lines, two qualifiers and two PHY clocks | Exceeds the current eight-pin engine port. Requires a wider pin interface. |

The selected map uses P0–P1 for TXD, P2 for TX_EN, P3–P4 for RXD, P5
for PHY RX_DV and P6 for optional RX_ER. P7 stays available. This TI part
offers RX_DV separately in RMII. A PHY with only CRS_DV requires the RMII
CRS_DV decode path and a new timing check. Drive the PHY reference input
and ASIC dedicated clk from the same qualified external reference. At
10 Mb/s carry one dibit per ten reference clocks (200 ns), or one byte
per 40 clocks. TX holds each dibit across its scheduled interval. RX must
acquire symbol phase relative to valid/preamble and handle the PHY's
10 Mb/s receive boundary semantics. Verify start phase, all ten possible
REF_CLK alignment offsets, the last symbol, and tail handling against an
independent PHY model and actual PHY traces.
[TI PHY datasheet, §§4.4, 5.6 and 6.4.2–6.4.4](https://www.ti.com/lit/ds/symlink/dp83848i.pdf)

Constrain the PHY launch and capture paths as source-synchronous. For
example the TI tables give 4 ns TX setup and 2 ns hold, and 2–14 ns RX
output delay relative to X1. With a 20 ns period, the 14 ns figure leaves
6 ns before next rising-edge capture for setup, route and skew when using
that edge. Run STA with actual board, pad, and clock delays. A 10 Mb/s
RMII link still requires a 50 MHz reference and the current 20 MHz GDS
constraint cannot qualify that mode. An early 20 ns timing experiment must
include the RMII I/O budget as well as the retained engine paths.
[TI PHY datasheet, §5.6, RMII transmit and receive timing](https://www.ti.com/lit/ds/symlink/dp83848i.pdf)

The ASIC generates and recognizes preamble/SFD, transmits at least 96 bit
times of gap between frames and computes/checks the Ethernet CRC-32 FCS
over destination address through padding. For the first experiment support
untagged 64–128 byte frames including FCS, with one 128-byte TX slot and one
128-byte RX slot. An accepted transmit starts only after its bytes and
length are committed. On RX, drop and count CRC errors, undersize, frames
above the configured cap and arrivals with no free slot. Publish a received
frame only after the FCS and length checks. Limit the host demonstration
to spaced short frames, then test simultaneous directions with prefilled TX
and reserved RX capacity. A minimum 64-byte frame takes 57.6 µs on the wire
including eight preamble/SFD bytes, and the minimum transmit gap is 9.6 µs
or 480 reference ticks. A 128-byte frame takes 108.8 µs before the gap.
A later full-length 1518-byte RX and TX pair would require 3036 bytes before
metadata. The first two 128-byte slots total 256 bytes, already greater than
the 192 raw bytes of current program memory.
[IEEE 802.3 working group frame layout](https://www.ieee802.org/3/by/public/May15/sun_3by_01_0515.pdf) · [Microchip Ethernet controller reference, §35.7](https://ww1.microchip.com/downloads/en/DeviceDoc/60001155D.pdf)

At 1 MHz host SPI, each four-byte write needs eight SPI bytes and each
four-byte read needs nine. If the transport retained that framing for
packet-buffer access, moving 128 bytes would take at least 2.048 ms in or
2.304 ms out before CS gaps, polls and software latency. The actual four-byte
FIFOs and burst commands cannot stage a whole Ethernet frame. Use packet
slots and host backpressure for the demo. A sustained 10 Mb/s link test
requires an on-chip traffic source/sink or a separately budgeted higher
bandwidth host path.

## Shared hardware and ISA implications

| Capability | Proposed contract | Protocol-specific boundary |
| --- | --- | --- |
| Timed I/O | Hardware sample and launch enables with configurable cadence, alignment and start/stop events. Keep sample phase independent of instruction fetch and host FIFO service. | USB aligns to asynchronous J/K transitions. RMII uses an external reference and a dibit cadence. SPI/JTAG/SWD can use generated clock edges. |
| Autonomous streaming | Configure pin roles, symbol width, bit order, buffer range, length and deadline before arming. Report done, received length and errors as events. Provide independent TX and RX progress where needed. | USB also needs bus turnaround and immediate response selection. Full-duplex Ethernet needs overlapping receive and transmit. |
| Streaming CRC | Select polynomial, width, seed, bit order, final XOR and covered range through configuration. Advance the CRC on accepted logical bits. Maintain independent TX and RX state for overlap. | USB uses CRC5 and CRC16 without stuff bits. Ethernet uses reflected CRC-32 over frame data and padding. |
| Packet ownership | Host writes a free TX slot and commits it with its length. The engine publishes validated RX slots. A slot remains owned until explicit release. Reset and abort cancel active transfers and release outputs. | USB retention across retries and Ethernet minimum frame gap require distinct policies. |
| Programmable decisions | Let microcode consume status, branch on events, select prepared replies and configure timers and buffers. Establish a bounded path from receive completion to transmit start. | Try bounded microcode for USB handshake decisions. Add a local automatic ACK/NAK/STALL path if execution cannot meet the measured window. |

The packed-serial candidate assumes a clock pin generated by the engine.
Generalize its transfer model around sample and launch events before
assigning an opcode. Keep generated-clock SPI behavior as one supported
profile, then test recovered-phase USB and reference-clocked RMII as two
independent profiles. Share datapath and packet ownership rules where
they close timing. Keep NRZI, bit stuffing, USB endpoint rules and Ethernet
frame rules in their respective profiles. Preserve the tested v1 decoder
and host commands through explicit version or capability selection.

## Prototype acceptance

1. Model USB receive timing and response scheduling with independent USB
   transactions. Sweep reference phase and allowed drift, then inject PID,
   CRC, stuff, truncation and EOP errors. Check no reply to invalid packets,
   the actual reply window for valid ones and retry correctness. Verify
   reset, repeated SETUP, address timing and polled HID reports on a PC
   after an FPGA transceiver bring-up.
2. Model RMII TX/RX independently with 50 MHz PHY traces. Check byte and
   dibit order, CRC, frame gap, near-boundary valid timing, malformed
   frames, overflow and simultaneous TX/RX. Demonstrate bidirectional raw
   traffic with an independent peer and a packet capture at 10 Mb/s.
3. Use the same golden vectors to compare a narrow shared timed-I/O and CRC
   implementation with profile-specific datapaths. Measure maximum response
   latency, program words, counters and packet storage, generic and CMOS5L
   cell area, and constrained timing. Re-run the existing protocol tests
   before proposing a v2 format. Prototype the 24 MHz USB path first because
   it has the lower clock target and smaller buffer requirement. Treat RMII
   50 MHz timing and concurrent TX/RX packet access as separate feasibility
   checks.
