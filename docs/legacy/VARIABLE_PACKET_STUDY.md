# Variable-length programmable packet software study

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Local Codex owns local/variable-packet-study from main 8d90127. Committed
model e039d7c passes. No production RTL, assembler, existing model, GDS,
synthesis or KV260 changes/runs occurred. This advances programmable data
processing and exposes storage/control limits before hardware investment.

## Contract and scope

UART request: A5 01 N payload[N] check. Reply after successful validation:
5A 01 N payload[N] check. N is 0..16. Check covers command, length and
payload, excludes delimiter; CRC16 is transmitted high byte first. This
study implements one ECHO command, variable payload and checksum profiles;
it does not claim arbitrary application computation or multiple handlers.
The reply reuses the received body's validated CRC because its protected
body is unchanged; different reply contents would need recomputation.

Reject unsupported commands, lengths >16, integrity errors, framing-error
events, FIFO overflow and 3000-clock interbyte timeout. An explicit discard
clears queued bytes/errors. Recovery tests insert 8000 quiet clocks before
the next valid packet. A5 is unescaped: this is not arbitrary-stream or
lossless resynchronization. Zero-length messages still check their headers.
No output is permitted before validation, so ECHO requires payload retention.

## Model fidelity

This is a private symbolic instruction-event VM, not an RTL simulator or
the public engine executing a finished ISA image. New operations have no
assigned binary encodings. Byte arrivals abstract UART stop-center capture
plus three synchronization/availability clocks; no analog or line receiver
is simulated. Bad framing is injected at the byte-event boundary. Partial
bit-frame flushing and hardware FIFO simultaneous-edge semantics require
a later cycle/RTL contract. CRC arithmetic is checked against independent
polynomial division for CRC8 and Python binascii.crc_hqx for CRC16.

The UART output macro is calibrated against the existing public assembler
and model: nine words, 1740 cycles, first start at offset two. Program-size
accounting includes pin initialization and three-word CRC-byte compare
lowering (extract, existing equality branch, failure jump). Other private
operations are assumed one word/one cycle except explicitly timed CRC work.
An instruction costing one cycle in this VM is not a measured critical path.

Shared-serializer counts below are structural lowering estimates: each TX
site becomes load/move plus CALL, with an eight-word serializer and RET
shared once. The shared CALL/RET program itself is not encoded/executed;
address allocation, reserved fields and exceptions must be validated before
calling this an implementable 64-word image. Measured latency/FIFO results
use the executed inline VM. CALL/RET would add one clock to first start and
two clocks per byte, assuming one-cycle calls/returns; these are estimates.

## CRC and program-size comparison

