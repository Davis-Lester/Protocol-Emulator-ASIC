# Reconfiguration compatibility assessment

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Assessment date 2026-12-02. Source is local/programmable-serial-rtl at
90780bf, including hardware commit f0c43b2. This assessment revises the
v1-focused PROGRAMMABILITY_AUDIT.md using current RTL, experiment images,
host tooling and the uploaded physical results. Recommendations below
are engineering judgments based on the repository. Protocol support
requires a checked program and a defined operating envelope.

## Overall judgment

The current chip can run new externally clocked or software-timed digital
bus behaviors after fabrication through new programs, FIFO data and host
configuration. Its programmable core provides pin-level control and a
packed clocked serial operation, with branches on captured values and
parity. This is a substantial base for a programmable protocol controller.

The practical boundary is a short sequential program with limited data
state, a fixed input synchronizer and small host-serviced FIFOs. USB and
Ethernet retain their dedicated implementations. Their host-controlled
application bytes provide narrower customization than the shared engine.

Keep architecture development focused on programs that expose a measured
limit. The most immediate improvement is a usable v2 software interface
and a verified new-program demonstration. Program capacity and conditional
data manipulation deserve the next architectural experiments. Concurrency,
event capture and shared encoding/CRC assistance need workload-specific
cycle and area budgets before selection.

## What is changeable after fabrication

| Element | User control on current hardware | Fixed boundary |
|---|---|---|
| Program | Stop, load 1–64 words, commit a complete image, start | 24-bit words, decoder semantics, memory depth, no execution during loading |
| Pin assignments | Programs select any of eight engine pins for OUT, OE, WAIT, RXBIT and TXBIT | Packed transfer requires distinct enabled clock/TX/RX roles, and one clock pin per instruction |
| Electrical drive | Stopped-only open-drain mask and programmed output enables | Digital pad voltage, analog signaling and external transceiver requirements |
| Clock and framing | DELAY, programmed edges, software framing, selectable packed CPOL/CPHA, bit order and 1–8 bits | One configured half-period shared by packed operations, changed while stopped; no automatic external-edge paced packed transfer |
| Receive decisions | BRPIN on synchronized live levels; v2 equality branch on saved RX byte or running parity | No arbitrary compare mask, general register file, add/subtract, general XOR/CRC accumulator or direct RX-to-TX register move |
| Data exchange | Four-byte TX and RX FIFOs, atomic host bursts up to four bytes, optional capture-only RX and TX from latch | Host SPI frame format and supported commands; bounded FIFO storage |
| Protocol ownership | OE changes and microcode-controlled turnaround | One executing instruction thread, no independent TX/RX program counters or background event queue |
| Chip mode | Reset straps choose engine, USB or RMII; host selects ISA v2 within engine mode | Blocks share pins and host access through the mode mux; no concurrent cross-mode execution |
| Clock rate | External source supplies the selected mode's clock; programs change cycle counts | No runtime clock synthesizer; divider changes do not create an independent clock domain |
| Persistence | Host can reload software after power-up | Program validity and control state reset; no nonvolatile boot program |

The 50 MHz routed constraint establishes implementation timing under the
supplied constraints. Existing engine examples assume 20 MHz, USB assumes
24 MHz, and RMII uses 50 MHz. Every instruction timing calculation must
use the clock actually applied. A 1 MHz SPI example at 20 MHz becomes
2.5 MHz if its cycle counts run unchanged at 50 MHz.

Packed H=3 is the minimum accepted digital-model setting. At 20 MHz this
corresponds to a theoretical 3.33 MHz active serial clock, before instruction
gaps. It is an arithmetic limit, with peripheral timing and electrical
operation still requiring validation. The implemented packed receiver
samples the historical pin value at its programmed edge through two
synchronizer stages.

## Protocol compatibility

