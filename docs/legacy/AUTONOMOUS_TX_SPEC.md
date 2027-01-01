# Configurable autonomous TX and byte enqueue — model-only contract

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Current implementation status: opt-in RTL and public tools are documented in
[AUTONOMOUS_TX_RTL.md](AUTONOMOUS_TX_RTL.md). The original model-stage contract
and evidence below remain the reference for semantics.

This proposal extends the isolated duplex study at 420e3b2. It advances reusable
programmable serial behavior by separating frame timing from packet parsing.
No production assembler, RTL, FPGA source, timing constraint or CI flow changes.
The private encoder/model is experiments/autonomous_tx/model.py. It replaces
the earlier CALL-interception experiment with actual 24-bit instruction words.

## Instruction encoding

Words are 24 bits. Escape match is `(word & 0xF000FF) == 0xE0006A`.
Bits 19:16 select the operation; bits 15:8 hold an operand. Other operation
selectors are reserved, and operand bits must be zero except for TX_IMM.

| Syntax | Encoded word | Meaning |
| --- | --- | --- |
| TX_PUT | E0006A | Enqueue a snapshot of the core TX latch |
| TX_RX | E1006A | Enqueue a snapshot of the core RX latch |
| TX_IMM value | E2vv6A | Enqueue immediate unsigned byte vv |
| TX_DRAIN | E3006A | Wait for an empty queue and a completed active frame |

Each successful instruction retires in one edge and leaves all source
registers, CRC, parity, loop counter and return stack unchanged. Enqueues
copy a byte only on successful admission. They never invoke the old UART
subroutine. The private assembler resolves all normal instructions/labels
through the production ISA-v2 assembler, patches new words, and enforces the
64-word limit. Private disassembly round-trips the complete image.

The 6A escape has an even low bit, so it cannot alias packed SERIAL, whose
low bit is one. Existing branch, timed RX and byte/CRC escapes have distinct
selectors/masks. All 4,096 operation/operand combinations were checked;
259 are valid (three zero-operand operations plus 256 immediates). Existing
ByteEngine rejects all 4,096 patterns. The byte/CRC 5A escape is unchanged.

Proposed capability bit 4 (0x10) identifies this feature, separate from the
existing byte/CRC bit 3. This is a proposal, not a current hardware claim.
The experimental loader rejects unsupported or malformed TX instructions
before modifying a committed image; direct execution also rejects them.
Production host capability discovery/loader and RTL are untouched.

## Configuration encoding

`Config.pack()` produces this exact versioned 10-byte payload. No production
SPI opcode is allocated by this experiment; configuration is an atomic
stopped-only model API. A future host adapter must carry this payload and
capability check without changing its meaning.

| Byte | Field |
| --- | --- |
| 0 | Version, exactly 1 |
| 1 | pin[2:0], engine-producer[3], MSB-first[4], idle level[5], two-stop-bits[6], reserved-zero[7] |
| 2 | Data width, integer 5..8 |
| 3 | Parity: 0 none, 1 even, 2 odd |
| 4..5 | Integer bit period, little-endian 4..65535 engine clocks |
| 6..7 | Minimum inter-frame idle gap, little-endian 0..65535 clocks |
| 8..9 | Enqueue/drain timeout, little-endian 0..65535 blocked edges; 0 unbounded |

Default 8N1, LSB-first, idle high, P1, engine producer, 174 clocks/bit,
zero gap and unbounded wait encodes as `01 29 08 00 AE 00 00 00 00 00`.
Configuration validation and changes are atomic; changes while running fail
without side effects. configure_tx(None) disables the autonomous path while
stopped. Queue capacity is an implementation parameter (model 1..32,
default 32), rather than a mutable stream configuration field.

Logical frames contain start=0, 5..8 data bits in the configured order,
optional even/odd parity over those data bits, then one/two stop=1 bits.
Idle-low mode inverts all physical bits. Values remain byte snapshots;
widths below eight transmit only the low configured data bits. Every bit
lasts exactly bit_ticks clocks. No fractional baud generator, external clock
or clock-domain crossing is modeled. The minimum gap is added after the
entire stop interval; gap=0 allows contiguous frames.

## Queue ownership, timing and backpressure

The consumer is always the autonomous frame engine. Its dedicated queue is
separate from the existing four-byte legacy TX FIFO. That legacy FIFO is
not silently reused or consumed; its contents retain their legacy lifecycle.
While autonomous TX is configured, legacy GET_TX is illegal to prevent
ambiguous ownership. Disabling TX restores the legacy instruction path.

- Engine producer: only TX_PUT/TX_RX/TX_IMM enqueue. Host WRITE_TX calls fail.
- Host producer: atomic host bursts of one to four bytes enqueue; engine TX
  instructions, including TX_DRAIN, are illegal. A host-stream program can
  keep the core running with JMP 0. Host bursts reject invalid bytes or
  insufficient space as a whole; rejected calls change nothing.
