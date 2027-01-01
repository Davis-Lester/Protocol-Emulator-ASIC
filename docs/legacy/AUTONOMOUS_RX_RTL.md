# Autonomous timed RX RTL

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

The new ISA v2 operations let a program consume the timed receiver FIFO,
inspect the captured byte with BRRX, and send a computed selection or
echo using the existing transmitter instructions.

| Instruction | Encoding | Result |
| --- | --- | --- |
| GET_TIMED_RX timeout | 0xE00002 OR timeout shifted left four | Consume the oldest timed FIFO byte into rx_shift |
| MOV_RX_TX | 0xE00006 | Copy rx_shift into tx_shift |

Both instructions require ISA v2. The Tiny Tapeout top enables the
extension. Standalone protocol_core defaults ENABLE_AUTONOMOUS_RX to zero.
SERIAL_CAPS feature bit zero continues to advertise packed serial and bit
one advertises autonomous RX when both receive features are built.
The capability-aware loader rejects a new image on older devices before
issuing STOP or changing their state.

GET retires on a clock with a queued byte, leaving packed parity intact.
Timeout zero waits indefinitely. A positive timeout faults with code 5
on its last empty execution edge. Disabled or host-owned receive faults
with code 1. Sticky framing and overrun take priority over consumption
and report 0x81 and 0x82 respectively. Natural HALT and faults preserve
queued receive state for diagnosis. Outputs release when execution stops.

## FIFO ownership

SPI command 0x11 accepts a one-byte owner, zero for host and one for engine,
while stopped. Wrong length returns 2, running returns 3 and invalid owner
returns 4. A successful owner change flushes queued bytes, partial frames
and sticky errors. It retains the receiver enable and profile settings.
TIMED_RX_STATUS bit five reports engine ownership.

Engine ownership rejects READ_TIMED_RX with status 3. Status remains
readable. Configuring the receive profile retains the owner. STOP, CLEAR,
reset and deselection disarm receive, flush it and restore host ownership.
GET sees pre-edge occupancy. An empty FIFO cannot bypass a completing
frame. A full FIFO can accept that frame when GET consumes its head.

The assembler and disassembler support both operations under --isa 2.
The 16-word programs/autonomous_uart_reply.asm echoes A5 and responds EE
to other bytes. It waits for the next request without host FIFO traffic.
Use tools.serial_host.load to select v2 and commit the image. Then call
tools.timed_rx_host.set_owner(exchange, engine=True), configure P2 with
bit_ticks=174, and START. TX is on P1 with a nominal 20 MHz clock.

## Local verification and cost

The differential runner is
python -m experiments.serial_rx.run_autonomous_rtl. It compares 83,471
execution edges, shifters, pins, PC, fault and receive flags against
AutonomousEngine. Cases include command/reply traffic, exact timeout,
ownership rejection, configuration validation, framing failure, overflow,
STOP, CLEAR, reset, an empty FIFO completing on a GET edge and a full
FIFO completing on a GET edge. The existing packed suite separately compares
24,419 RTL/model cycles and SPI wire transactions. Verilator is 5.026
with GCC 14.2. Behavioral simulation has no PDK device models.

All 104 Python verification tests passed. A Yosys induction proof established
equivalence to the previous packed-plus-timed-RX core when the autonomous
extension is disabled. All 2,266 comparison cells were proven. The proof
log is runs/autonomous-synth/equivalence.log.

The shared official pin bench also loads the new image through host SPI,
injects A5 and 11 on the receive pin, and checks A5 and EE replies through
an independent UART decoder. It checks capability and owner commands.
That focused pin regression passed, printing both TIMED RX PIN CHECKS
PASSED and AUTONOMOUS RX PIN CHECKS PASSED. Its logs are under
runs/packed-rtl-sjtpv869. The complete legacy pin suite still requires
execution in the official RTL and gate-level jobs.

The cocotb and Questa simulation deadlines are 200 ms to accommodate the
additional SPI-loading and reply scenario. The preceding routed suite
consumed 184.2 ms of the former 185 ms deadline.

The same CMOS5L typical library used by the preceding integration study
maps the core at 161,691.99 µm² before the extension and 164,166.76 µm²
with it, an increase of 2,474.77 µm² or 1.53%. This is mapped core area.
The PDK revision is 89d42ee6 and the Liberty SHA-256 is
6f3008e464f55d3813b9d1caecda3ac9d64fcc4fe850e2d36f329b57fcfc45f5.
Commands, input hashes and statistics are under runs/autonomous-synth.

KV260 autonomous request/reply requires an independent peer fixture.
The existing job 1847 fixture provides UART loopback. Board testing and
the official physical flow are pending for the new RTL.