| Workload | Current reconfiguration path | Important remaining limit or development |
|---|---|---|
| SPI controller | Existing programs cover modes 0–3; packed images reduce each to nine words. Programs own CS and direction. | Packed chunks can have gaps. Sustained throughput depends on host service. No demonstrated engine SPI target program. |
| JTAG controller | V1 tokens vary TMS/TDI each clock. V2 packs a fixed-TMS scan and handles final TMS-high exit separately. | Current packed builder is a fixed-width DR example. General IR/DR navigation and variable width need software generation and tests. V1 remains useful for irregular TMS sequences. |
| SWD controller | 56-word v2 image branches on ACK and parity locally; clocks the following phase without host commands. | Example is one single-drop DPIDR read attempt. DP/AP reads/writes, posted transactions, selection and bounded retries need programs, host semantics and validation. |
| I2C controller | Existing v1 images remain available after reset. Pins, timing, clock stretching and transactions are program-controlled. | Read image occupies all 64 words. Packed clocking does not observe external clock stretching during a chunk. Keep stretch-aware edge sequences until a new mechanism is specified. Target mode, arbitration and ten-bit addressing are open examples. |
| UART | Baud and framing can be changed by image. Existing RX and TX programs remain valid. | Packed serial generates a clock and therefore does not directly replace a UART bit timer or asynchronous start detector. Simultaneous independent RX/TX remains an execution-budget question. |
| PS/2 | Existing receive and Echo programs use external clock waits, framing checks and open drain. | Echo occupies 60 words and embeds its transmitted command. General commands and response handling need new software. Packed internal-clock operation is not a drop-in replacement for keyboard-clocked reception. |
| New proprietary synchronous serial profile | OUT/OE, packed TX/RX and saved-byte branches allow different headers, lengths, timing and error paths in a loaded image. | Must demonstrate program fit, host service, safe direction and independent checking. This is a strong next new-program experiment. |
| RS-232/422/485-related serial applications | UART-like framing and timing can be programmed; OE/GPIO can manage an external driver enable where wired. | External electrical transceivers are required. Half-duplex turnaround and any application framing need validation. No new on-chip electrical standard follows from microcode. |
| USB low-speed HID | Host can update eight report bytes; supported USB requests change address/configuration/idle/halt state. | Descriptor and request policy are RTL constants. Packed serial lacks line coding, edge recovery, packet CRC and response scheduling needed for a generic programmable USB engine. |
| Ethernet RMII | Host supplies packet bytes and can implement higher-layer policy in software. | MAC framing/CRC, line-rate handling, buffer sizes and RMII timing are fixed. Generalizing this needs synchronous two-bit RX/TX timing, independent receive handling and measured buffering. |

Compatibility means the relevant controls exist. It does not establish
that every variant above has a correct image, fits in memory or meets a
specific bus timing specification.

## Legacy and host compatibility

Reset selects ISA v1 in the enabled build. All previous instruction
encodings remain valid in ISA v2 as well. The new encodings occupy
previously illegal nonzero operands of opcode E. CLEAR_RX retains its
zero operand encoding. Selecting v2 with CONFIG_SERIAL invalidates the
committed image and incomplete load, clears FIFOs and data state, and
preserves open-drain configuration and a latched fault.

Capability discovery is available through command 0x0C. CONFIG_SERIAL at
0x0D takes a 16-bit H and a 16-bit nonzero FIFO admission timeout. Both are
stopped-only configuration fields. Reset/deselection returns to v1.
STOP and CLEAR preserve v2 selection. Returning to v1 currently requires
reset/deselection rather than a stopped-only ISA-select command.

Existing v1 host scripts should use a reset-to-v1 initialization sequence.
A client that insists STATUS version equals 1 can reject a v2 session even
when its program encodings are compatible. The released host interface
needs a loader that negotiates the active version and feature mask and
then configures timing before loading.

The ordinary tools/assembler.py exposes only v1 mnemonics. The new image
builders return actual encoded words, but they use experimental helper
functions and manually patched branch targets. This leaves the hardware
more flexible than the user-facing software. Add explicit v2 source
syntax, labels, capability-aware loading, disassembly and repeatable
example commands before treating v2 as a usable public interface.

The SWD FIFO can expose data before final parity has been checked. Its
four result bytes remain present on a parity trap. For this image, the
host must validate terminal success and expected byte count before
accepting the bytes. Define this behavior in a reusable result API so
applications cannot accidentally accept tentative or stale output.

## Changes worth prioritizing

