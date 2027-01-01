# Private queued-transfer and event ISA specification

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

This isolated software model extends the full-duplex study at 2e19368, based
on merged main 4ef8613. It advances post-fabrication programmability by giving
one CPU explicit nonblocking wire work, counted completions and local events.
Production assembler/RTL/models/constraints/capability registers are unchanged.
The private compiler/model lives in experiments/full_duplex_isa/. No physical
implementation, synthesis, GDS or KV260 run is included.

## Encoding and compatibility

All words remain 24 bits, programs at most 64 words. Primary layout:
`[23:20]=E, [19:16]=operation, [15:8]=argument, [7:0]=7A`.
No-argument instructions require zero argument. All fields are unsigned.

| Operation | Name | Argument | Effect on accepted execution |
| --- | --- | --- | --- |
| 0 | XFER_PUT | 0 | Snapshot TX latch byte into pending queue |
| 1 | XFER_RX | 0 | Snapshot RX latch byte into pending queue |
| 2 | XFER_IMM | 0..255 | Snapshot literal byte into pending queue |
| 3 | XFER_POP | 0 | Remove oldest completion into RX latch |
| 4 | XFER_COUNT | 0..3 | RX latch = pending count / completed count / pending free / active flag |
| 5 | XFER_DRAIN | 0 | Wait until pending=0 and active=0; completed data may remain |
| 6 | EVENT_WAIT | nonzero six-bit mask | Wait for ANY selected event |
| 7 | EVENT_ACK | subset of 0x18 | W1C new sticky TIMEOUT/ERROR flags |
| 8 | EVENT_TIMEOUT | 0..255 | Set subsequent admission/pop/drain/event wait limit; zero = infinite |

Operations 9..15 and all noncanonical operands are reserved and fault. Branch:
`[23:20]=E, [19:14]=nonzero six-bit event mask, [13:8]=target, [7:0]=8A`.
BR_EVENT branches if ANY selected bit is set. Target must be inside the loaded
program even if the condition is false. No event or queue is consumed.

There are 587 assigned primary words, 3509 reserved primary combinations,
and 4032 assigned branch words. Every assigned private word faults in the
unchanged current model; none silently aliases an existing instruction.
Existing instructions retain their encodings. Private capability proposal is
bit 5 (0x20), not advertised by production hardware. No production host opcode
or version switch is allocated. Use the private compiler/listing only; it
round-trips numeric branch targets and assembles ordinary legacy operations.

## Counted queues and transfer profile

One pending FIFO and one completion FIFO, eight bytes each, are distinct from
legacy host FIFOs and autonomous UART queues. No DMA or mutable buffer pointer
is implied. Submit is a ONE-BYTE descriptor; it snapshots its value at admission
and retires in one CPU tick when pending space exists. Wire shifting continues
independently. On a full pending FIFO the instruction waits; a program needing
no admission wait may first branch on TX_SPACE. Single engine producer prevents
a second producer taking that credit between branch and submit.

Counts exclude the active shifter. Pending free is 8-pending, active is 0/1.
A worker removes one pending byte only when a completion slot is reserved:
`completed + active <= 8`. Therefore RX pressure pauses BEFORE a new byte
starts, without dropping data, duplicating it, consuming a pending byte early,
or holding SCK halfway through a byte. This is more conservative than the
prior scheduling study's completed-shifter holding model.

Host configuration is stopped-only and atomic. Frozen Profile contains clock,
TX, RX, CS pins; half-period 3..65535 cycles; SPI mode 0..3; MSB/LSB; one queue
owner (host or engine); timeout 0..65535. Four distinct P0..P7 pins required.
Default P3 SCK/P4 MOSI/P5 MISO/P6 CS avoids UART P1 TX/P2 RX. Queues belong to
one producer/consumer pair, not simultaneously to host and program. Engine
queue operations with host ownership fault. Host put/pop with engine ownership
reject without fault or mutation. Host bursts 1..4 are all-or-nothing, including
value/count validation. Diagnostic counts do not consume entries.

Canonical ten-byte profile record (private transport-neutral representation):
byte 0 version=1; byte 1 clock[2:0],TX[5:3]; byte 2 RX[2:0],CS[5:3]; byte 3
mode[1:0],MSB[2],engine-owner[3]; bytes 4..5 half-period LE; bytes 6..7 timeout
LE; byte 8 pending depth=8; byte 9 completion depth=8. All other bits reserved.
Default record: `01 23 35 0c 0a 00 00 00 08 08`. No SPI host command framing
for this record is implemented or assigned in this phase.

Profile owns all four pins while configured/running, including the RX input
against conflicting output enables. Open-drain, UART TX and fixed UART RX pin
conflicts reject configuration atomically in either configuration order.
OUT/OE/TXBIT writes to owned pins fault. Legacy blocking SERIAL is disallowed
while this profile is configured, even on other pins: there is one logical
clocked transfer resource. Unrelated GPIO and independent UART RX/TX remain
available. CS idles high and is asserted for EACH BYTE; SCK idles at CPOL.
This candidate does not implement continuous-CS blocks or SPI target mode.

## Edge ordering and timeouts

