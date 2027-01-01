# Receive/transmit overlap software-model study

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

The current 59-word CRC16 program loses packets when traffic arrives during
its reply. Autonomous RX already samples pins concurrently, but the sole
instruction stream stops consuming its two-byte FIFO while bit-banging TX.
This study starts from merged main 6f9e9bb and changes only private software
experiments, verification and documentation on codex/duplex-model.

## Measured packet loss and buffering

At a 20 MHz model clock, UART bits last 174 cycles. A request and reply each
contain five framing/CRC bytes plus 0..16 payload bytes. These measurements
use eight consecutive maximum-length requests, with no extra idle gap.
A TX FIFO depth excludes its active shift register.

| Mechanism | RX bytes | TX queue bytes | Correct replies |
| --- | ---: | ---: | ---: |
| Current 59-word program | 2 | 0 | 3/8 |
| Deeper RX only | 16 | 0 | 3/8 |
| Deeper RX only | 24 | 0 | 8/8 |
| Proposed queued TX | 2 | 1 | 4/8 |
| Proposed queued TX | 2 | 16 | 4/8 |
| Proposed queued TX | 2 | 18 | 8/8 |
| Proposed queued TX | 2 | 24 or 32 | 8/8 |

Eighteen TX slots is the smallest **tested passing** choice for this burst;
depths 17 and 19 were not searched. Twenty-four and 32 slots both peak at
20 queued bytes, with RX occupancy at most one byte. No minimum sufficient
capacity for arbitrary traffic is claimed. For 32 consecutive maximum-length
requests, RX-only depth 24 returns 30/32; queued TX depth 32 with RX depth 2
returns 32/32, preserving reply order and CRC, without host FIFO operations.

The base sweep also covers empty, eight-byte and alternating 16/zero-byte
payloads. Queued TX depth 32 passes all four eight-request workloads. Each
output UART byte is decoded independently at its bit centers, packet length
is parsed, and CRC is checked with Python binascii against the model's
bit-serial CRC. Replies must form an ordered subsequence of offered requests;
loss is reported, not accepted as full protocol success.

## Sustained rate and response timing

With enough RX buffering to keep the parser supplied, measured spacing
between successive packet replies establishes the current program's service
bound. The numbers include its instruction/serializer overhead.

| Payload | Request wire cycles | Program service cycles | Program packets/s | Wire packets/s |
| --- | ---: | ---: | ---: | ---: |
| 0 bytes | 8,700 | 8,746 | 2,286.76 | 2,298.85 |
| 8 bytes | 22,620 | 22,818 | 876.50 | 884.17 |
| 16 bytes | 36,540 | 36,890 | 542.15 | 547.35 |

For maximum packets, backlog grows by 350 cycles, or 0.20115 incoming bytes,
per packet. Finite RX storage cannot sustain an indefinitely full-rate source
with this program, even though a larger FIFO makes short bursts pass.
This is an instruction/wire service bound, not a routed timing result.

In the lossless eight-packet RX-only depth-24 case, reply-start latency from
the request's nominal stop center grows from 10 to 2,460 cycles. Queued TX
with RX=2/TX=32 maintains nine cycles in the nominal run. The raw JSON uses
full request end as origin, so initial latencies are -77/-78 cycles: sampling
accepts the stop bit at its center, before its trailing half has elapsed.
These metrics have a different origin from prior FPGA checker latency rows.

The queued serializer is modeled at 1,740 cycles/byte with no inter-byte
bubble. Adding an eight-cycle bubble grows maximum-packet reply latency by
168 cycles per packet; the finite burst still passes with sufficient queues.
At 168-cycle input bits against 174-cycle output bits, input exceeds output
by about 410.51 bytes/s. No finite buffer can fix that sustained imbalance;
32 extra bytes cover at most about 77.95 ms of that excess after other
occupancy is accounted for. Those are arithmetic rate bounds, not measured
overflow times. Selected input bit periods 168/181 and start phases 20/21/107
are exercised; this is a digital model, without analog/CDC qualification.

## Reusable mechanisms and program/host costs

1. Host-paced request/reply needs no new hardware or ISA. Four maximum-length
   paced requests pass with the existing two-byte RX FIFO. The host must wait
   for each reply; request and reply wire occupancy limits throughput to
   roughly half the simultaneous two-wire rate. There are zero per-packet
   SPI FIFO operations; UART transfers remain required in all alternatives.
   Host CPU/OS overhead and retransmission behavior are not measured.
2. Deeper autonomous RX changes storage, without adding instructions. RX depth
   24 adds 176 data-storage bits relative to depth 2. It handles bounded bursts
   but leaves the measured service deficit.
