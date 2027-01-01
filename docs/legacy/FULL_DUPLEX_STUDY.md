# Programmable full-duplex software-model study

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Local Codex owns isolated `codex/full-duplex-study`, based on merged main
`4ef86139834e754ab8f5b9796c3df81aee0739d9`. This study measures reusable
transfer scheduling, event handling, buffers and host costs before selecting
ISA work. Production RTL, assembler, models, constraints and manifests are
unchanged. No RTL implementation, EDA, GDS, FPGA or KV260 run is included.

## What already exists

Packed SERIAL already shifts TX and captures RX simultaneously in SPI modes
0..3, with 1..8 bits, configurable pins/order and half-period. It blocks the
instruction context until completion. The existing asynchronous UART receiver
and autonomous TX can run concurrently with software. Full duplex alone does
not require a second processor or another UART transmitter.

Twelve existing SerialEngine calibration cases at half-periods 3, 10 and 50
verify transfer admission-to-retirement: 16H clocks in modes 0/2, 16H+2 in
modes 1/3 (delayed synchronized sample). The instruction itself adds its
admission tick. These timing probes use constant-high RX, not an additional
independent nonconstant SPI pin verification suite; prior SPI checks remain.
The current 45-word model program independently decodes six mixed packets
(lengths 0/16/8 repeated), all 78 reply bytes correct, RX peak 1, TX peak 20,
zero enqueue stalls and zero host operations during execution.

The assembler measures 19 words for the existing bit-bang SPI program and six
for a looping packed SPI program (image and source in results). That loop
still depends on host FIFO service. The CRC reply program remains 45 words.
Proposed kernels are listed symbolically only: no opcode allocation or
encoded-program fit claim is made in this study.

## Compared mechanisms and assumptions

| Mechanism | Capability/cost | Consequence |
| --- | --- | --- |
| Blocking SERIAL | Existing coupled TX/RX shifters; CPU waits | Lowest new hardware cost; transfer and processing serialize |
| Queued transfer plus polling | Same transfer work runs alongside CPU; queues/descriptor state needed | Overlap improves throughput; polling consumes instruction slots |
| Queued transfer plus level event wait | Queue readiness plus sticky errors and wait/branch support | Similar throughput, fewer busy polling cycles |
| Two contexts, fixed alternating slots | Context PC/state plus scheduler, one shared execution lane | Removes some blocking coupling but halves each context's issue allocation |
| Larger buffering | 8D bits per byte queue, plus pointers/control | Absorbs bursts/blackouts; does not fix sustained service deficit |

The new model is a cycle-indexed BYTE-COMPLETION scheduling abstraction,
not a proposed pin-level transfer implementation. It assumes preloaded TX
bytes/local data, one processing CPU, PROCESS costs of 8/64/160/512/2000
cycles, pop+branch overhead two cycles, event dispatch two cycles, and a
three-cycle polling loop. PROCESS costs are synthetic sensitivity values,
not measured CRC parser costs. Queue depth excludes active/held byte registers.
SPI may finish a byte into its shifter and hold it, with SCK idle between
bytes until queue space is available; maximum no-gap CS/SCK deadlines are
not promised. UART arrivals cannot pause. It verifies sequence conservation
and counts drops separately. Completion precedes arrival, which precedes
software pop on a shared cycle. Proposed event semantics are tested separately
from the scheduler, not an implemented instruction decoder.

Study operating point is 20 MHz. SPI byte periods 160/48 cycles represent
1 MHz/3.333 MHz SCK; UART period 1740 is 8N1 with 174-cycle bits (114943 baud).
This is an analysis point, not a newly qualified hardware maximum frequency.
275 scheduling cases cover policies, rates, costs and depths 2/4/8/16/32;
30 initial-blackout cases and 12 long 2048-byte cases test persistence.
A separate coupled UART relay includes CPU hold on TX-full and a TX shifter,
RX/TX depth pairs 2/4, 2/32 and 8/32, and incoming/outgoing rate mismatch.

## Performance and buffering results

For 256 SPI bytes at 1 MHz, PROCESS=64 cycles, depth four:

| Scheduling alternative | Bytes/s each direction | Worst completion-to-processed latency | Poll/dispatch cycles |
| --- | ---: | ---: | ---: |
| Blocking | 88,495.6 | 66 cycles (3.30 us) | 0 |
| Queued, polling | 124,792.8 | 68 cycles (3.40 us) | 24,135 |
| Queued, events | 124,792.8 | 68 cycles (3.40 us) | 512 |
| Queued, alternating contexts | 124,592.4 | 134 cycles (6.70 us) | 512 |

These are scheduling measurements; descriptor setup, current SERIAL admission,
CS instructions and host feeding are excluded. Blocking is an idealized
reference, not a cycle-exact benchmark of the six-word program. At PROCESS=512,
events deliver only 38,712.8 bytes/s and depth four adds up to 2,579 cycles
completion latency. Bigger queues reduce pauses, not CPU work. Event service
requires C+4<=T for sustained ingress under these assumptions. Polling can be
slightly faster near saturation because it avoids per-byte event dispatch;
an event wait should not impose a new dispatch on every ready queue entry.
The two-context result applies only to fixed half-rate issue; it does not rule
out work-conserving scheduling, a second execution lane or other workloads.

