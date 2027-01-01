# Candidate transport and serial execution contract

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

The four-byte burst implementation is on local/fifo-burst. Its host contract is documented in ARCHITECTURE.md. Packed serial execution remains a proposal.

## Burst host commands

Reserve command 0x0A WRITE_TX_BURST with N payload bytes and 0x0B READ_RX_BURST with a one-byte requested count N. N must be 1 through configured FIFO depth. Preserve existing single-byte commands. A successful write response has status zero and zero response length. A successful read response has status zero, length N and N bytes.

Stage the entire write request. On final-byte acceptance, require N free TX slots in the pre-edge state and enqueue all bytes in order, or reject the complete request without changing FIFO state. Engine pops after host acceptance. A failed or interrupted request before acceptance has no FIFO effect. Bytes sent beyond declared length have no effect.

For reads, require N available RX bytes at acceptance, snapshot them into a response buffer and remove them atomically. Engine pushes after host acceptance. An interrupted response loses the accepted bytes, as with existing READ_RX. Automatic retry is unsafe. Insufficient data rejects the whole operation. No partial success. Rejected requests use existing invalid-length/full/empty status meanings as applicable.

STOP, reset and deselection need the existing pin-release behavior. Reset discards pending requests and responses. A new CS frame discards an incomplete previous request. Capacity/status checks are advisory because the engine may run between commands.

Four-byte bursts widen the request staging path to 32 bits. The existing 64-bit response snapshot fits the burst response. Larger FIFO and burst depths are analytical cases below.

## Packed serial candidate

The [USB and Ethernet review](USB_ETHERNET_REVIEW.md) proposes a common
sample/launch interface. Evaluate the three timing profiles there before
assigning the opcode below.

Use a new explicitly selected ISA version. Reserve its opcode 0xE for a serial instruction, replacing that version's CLEAR_RX encoding. Keep all v1 opcode meanings intact under the v1 decoder. Version selection must be stopped-only and must invalidate the committed program. Define the host capability/version command before implementation. No silent interpretation of legacy reserved operands.

Proposed 20-bit operand fields:

| Bits | Meaning |
| --- | --- |
| 19:17 | clock pin |
| 16:14 | TX pin |
| 13:11 | RX pin |
| 10:8 | bit count minus one, 1-8 bits |
| 7 | MSB first when one |
| 6 | CPOL |
| 5 | CPHA |
| 4 | transmit enabled |
| 3 | receive enabled |
| 2:0 | reserved zero |

Use a stopped-only serial configuration command for half-period H, sample policy and bounded FIFO wait. Pin-direction changes remain explicit OE instructions. Validate distinct clock/data roles, at least one enabled direction and complete operands before any pin changes.

At admission, wait until a TX byte is available when needed and an RX slot can be reserved when needed. Atomically consume TX and reserve RX capacity. Then complete the bounded transfer without FIFO stalls. Timeout before admission releases pins and reports a distinct fault. Abort/reset releases pins and cancels any pending RX reservation. No incomplete received byte enters the FIFO.

Clock is initially at CPOL. First active edge occurs H cycles after admission. There are exactly 2B edges for B bits, separated by H cycles. Retirement occurs only once the clock has returned to idle and the last sample is available. Next instruction timing must account for this completion latency. Consecutive instructions can have admission gaps. Continuous streaming is a separate requirement.

CPHA=0 establishes the first TX bit at admission, samples on active edges and advances TX on return edges. CPHA=1 launches on active edges and samples on return edges. Preserve final data until the next instruction changes it. RX partial words are right-justified with unused bits zero.

The selected edge must identify a historical synchronizer sample. Define and test its capture-to-availability latency in the cycle model and RTL. H must exceed the supported sample pipeline and output setup budget. Do not promise H=1 or any maximum clock rate before this is demonstrated.

Fixed TMS JTAG scans can use this primitive with TMS set by OUT. Per-bit variable TMS needs a second packed output stream or a different instruction. SWD can use receive-only operations, but must sample ACK separately before deciding whether to clock data. Direction and turnaround remain program operations. This candidate does not establish USB or Ethernet support.

## Analytical comparison

Run python -m tools.transport_candidates --output runs/transport-candidates.json.

At 1 MHz host SPI, ignoring polling, CS gaps and scheduling, an alternating TX/RX pair costs 80 host clocks with existing single-byte commands. Bursts of N cost 8*(2N+9) host clocks. The comparison applies to a repeated fixed-TMS scan or equivalent packed duplex stream.

| Depth | Packing | Burst | Ideal wire bits/s |
| --- | --- | --- | --- |
| 4 | one bit per byte | no | 12,500 |
| 4 | one bit per byte | yes | 29,412 |
| 4 | eight bits per byte | no | 100,000 |
| 4 | eight bits per byte | yes | 235,294 |
| 16 | eight bits per byte | yes | 390,244 |
| 64 | eight bits per byte | yes | 467,153 |

These are command-accounting ceilings. The larger-depth cases assume the extra FIFO and staging storage exists. No cycle simulation of a candidate is implied. Existing SPI already packs eight bits per byte, so its gain comes from burst transport rather than this packing factor.

Even unlimited bursts approach only 500,000 duplex wire bits/s at this host rate. A deeper FIFO absorbs interruptions but does not close a sustained 1 Mbit/s duplex demand. Faster qualified host SPI, a streaming duplex command, or local data generation/storage would be required.

## Acceptance for packed serial RTL

1. Specify the version/capability command and all state-reset rules.
2. Implement a transaction-level reference model with staged requests, RX reservations and a timed host. Check incomplete requests, interrupted replies, retry hazards and concurrent engine accesses.
3. Implement the serial cycle model and independent expected edge/sample traces for all phases, orders, partial lengths and abort positions.
4. Measure baseline, burst-only, packed-only and combined candidates with identical workloads, including starvation and worst-case service gaps.
5. Select the minimum useful FIFO and staging sizes, then estimate synthesized area and timing before full place and route.

The burst implementation provides the transport baseline for a later packed serial experiment.