3. A reusable autonomous TX engine plus a core-to-TX byte enqueue removes the
   blocking shared serializer. The model intercepts CALL uart as a proposed
   one-word enqueue, copying the byte before the parser overwrites its TX/CRC
   registers. Full queues stall that instruction; old queued bytes may start
   before a new enqueue on the same edge, with no empty-FIFO bypass.
   Removing the nine-word UART subroutine would leave 50 words /150 raw code
   bytes versus 59 /177 today. This is a symbolic size estimate, without a new
   binary encoding or host configuration command. RX=2/TX=18 plus an extra
   eight-bit shift register adds 152 data bits; TX=32 adds 264. Existing payload
   storage stays 16 bytes. These counts omit control, pointers and cell area.
4. A second execution context is a more general alternative for independent
   timing/protocol tasks. The existing FIFO UART program has 13 words; adding
   it to the symbolic 50-word parser totals 63 raw words. This does not prove
   a relocated two-context implementation fits or meets deadlines. It needs
   scheduling, FIFO/pin ownership, separate state and fetch-port semantics,
   and is not simulated by this study. It adds complexity the queued-TX case
   does not need for the measured workload.

Cooperative scheduling is another software-oriented possibility, but the
current encoded program cannot simply receive during DELAY: DELAY blocks
retirement, RX_OR_IDLE waits for data, and bounded RX_OR branches through
recovery instead of providing a nondestructive poll. The parser also writes
the TX latch when checking CRC bytes, conflicting with a bit-banged reply.
A poll/event-wait contract, TX-byte isolation and bounded instruction slots
would be needed. That scheduler and its timing jitter are not implemented
or measured here; the five spare program words do not establish that it fits.

The missing reusable operation is **enqueue a byte from the engine into an
independently running transmitter**, with explicit backpressure. Existing
GET_TX has the opposite direction: it consumes host-supplied bytes into a
latch. The current byte extension already uses all 16 suboperation selectors;
a new operation requires a separately checked nonaliasing encoding. A second
program counter is not required by the passing queued-TX model.

Queued TX benefits CRC16 command/reply, small-command reply and simultaneous
UART stream workloads. RX-heavy traffic can also benefit from deeper RX.
For reply-heavy traffic the output wire remains the ultimate bottleneck.
Half-duplex request/reply workloads can use pacing/turnaround instead; an
external-clock SPI profile needs clocked simultaneous sampling/launch rather
than an autonomous UART timer. No UART result is claimed as SPI, USB, Ethernet
or arbitrary-protocol performance. Frame lengths/baud/timing/configuration
must remain programmable before any wider reuse claim.

## Verification, limitations and decision

The private variable-depth receiver retains the existing receiver's exact
sampling semantics and is calibrated against the unmodified ByteEngine at
both isolated boundary lengths and under overlap/overrun pressure. Five new
unit tests check simultaneous pop/push, overflow, bad-stop handling, byte
snapshots, independent UART decoding and configuration bounds. The complete
software suite passes 122 tests. These are software checks, not RTL proof.

The TX experiment models normal RUN traffic only. It has no implemented
STOP/deselection/reset cancellation contract, configurable framing, error
status or production encoding, and must not be used to infer those behaviors.
Existing RX-discard recovery and CRC processing still execute on the actual
59-word program model. Payload bytes are copied into the TX queue, preserving
already queued replies when receive parsing overwrites private storage.
Area, clock frequency, power, physical fit, host CPU time and a two-context
scheduler are unmeasured. No RTL, synthesis, GDS or KV260 execution occurred.

The next bounded step is a software specification/encoding experiment for a
configurable autonomous TX path and core enqueue, comparing reuse/expansion
of the existing TX FIFO against a separate queue. Define FIFO ownership,
full-queue stall/timeout, byte snapshots, stop/abort/reset, pin release and
inter-byte timing, then verify those contracts and program encodings before
RTL. Keep second-context scheduling as a separate comparison if additional
protocol workloads justify it. Buffer depths 18/24/32 are candidates, not a
selected silicon allocation.

Reproduce from the repository root with Python assertions enabled:

```powershell
python -B -m experiments.duplex.study
python -B -m experiments.duplex.pressure
python -B scripts/workflow.py test-model
```

Full model outputs remain in ignored runs/duplex/. DUPLEX_MODEL_RESULTS.json
records commands, source hashes, Python/platform information and all measured
rows. Local Codex owns this isolated study; server execution ownership is
unchanged. AI assistance implemented and reviewed the model experiments,
unit checks, quantitative comparison and handoff. No production file changed.
