# ISA review working baseline

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

This first pass audits source revision 0ae4a5a. It establishes architecture questions and candidate experiments. Clock limits, candidate area, USB and Ethernet feasibility require subsequent measurements and primary specification review.

## Measured program occupancy

Counts were obtained by assembling the checked-in sources with tools.assembler. Template-based I2C and PS/2 transmit variants require their generators and are excluded from this census.

| Program | Words / 64 |
| --- | --- |
| UART FIFO TX | 13 |
| UART RX | 13 |
| SPI modes 0 / 1 / 2 / 3 | 19 / 18 / 19 / 18 |
| JTAG cycle stream | 14 |
| PS/2 RX | 28 |
| SWD DPIDR | 50 |
| SWJ selection plus DPIDR | 64 |

SWJ exhausts program capacity. Increasing memory alone would improve capacity while leaving execution and transport bottlenecks intact.

## Existing constraints found in the contract and programs

- All sixteen opcode values are assigned. Several instructions leave operand bits reserved. A revision needs an explicit version and encoding contract. Existing programs must either retain their semantics or be rejected through a documented version mechanism.
- One eight-bit loop counter prevents direct independent nested counts. TX and RX shifters have no general arithmetic or data-dependent branch facility. BRPIN tests a live synchronized pin, with no branch on a saved RX value.
- OUT, OE, TXBIT, RXBIT and branch each occupy a separate retirement edge. DELAY is relative to instruction execution. A FIFO stall shifts subsequent edge times.
- WAIT observes a level. Programs implement edge sequencing using multiple waits. The two-stage input synchronization and software response latency must enter any external-clock budget.
- JTAG transports one token and one reply for each wire clock. SWD transports one sample token and one reply for each response bit. These are host-bandwidth bottlenecks even when wire timing could run faster.
- Host SPI sends one byte with WRITE_TX using five wire bytes including response. READ_RX uses five wire bytes per received byte. At the documented 1 MHz host SCK, an optimistic continuous stream therefore carries at most 25,000 payload bytes/s in one direction before CS gaps, polling and software delays. This is a calculated ceiling for that command format, not measured throughput.
- Four-byte FIFOs provide limited tolerance for host scheduling. Larger FIFOs absorb bursts but cannot fix sustained transport bandwidth.
- UART TX and RX currently run as separate programs. True simultaneous independent traffic needs an explicit scheduling or parallel datapath proposal.
- PS/2 parity uses duplicated control paths. This is a concrete candidate for a saved parity accumulator or conditional branch.
- Protocol timing constants are assembled for the engine clock. Clock-frequency changes require retiming programs. A runtime timebase must define rounding, phase, and update behavior.

## Candidate experiments in priority order

| Candidate | Workload and measurement |
| --- | --- |
| Burst host FIFO commands | Measure sustained bidirectional payload rate and command overhead. Define partial-transfer, overflow and retry semantics before RTL. |
| Autonomous counted serial transfer | Move a byte or bounded bit count with programmable pins, phase, bit order and sample offset. Compare SPI, SWD and JTAG cycles/bit and host bytes/bit. Keep pin release and turnaround programmable. |
| Saved sample and conditional flags | Compare PS/2 parity and SWD ACK handling with branching on saved data, parity, FIFO state and timeout result. Measure code size and host decisions removed. |
| Programmable event timing | Evaluate an absolute-deadline counter or timer compare alongside relative DELAY. Specify late-event behavior and FIFO starvation. Measure jitter and shortest sustainable waveform. |
| Second counter and wider transfer count | Measure repeated multi-byte and nested-loop workloads before adding state. |
| Shared CRC/encoding assistance | Select concrete protocol modes first. Compare software sequences and parameterized helpers, including state updates at the sampling edge. |
| Concurrent receive/transmit | Compare a second engine, scheduled contexts and autonomous shift hardware with explicit collision and FIFO ownership rules. |

These are alternatives for measurement. They are not approved ISA additions. A general ALU may simplify packet processing but also expands state, decode, verification and timing paths. Compare its benefit against narrowly parameterized shared operations.

## Acceptance evidence for an ISA revision

For each selected protocol mode, specify role, bitrate, external electrical interface, frame length, simultaneous TX/RX requirements, tolerated clock error and worst-case response time. USB and Ethernet remain stretch goals until those choices and normative requirements are reviewed.

Record program words, engine cycles per bit, host bytes per wire bit, longest permitted host pause, RX sampling latency, and deadline/error behavior. Exercise FIFO starvation, asynchronous input phase, clock mismatch, reset, abort and pin turnaround. Retest existing protocols against the cycle model and RTL.

Clock programmability must distinguish the external engine frequency, protocol dividers and receive timing recovery. Divider programming cannot establish a faster safe engine clock. Obtain candidate Fmax through constraints and synthesis/timing analysis, followed by routed timing at the chosen operating points.

Compare total synthesis cell area and the memory/datapath/control breakdown against the existing design, then utilization, congestion and routed timing within the actual generated floorplan. The supplied approximate tile budget is context. Exact competition maximum and usable dimensions remain to be verified.

Memory technology evaluation follows the selected program capacity, fetch latency, buffering and bandwidth requirements. The current checkpoint remains a reproducible reference throughout architecture development.

## Next concrete deliverable

Build a reproducible workload census and cycle/transport measurement harness for existing programs. Use its results to select the first two candidates and write their encoding and timing semantics before changing production RTL.

## First reproducible timing and transport benchmark

Run from the repository root with Python using
`python -m tools.isa_benchmark --output runs/isa-benchmark.json`.
The JSON records the Git revision, input hashes, assumptions, program census,
retired instruction counts, and all event interval distributions.

At an assumed 20 MHz engine clock, the 20,000-cycle runs measured:

| Workload | Repeating interval | Derived ideal rate |
| --- | --- | --- |
| UART FIFO TX | 1,740 cycles per byte | 11,494 bytes/s including 8N1 framing |
| SPI modes 0-3 | 184 cycles per byte | 108,696 byte pairs/s |
| JTAG | 22 cycles per clock/token | 909,091 clocks/s |

SPI within-byte rising-edge spacing is 20 cycles. The interval distribution
also records initialization and inter-byte gaps. Constant-zero external inputs
provide execution timing, without independently checking a responding device.
The model host supplies and drains FIFOs atomically at engine-clock speed.

Separately, the existing framed host transport needs 40 SPI clocks to write
one TX byte and another 40 to read one RX byte. At 1 MHz this caps duplex
throughput at 12,500 byte pairs/s before CS gaps, polling, and software latency.
JTAG uses one such pair per wire clock. SWD response sampling uses one pair per
response bit, excluding setup and cleanup. These are analytical ceilings for
the current host framing, rather than measured Linux throughput.

Prioritize burst FIFO transport together with packed autonomous serial
transfers for the first candidate specification. Burst transport amortizes
framing; packing multiple wire bits per FIFO item addresses per-bit traffic.
Measure both independently and in combination. Timing-table and FIFO-depth
changes alone cannot remove this sustained bandwidth mismatch.

The benchmark currently covers the static program census and ideal-service
UART TX, four SPI modes and JTAG timing. Timed host service, RX jitter,
SWD ACK handling, PS/2, generated I2C variants and candidate implementations
remain follow-up work. Existing 52 Python checks and infrastructure checks
passed after introducing the harness.