At UART PROCESS=2000 and depth four, event scheduling loses 30 of 256 arrivals.
A 10000-cycle (500 us) initial blackout with PROCESS=64 loses three at depth
two, one at depth four, and none at depth eight (peak five). Boundary tests
establish depth five suffices for this exact phase; arbitrary phase needs a
ceil(B/T) budget and any preexisting backlog. SPI instead stretches while
preserving data. A finite FIFO masks overload only for a bounded burst:
longer stress cases and output-skew relay results are recorded in the JSON.
With ingress period 1740 and egress 1810, RX2/TX4 loses 13 of 512 bytes.
RX8/TX32 passes that burst but loses 39 of 2048; its worst end-to-end latency
reaches 76018 cycles (3.801 ms). Equal-rate 512-byte relay cases pass.
For UART, require sustained processing AND egress rates >= ingress; otherwise
add upstream flow control or a specified drop/fault policy.

Paired data-only RX/TX queues at depths 2/4/8/16/32 cost 32/64/128/256/512 bits.
This excludes active shifters, counters, descriptors, pointers and flags. Existing
UART TX is already depth 32; this is not all incremental storage. An eight-byte
RX candidate is a useful bounded-blackout experiment, not a universal answer.
No synthesis area or timing cost follows from bit counts.

## Host overhead

Current command framing is verified against tools.spi_host.command: B+4
wire bytes to WRITE_TX B bytes, B+5 to READ_RX B bytes. For 256 bytes EACH
DIRECTION at an assumed 1 MHz host SPI clock:

| Burst | Commands | Host wire bytes | Minimum host time | Payload bytes/s each way |
| --- | ---: | ---: | ---: | ---: |
| 1 | 512 | 2816 | 22.528 ms | 11,363.6 |
| 2 | 256 | 1664 | 13.312 ms | 19,230.8 |
| 4 | 128 | 1088 | 8.704 ms | 29,411.8 |

These exclude status polling, initial load/configuration, adapter/USB/OS delays;
they are throughput upper bounds. Four-byte bursts need at least 4.25 MHz host
SPI to feed/drain 125 kB/s each way for 1 MHz peripheral SPI. This does not
qualify that host clock. A hypothetical length-256 bulk TX/read API would use
521 total wire bytes, two commands and need >=2.035 MHz. Current command/FIFO
limits do not implement it. The local-model workloads use zero host operations
during execution only because TX/data and processing are modeled locally;
arbitrary streams cannot claim zero host traffic. If filtering/decisions stay
on chip, only required results need cross the host interface.

## Recommended ISA/specification work

Prioritize one-context queue/event operations before duplicating execution:

1. Define a nonblocking XFER_SUBMIT and atomic XFER_POP contract, reusing the
   packed SERIAL configuration vocabulary. Specify payload source, snapshot
   semantics, length/burst limit, CS policy and clock ownership. UART should
   reuse existing timed RX/TX operations; avoid redundant UART datapaths.
2. Define EVENT_WAIT(mask, timeout) and BR_EVENT(mask,target). RX_READY and
   TX_SPACE are levels derived from queues; DONE is idle/completion state,
   not a byte counter. Several completions may coalesce, so software drains
   the counted queue. FRAME/OVERRUN/TIMEOUT are sticky; ACK is write-one-clear
   with same-cycle set winning. Already-ready events must wake without an
   extra transition. Poll readiness without host SPI reads.
3. Bind host versus engine producer/consumer ownership while stopped. Reject
   conflicting pin/queue owners and invalid profiles atomically. Accepted
   descriptors own their pins until drain or cancellation. Never consume TX
   data unless receive storage/holding capacity is reserved. SPI pauses at a
   defined byte boundary; UART records overrun rather than fabricating pause.
4. Define STOP/reset/deselection as cancellation: invalidate descriptors,
   queue/completion counts and pending waits, release outputs, and prevent
   stale events after restart. Timeout must distinguish stalled admission,
   receive wait and drain; no partially committed multi-byte submission.
5. Compare a small RX-depth increase and optional bounded bursts with existing
   queues. Specify host bulk API only if measured application host demand
   warrants it. Preserve existing opcodes and capability detection. Allocate
   encodings and prove representative programs fit in a separate next step.

The event helper tests ACK/set precedence, level readiness and reset clearing.
The proposed cancellation/pin-ownership/timeout instruction contract above is
not yet encoded or cycle-verified. No new hardware resources are committed by
this recommendation. Before RTL, build an encoded model with queue reservation,
all SPI modes, UART RX/TX contention, malformed input, timeout, STOP/reset and
independent nonconstant wire peers, plus real application instruction costs.

## Reproduction and verification

Run `python -B -m experiments.full_duplex.study` and
`python -B -m unittest verification.test_full_duplex_study -v` from this worktree.
The 14 tests exercise analytical wire/CPU bounds, finite versus long overload,
blackout depth boundaries, SPI pause safety, host framing, event races, polling
cost and UART output-skew/backpressure. All 151 software tests pass (including those 14), and the repository
check passes. The software suite and repository
check are separate; the latter is infrastructure, not design verification.
Exact commands, result hashes and selected measurements are recorded in
FULL_DUPLEX_STUDY_RESULTS.json; full rows/logs remain ignored under
runs/full-duplex/. Existing production source equality is checked against main.
AI assistance implemented/analyzed this isolated model study and documentation.
Server EDA ownership is unchanged. No push, RTL, GDS, FPGA or KV260 run occurred.