- Full engine queue: keep the PC and all operand/state values; stall instead
  of dropping data. A separate TX wait counter prevents collision with a
  core DELAY/RX timeout. A configured nonzero timeout counts blocked edges,
  including the first. Expiry faults TX_TIMEOUT and aborts all pending TX.
  Space available on the last allowed edge wins over expiry.
- Queue depth excludes the active shift register. Before instruction/host
  admission on an ordinary edge, the transmitter advances its old state and
  may dequeue an old queued byte. Full dequeue+enqueue on one edge succeeds.
  A newly enqueued byte cannot bypass an empty queue on that edge; its first
  possible start is the next edge. Source registers can be changed afterward
  without altering the queued byte or active frame.
- TX_DRAIN retires only after the last full stop bit, not at stop center. It
  need not wait an idle gap after the final frame. The same timeout policy
  applies. HALT does not implicitly drain; software must request it first.

Current model introspection exposes tx_queue, active_tx, tx_peak and tx_frames.
A future host status adapter needs queue count/capacity, full, active/busy,
owner and configuration state. Existing legacy Trace.tx_count is not relabeled
as autonomous occupancy. No status wire opcode or hardware register is claimed.

## Pin ownership and lifecycle priority

While configured and running, TX exclusively drives its pin push-pull,
including idle periods. OUT/OE touching its mask, TXBIT targeting that pin,
and packed SERIAL using it as clock or TX fail before execution. Other core
pins remain available. Open-drain configuration for that pin is rejected.
P2 cannot be TX when the autonomous receiver is enabled, and RX configuration
cannot claim P2 after TX has reserved it. Top-level USB/RMII mode arbitration
is outside this core-only proposal and requires integration checks before RTL.

| Event | Queued/active TX | TX config | Output |
| --- | --- | --- | --- |
| START | Empty, no previous partial frame | Retained | Drive configured idle |
| STOP | Abort both immediately | Retained | Release |
| HALT or any core fault | Abort both immediately | Retained | Release |
| CLEAR while stopped | Empty; cancel wait state | Retained | Release |
| Core reset | Abort both | Cleared | Release; program invalid |
| Deselection | Abort both | Cleared | Release; reset required |
| RX_DISCARD recovery | Existing valid snapshots continue | Retained | Continue TX |

Priority on an asserted reset/deselect/STOP edge suppresses autonomous
advancement and new enqueue. STOP plus an autonomous host write rejects the
write. HALT/fault may cancel a pending launch on that edge, so no driven
start pulse survives. STOP/CLEAR restart begins with a fresh queue, not a
resumed bit. After reset or deselection, reconfigure and reload as required
by the existing loader/reset contract. A fault needs CLEAR before START.
Existing RX control semantics remain inherited; TX retention does not imply
that RX stays enabled after a STOP/CLEAR operation.

These are conditioned-core-edge semantics. The model does not establish raw
asynchronous pin-release delay, reset synchronizer timing or metastability
behavior in silicon. Those require future RTL and physical verification.

## Program size and model evidence

The encoded CRC16 program is **45 words /135 bytes**, leaving **19 of 64
words free**. Its image SHA256 is
`845694e93b707ac355e4e4d2c209e5caa14ffce95f7ba861bd8f97f543fe64f5`.
The earlier 50-word estimate retained GPIO setup and extra source-latch moves.
This version removes both GPIO setup words (TX config owns the line) and
uses direct immediate/RX enqueue for three more savings. The previous
59-word program and production sources remain unchanged.

The actual encoded image passes all 17 lengths, mixed lengths, a 32-packet
maximum-length stream, both corrupted CRC bytes, every stop-bit error and
truncated prefix of an eight-byte request, invalid command and lengths, plus
independent rejection of a deliberately wrong reply delimiter. UART pins
are decoded independently and CRC uses binascii as the oracle. Snapshot
queues keep previous validated replies intact across receive recovery.

Ten new contract tests cover configuration round-trips/validation, all escape
operand patterns and old decoder rejection, 96 framing combinations with an
independent bit-pattern checker, ownership conflicts, full replacement,
timeout, drain, host burst atomicity, source snapshots, legacy trace equality,
and abort priority at queue/start/data/stop/idle phases. Verification is
software-only. There is no synthesis area/timing, RTL equivalence, board
measurement or production host-protocol implementation for these operations.
A depth-32 byte queue adds 256 storage bits and an independent eight-bit TX
snapshot register, before counters, flags, configuration and routing. The
queue/FSM implementation and final capacity still need measured RTL cost.

Reproduce with assertions enabled:

```powershell
python -B -m unittest verification.test_autonomous_tx_model
python -B -m experiments.autonomous_tx.verify
python -B scripts/workflow.py test-model
```

Encoded hex/listing and full logs are in ignored runs/autonomous-tx/.
AUTONOMOUS_TX_MODEL_RESULTS.json records measured cases, source hashes and
commands. Local Codex owns this isolated specification/encoding/model task;
server execution ownership is unchanged. AI assistance implemented and
reviewed the proposal, tests and documentation. No RTL, GDS or KV260 run.