CRC-8/SMBUS: width 8, polynomial 07, initial 00, non-reflected, xorout 00.
CRC-16/IBM-3740: width 16, polynomial 1021, initial FFFF, non-reflected,
xorout 0000. Check vectors for ASCII 123456789 are F4 and 29B1.
Parameters/checks follow the [CRC RevEng catalogue](https://reveng.sourceforge.io/crc-catalogue/all.htm).
Reflected CRCs, CRC32 and polynomial selection costs are not evaluated.

| Integrity/backend | Inline words | Shared estimate | CRC update clocks |
| --- | ---: | ---: | ---: |
| XOR accumulator | 76 | 50 | 1 |
| CRC8 generic ALU loop | 91 | 65 | 26..34 |
| CRC8 bit-serial assistance | 79 | 53 | 9 |
| CRC8 byte-parallel assistance | 79 | 53 | 2 |
| CRC16 generic ALU loop | 104 | 71 | 26..34 |
| CRC16 bit-serial assistance | 92 | 59 | 9 |
| CRC16 byte-parallel assistance | 92 | 59 | 2 |

Generic ALU loops are also hypothetical additions, not existing ISA software.
Their single-cycle 16-bit shifts/XORs are optimistic. Every candidate uses
the same parser/storage/reply contract. Sharing alone is insufficient for
these generic CRC loops under 64 words, but software rewrite may improve
them; these counts are not lower bounds over all possible programs.

At 20 MHz, UART bytes arrive 1740 clocks apart. Even the 34-clock update
finishes well before the next byte. All executed candidates measure nine
clocks / 0.45 us from final checksum stop center to first reply start. This
is an abstract-model result, not a replacement for job 2435 measurements.
The first request start through nominal last reply stop for a 16-byte CRC16
message is 73052 clocks / 3.6526 ms (inline VM). Larger wire checks cost an
extra request byte and reply byte: CRC16 adds nominal 174 us to the round
trip versus an otherwise identical one-byte check at this bit period.
CRC computation is not the UART latency bottleneck. Parallel assistance
has no first-reply latency advantage for this workload. At tighter byte
service intervals, the modeled compute-only budgets are 34, 9 and 2 clocks
for ALU, serial and parallel; transport/control cycles must be added. These
are reuse arguments for captured SPI/host data, not tested SPI programs.

All representative single-bit errors are detected: 152 for XOR, 152 CRC8,
160 CRC16, each also rejected by the VM and followed by clean recovery.
One paired payload corruption passes XOR and is rejected by both CRCs.
This does not establish exhaustive error-distance guarantees or security.

## Buffering and scheduling

Validation-before-ECHO needs all 16 payload bytes; capacity tests 0/1/8/15
fail to retain the maximum message, while 16 succeeds. A CRC-only summary
service could avoid payload storage, but would not provide the same ECHO
behavior and is not implemented in this study.

The existing two-byte timed RX FIFO suffices for the isolated stop-and-wait
cases (peak one). Blocking UART reply prevents consuming the next request.
Two back-to-back maximum CRC16 requests need peak 21 queued bytes in this
model: depths 1/2/4/8/16 lose traffic, depth 32 accepts both. Twenty requests
with zero gap produce 10/20 replies at depth 2, 16/20 at depth 21, and 20/20
at depth 32 (peak 24). Every emitted reply is checked, not just counted.
At depth 2, a tested 40000-clock / 2-ms gap accepts all 20 maximum messages;
10000 clocks does not. This is a sampled operating point, not a minimum-gap
bound. Finite successful bursts do not prove unlimited streaming capacity.
Sharing the serializer slightly increases service time and needs a new sweep.

Recommend stop-and-wait first. Before simply growing FIFOs, compare autonomous
TX and flow control using the same workloads; no such concurrent engine is
implemented here. Payload storage and receive FIFO are separate resources.

## Host overhead

All hypothetical autonomous cases need zero per-packet host SPI transactions
after configuration/loading. The current-ISA host-assisted alternative uses
READ_TIMED_RX per request byte (five SPI bytes), host validation/storage,
and WRITE_TX_BURST up to four response bytes (four-byte overhead per burst),
with an existing FIFO UART TX program. For maximum CRC16 ECHO (21 bytes each
direction), this is 27 transactions and 150 SPI wire bytes: 1.2 ms active SPI
time at 1 MHz. Earliest modeled service from last received byte is at least
40 us for its read plus 64 us for first full TX burst = 104 us, before CPU
CRC work, polling, OS scheduling and retries. These are analytical lower
bounds, not a measured host implementation or proof of lossless scheduling.
The original fixed 35-word device program is not this host-assisted parser.

The estimated 59-word CRC16 image costs 422 SPI bytes / 3.376 ms for
BEGIN_LOAD + writes + COMMIT only; caps, STOP/CLEAR, profile, timeout/owner
configuration and START are additional. This is paid on reload, not per
packet. Lengths 0/1/8/16 and all CRC profiles have explicit results in JSON.

## Current ISA gaps and recommended next specification

The implemented ISA has immediate XOR and TX/RX equality, an immediate loop
counter, recoverable receive and a two-byte receive FIFO. The 35-word program
can retain one payload in a shifter. It does not directly expose:

1. Dynamic byte-count loading, unsigned range check, saved length and a
   payload counter independent of the serializer's bit-loop counter.
2. Engine-addressable payload storage and bounded read/write/rewind.
3. Persistent byte/CRC state across receives, with seed, feed and extraction.
4. Shared code through CALL/RET (or an alternative reusable TX operation).

The symbolic LEN operation copies RX into saved length/remaining count and
resets the buffer pointer; STORE/READ advance a bounded pointer; MAX rejects
lengths above 16. FEED selects literal one, saved length or RX. INIT loads
the CRC seed; CRC_STEP uses the chosen polynomial/width, completes before
the next instruction, preserves RX, and changes CRC only. CHECK extracts a
CRC byte into TX then uses the existing equality branch. These compound
semantics must be scrutinized rather than assumed free hardware.

A one-level CALL needs a 6-bit return address and validity; nested CALL and
RET without valid return should fault. UART clobbers TX and the existing
8-bit loop counter, preserving RX, saved length/count, buffer and CRC. Clear
return state on reset/STOP; define all flush, ownership, bounds, invalid
operand and timeout behavior before RTL. No opcodes are reserved here.

An illustrative CRC16 ECHO state budget is 16-byte payload storage plus
16 CRC bits, two 8-bit length/count values, a 5-bit pointer and 7 return bits:
172 bits total, excluding existing FIFOs/shifters, CRC busy/microstep logic,
decoder logic and possible profile/poly/seed registers. This is an
architectural accounting example, not synthesized area or a minimum.
Parallel and serial implementations need the same CRC state; combinational
logic/routing and achievable frequency are unmeasured. A general ALU adds
shift/carry/control machinery; no credible physical cost ranking is claimed.

Recommendation: first specify and encode bounded byte storage/counting and
shared serialization; use CRC16 bit-serial assistance as the primary CRC
candidate and retain CRC8 as a smaller-wire alternative. The model gives no
UART reason to pay for parallel CRC. Compare generic bit-step versus a
byte-update instruction and validate the actual lowered program before RTL.
The expected benefits reuse byte processing for UART packets, captured SPI
blocks and host-fed buffers; only UART event traffic is executed here.

## Reproduction and validation

```powershell
python experiments/variable_packet/study.py
python -m unittest discover -s verification -p test_*.py
python scripts/workflow.py check
```

The study saves pseudo-IR listings, source hashes, Python/platform metadata,
and full results under ignored runs/variable-packet-study. The reviewed
summary is VARIABLE_PACKET_RESULTS.json. Tests: 357 valid payload-pattern
cases across every length 0..16 and seven variants, 125 malformed/recovery
cases, 464 single-bit rejection/recovery cases, 160 traffic sweeps, five
payload-capacity cases, known CRC checks and public-UART macro calibration.
All pass, as do the 111 pre-existing software tests and structure check.
No RTL verification or EDA result is implied by software checks.

AI contribution: Codex authored the private model, independent CRC oracles,
test workloads, measurement/accounting code and this assessment. No new
production hardware capability has been implemented or qualified.