On each core edge: cancellation wins; otherwise new sticky source events and
the active SPI worker advance before the CPU executes. Completed data can be
popped by the CPU on that edge. Pending work submitted by the CPU cannot start
until the next edge. After a completion there is one separate launch edge
before the next active transfer. The worker admits the existing packed SERIAL
operation on its launch edge, preserving its two-stage receive sampling.
Admission-to-completion is 16H cycles for CPHA0, 16H+2 for CPHA1. The independent
peer validates nonconstant wire data, modes and both bit orders. UART timing
and its edge visibility retain the existing inherited cycle model.

| Event bit | Meaning |
| --- | --- |
| 0 (1) RX_READY | Completion count nonzero; level |
| 1 (2) TX_SPACE | Configured pending FIFO has free slots; level |
| 2 (4) IDLE | Configured pending empty and worker inactive; level, irrespective of unread completions |
| 3 (8) TIMEOUT | New wait timeout sticky |
| 4 (16) ERROR | New sticky error OR inherited UART framing/overrun flags |
| 5 (32) UART_RX | Inherited UART receive FIFO nonempty; level |

Unconfigured sources read zero. All events read zero when stopped/deselected.
Events can coalesce; they are not counters. Software drains counted data and
rechecks readiness. EVENT_ACK cannot clear level readiness. New set wins over
same-edge ACK. ACK(16) clears only the new sticky source; inherited UART flags
require existing RX_DISCARD recovery. The software-only tick(raised=...) hook
injects sticky hardware-source events for race tests; it is not a host command.

Timeout counter starts on the first unsuccessful attempt at the current
instruction. Exactly N unsuccessful edges with nonzero limit N retire the
instruction WITHOUT its transfer/pop effect, set TIMEOUT, record reason
admission/pop/drain/event, and continue at PC+1. Readiness on the Nth edge wins
and succeeds. Successful waits reset the counter. Timeout is soft: it does not
cancel previously submitted transfers. Recovery programs must BR_EVENT(8), then
ACK and retry, drain or STOP as appropriate. Sticky timeouts persist until ACK
or cancellation; checking a mask containing TIMEOUT can thus wake immediately.
There is no autonomous background progress watchdog. EVENT_TIMEOUT overrides
the profile wait limit with an eight-bit value; profile loading supplies the
full 16-bit range. Existing UART TX timeout behavior is unchanged.

STOP, HALT, TRAP/fault, reset and deselection invalidate pending/complete queues,
worker reservation, counters, new sticky flags and waits, and release outputs.
No later worker completion is possible. STOP preserves program and profile;
START begins empty. Reset invalidates program/configuration; deselection also
requires reset before restart. The inherited autonomous TX queue is canceled
by the same lifecycle path. These are digital edge semantics; no analog reset,
metastability or wrapper release timing claim is made.

## Measured program size and verification

| Executed image | Words | Bytes | Free words |
| --- | ---: | ---: | ---: |
| SPI-to-UART bridge, eight bytes, drain, error branch | 14 | 42 | 50 |
| UART event relay with error branch | 6 | 18 | 58 |
| Counted SPI completion consumer | 13 | 39 | 51 |
| Existing CRC16 reply plus eight queued SPI submissions | 53 | 159 | 11 |

These are actual private encoded images, not symbolic instruction estimates.
The 53-word program is the unchanged 45-word CRC16 source with eight immediate
SPI submits prepended. It verifies six mixed UART packets, all 78 reply bytes,
and eight independent SPI exchanges concurrently, at zero execution-time host
operations. Its SPI completions intentionally remain buffered; it is a bounded
concurrency example, not an indefinitely sustained SPI application.

Sixteen bridge runs (four modes, two orders, H=3/10) each verify eight SPI and
eight UART bytes with independent pin peers. At H=10 the bridge completes in
1336 cycles (CPHA0) or 1352 (CPHA1), with 62 retired CPU instructions; H=3 uses
440/456 cycles. UART is deliberately configured at four-cycle bits in this
short stress example; these are MODEL cycles, not new supported silicon rates.
The CRC case uses the usual UART 174-cycle bits. Program/source/image hashes
and full measurements are in FULL_DUPLEX_ISA_RESULTS.json.

Tests cover exhaustive assigned-word round-trip/rejection, reserved fields,
count bounds, atomic host bursts, randomized 200-byte bidirectional host
contention, configuration/pin ownership, four timeout reasons, deadline priority,
ACK/set races, UART malformed stop/error signaling, independent negative control,
and STOP/reset/deselection at 179 phases each (537 cases), plus both SPI/UART TX
active cancellation. Reset/STOP behavior is checked after additional 200 edges
for stale completions. All 176 software tests pass, including 25 new ISA tests. The final exact
completion/timeout-boundary and all count-selector tests pass. A deliberate
received-byte mutation is rejected by the independent SPI/UART oracle.
No claim of RTL equivalence follows from model checks.

Reproduce with `python -B -m experiments.full_duplex_isa.run` and
`python -B scripts/workflow.py test-model`. Raw logs/images stay ignored in
runs/full-duplex-isa. The repository check is infrastructure, not hardware
verification. Local Codex owns this spec/model phase; server EDA ownership is
unchanged. AI assistance specified, encoded, implemented and verified this
private model. No production decoder/host API/RTL changes, publication, GDS,
FPGA or KV260 run occurred. Encoding/cycle contract review is required before
any RTL work; area, physical timing and continuous-CS support remain unmeasured.