| Priority | Improvement | Reason and acceptance evidence |
|---|---|---|
| 1 | Complete the v2 assembler and host interface | Programs should be readable and loadable by a user. Round-trip assembly/disassembly, deliberate version negotiation, configuration/reset tests and clear result validation establish usability. |
| 1 | Verify v2 through gate-level pins and on a fixed FPGA bitstream | Existing GDS gate-level regression covers legacy behavior. Run packed SPI/JTAG/SWD, FIFO stalls, parity faults and aborts on the routed design, then demonstrate a fresh program on one unchanged bitstream. |
| 2 | Measure memory pressure with two substantial new programs | SWD uses 56/64 words, I2C read uses 64/64 and PS/2 Echo uses 60/64. Try shared cleanup code and program factoring, then compare a bounded memory/call/loop extension if fit still blocks useful behavior. |
| 2 | Evaluate saved-data operations using a concrete workload | Equality and parity branches support current ACK handling. Masked comparisons, RX-to-TX moves, XOR or bounded counters may unlock packet parsing, dynamic replies or generic checksums. Add the smallest demonstrated useful set. |
| 2 | Model sustained host traffic and service gaps | Four bytes only cover 32 µs at a continuous 1 Mbit/s packed stream. Deeper FIFOs absorb longer gaps but leave steady-state host bandwidth unchanged. Evaluate streaming duplex commands and FIFO depth together. |
| 3 | Evaluate external-edge/event capture and independent RX scheduling | Needed for simultaneous UART RX/TX, unsolicited traffic, and externally paced packet interfaces. First model deadlines and lost-event behavior on one thread, then compare the minimum additional execution hardware. |
| 3 | Evaluate reusable encoding and CRC assistance | USB/Ethernet need workloads showing how programs control framing and decisions while accelerators supply bounded bit operations. Quantify sampled/launch events, CRC updates, buffering and turnaround before choosing an ISA change. |

Physical fanout repair remains required for closure but does not alter the
assessment of software flexibility. Runtime H is global to packed
operations. A per-instruction timing profile becomes useful if a real
program needs multiple serial rates in one execution without stopping.
Similarly, receive parity is currently accumulated only by packed RX.
Legacy RXBIT retains its v1 shifter behavior. Document this distinction
or extend flag semantics deliberately before combining those operations.

## Recommended architecture decision

Continue with the shared engine and make v2 practical to program. Prove
a new serial profile with different timing/framing and received-data
decisions on a fixed hardware identity. Use that exercise to decide
whether memory, data operations or event handling is the next bottleneck.

Keep USB and Ethernet as evaluated options while measuring their isolated
area and identifying which behavior could be exposed to a shared engine.
The current full-chip utilization of 64.72% does not give a direct area
budget for a proposed feature. Added routing, clock load and hold repair
must be included. This assessment supports no claim that generic USB,
Ethernet, CAN or arbitrary future protocols will fit without architectural
work.

## Evidence and confidence

- New packed instructions passed 24,419 cycle comparisons in RTL, including
  phase/order/length sweeps, FIFO events and aborts. Benchmarks cover all
  SPI modes, a 32-bit JTAG scan and all SWD ACK values plus bad parity.
- Default-disabled core equivalence was proven. Enabled-build legacy
  encodings retain their meaning by decoder inspection and existing
  regression evidence. Any host session must still select the correct ISA.
- Uploaded f0c43b2 sources match the enabled RTL. Routed timing, DRC,
  LVS, antenna and precheck passed. One fanout violation remains in every
  corner. Existing gate-level tests passed, with v2 instruction coverage
  still open. See PACKED_SERIAL_GDS_REVIEW.md.
- Standalone typical CMOS5L synthesis added 58 registers and about
  10,015 square micrometers versus the disabled core. Full-chip routed
  standard-cell area is 781,947 square micrometers. Those measurements
  have different scopes and should not be subtracted to attribute blocks.
- Internal FPGA demonstrations from older revisions establish protocol
  behavior for those hardware identities. They do not qualify v2 hardware.

Sources are src/protocol_core.v, src/protocol_emulator.v,
src/protocol_spi.v, src/usb_hid_device.v, src/rmii_mac.v,
tools/assembler.py, programs/, experiments/programmable_serial/, and the
uploaded review. This is a source and evidence assessment. No new
architecture, layout, synthesis or protocol implementation was performed
for this document.
