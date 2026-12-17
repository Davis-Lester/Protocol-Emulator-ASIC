RTL branch status: an opt-in implementation and public assembler/loader
support now exist on local/byte-packet-rtl. ENABLE_BYTE_OPS defaults off;
capability bit 3 plus existing prerequisites are required. The original
model-only milestone below remains the semantic reference. See
[BYTE_PACKET_RTL.md](BYTE_PACKET_RTL.md) for current verification and limits.

# Private byte-storage, counting, CRC16 and serializer ISA contract

Local Codex owns local/variable-packet-isa from study 15e9e35. This is an
encoded, executable SOFTWARE MODEL proposal. Public tools, ISA capability
responses, model/engine.py and production RTL are unchanged. No synthesis,
GDS, FPGA or KV260 execution is part of this task. New words MUST NOT be
loaded on the current chip. Existing packet capability bit 2 is insufficient;
any future hardware needs a distinct advertised capability and loader preflight.
Codepoints below are private, not a published ISA allocation.

This work advances program capacity and independently checked protocol
execution: it replaces structural estimates with a real 24-bit image,
real branch addresses, single-level CALL/RET and actual UART bit instructions.

## Encoding and assembly

All instructions remain 24 bits. New family:

`word = 0xE0005A | (operation << 16) | (argument << 8)`.

Bits 23:20 are E; bits 19:16 select operation; bits 15:8 hold argument;
bits 7:0 must equal 5A. All unused argument bits/values are illegal even
for an untaken branch. No-argument forms require argument zero. Operands
are unsigned; branches and calls have six-bit absolute targets.

| Op | Mnemonic | Argument | Effect |
| --- | --- | --- | --- |
| 0 | COUNT_RX | 0 | If RX<=16, saved length and remaining count <- RX; valid count/read cursor <- 0 |
| 1 | BR_RX_GT_CAP target | 0..63 | Branch if RX>16 |
| 2 | BR_COUNT_ZERO target | 0..63 | Branch if remaining count is zero |
| 3 | COUNT_DEC | 0 | Decrement remaining count; zero is an underflow trap |
| 4 | BUF_APPEND_RX | 0 | Store RX at valid count, then increment valid count |
| 5 | BUF_REWIND | 0 | Set read cursor to zero |
| 6 | BR_BUF_END target | 0..63 | Branch if read cursor equals valid count |
| 7 | BUF_READ_RX | 0 | Load RX from read cursor, then increment cursor |
| 8 | LEN_TX | 0 | Zero-extend saved length into TX |
| 9 | CRC_INIT seed | 0..1 | CRC <- 0000 for 0, FFFF for 1 |
| A | CRC_FEED source | 0..2 | CRC <- CRC XOR (selected byte << 8); source RX / saved length / TX |
| B | CRC_STEP | 0 | Eight one-bit CRC16 updates over eight clocks |
| C | CRC_TX byte | 0..1 | Copy high / low CRC byte into TX |
| D | CALL target | 0..63 | Save PC+1 and branch; no nesting |
| E | RET | 0 | Branch to saved return address and invalidate it |
| F | CRC_FEED_IMM byte | 0..255 | CRC <- CRC XOR (literal byte << 8) |

Example words: COUNT_RX E0005A; CRC_INIT 1 E9015A; CRC_FEED_IMM 1 EF015A;
CRC_STEP EB005A; CALL 50 ED325A; RET EE005A.

The escape cannot alias packed transfers (their low bit is 1), timed receive
(low nibble 2), BRRX/BRPARITY (low three bits 100), movement (06), packet
receive (0E/4E), discard (1E), immediate XOR (3A), or comparison (4A).
The existing extension-disabled/current decoders reject these words.

Private compile_source uses two passes and public assembler placeholders,
then patches private words without changing word count. Duplicate labels,
oversized images, invalid arity/operands and out-of-image private assembly
targets are rejected. disassemble_private round-trips the full image with
absolute numeric targets. Generated .hex/.listing/.disasm are ignored run
artifacts; the reviewable source is experiments/variable_packet/crc16_reply.asm.

## Architectural state and exact edge semantics

Capacity is fixed at 16 bytes for this proposal. Storage is 16x8 bits, with
five-bit saved length, remaining count, read cursor and valid count. CRC is
16 bits; CRC progress needs four bits; return state is six bits plus validity.
Total explicit added architectural state is 175 bits, excluding existing
TX/RX shifters, loop counter, receiver FIFO, decoder and routing. This is
not mapped area, PDK evidence or an optimized lower bound.

All operations retire in one edge except CRC_STEP. They preserve host FIFOs,
receiver profile/ownership, pin configuration and parity. COUNT operations
preserve the existing loop counter so the UART subroutine can use LOOP 8.
CRC feed/init/step preserve RX/TX; CRC_TX and LEN_TX change only TX. Buffer
read changes RX; append does not. All unrelated new state is preserved.

COUNT_RX invalidates prior stored data logically, without bulk memory writes.
Appending requires valid_count<saved_length and valid_count<16; reading
requires cursor<valid_count. REWIND does not change either valid count or
saved length. No stale physical storage is readable after invalidation.
COUNT_RX rejects values above capacity rather than truncating them.

CRC is non-reflected polynomial 1021. On each CRC_STEP edge, shift CRC left
and XOR 1021 if its pre-edge high bit was one; mask to 16 bits. The first
seven edges hold PC and do not retire; the eighth retires and advances PC.
The receiver continues stepping during the operation. RX is sampled only
by the preceding FEED operation, not reread while busy. CRC_INIT seed 1
matches the study's IBM-3740 profile; seed 0 permits the corresponding zero
initialization. Reflection, programmable polynomial and CRC8 are not encoded
in this proposal. This is reusable CRC16 assistance, not arbitrary CRC logic.

Branch target validity is checked only when taken. CALL checks target and
return address against loaded word_count before committing either; returning
past the image is not legal, even when the address fits six bits. A call in
the last word faults, since PC+1 is outside the image. RET validates its
saved target before branching. Targets never wrap modulo 64. The private
assembler is stricter and rejects out-of-image static targets; raw-word tests
exercise runtime taken/untaken behavior.

CALL/RET preserve CRC, storage/counts, RX/TX, loop counter and receiver.
Nested calls are rejected; there is no stack or recursion. The chosen UART
routine clobbers TX and the existing loop counter while preserving RX, CRC,
buffer and length/count metadata. Callers load TX before calling it.

## Fault, reset, stop and recovery contract

Bad operand/disabled extension: existing ILLEGAL_INSTRUCTION (1).
Invalid taken target or return: PC_RANGE (2). Other errors use PROGRAM_TRAP
(7) with private reason 90 buffer bounds, 91 count underflow, 92 nested
call, 93 return without a call, 94 COUNT_RX over capacity (hex reason bytes).
An invalid operation does not perform its memory/register/branch action;
the resulting stop invalidates logical byte state and releases output pins.

Reset, START, STOP, CLEAR and deselection clear logical lengths/counters,
CRC/progress and return validity. STOP/reset/deselection suppress execution
on that edge, including CRC updates. Physical storage need not be erased
by STOP/CLEAR/START because valid count is cleared. The software reset also
zeroes its backing array; this is not an asynchronous RAM-clear requirement.
Start additionally follows inherited register/pin initialization and fault
preconditions. Existing receiver ownership/flush behavior is inherited from
the packet cycle model. This study does not establish RTL lifecycle equivalence.

RX_DISCARD retains its existing receiver-only meaning: flush receiver FIFO,
partial frame and sticky errors while preserving CRC/storage/count/return
state. The program's recovery path is outside the UART subroutine and jumps
to seek; the next accepted length executes COUNT_RX and CRC_INIT before any
new output. Bad frames do not cause stale payload output in this program.

## Exact CRC16 program and fit

Request A5 01 N payload[N] crc_hi crc_lo, N=0..16; response changes delimiter
to 5A and echoes the validated protected body. CRC covers command, length
and payload. No host intervention during execution. No reply before complete
validation. No escaping; quiet recovery gaps remain required as in the study.

The assembled image is **59 words / 177 bytes**, leaving five words free.
Addresses: seek 2, command 5, length 8, payload 16, checksum_hi 23,
checksum_lo 27, send 31, reply 38, trailer 43, recover 48, uart 50, bit 53.
The UART routine occupies 50..58; six CALL sites target 50. Branch and return
addresses are real absolute word addresses, not symbolic size estimates.
There is no unexecuted shared-UART macro in this image. Serializer words:

```text
50 600008 LOOP 8
51 100200 OUT 2,0
52 3000ad DELAY 173
53 900001 TXBIT P1,LSB
54 3000ac DELAY 172
55 700035 DJNZ 53
56 100202 OUT 2,2
57 3000ab DELAY 171
58 ee005a RET
```

The image SHA256, packed as three big-endian bytes per word, is
eb1d31f156868aa91214319ab443b102ca1e439c29702eca61c66ca8cf798439.
Fitting this software image does not imply silicon area or timing closure.
The private opcode/decode and safety contract still need RTL design review
before an implementation task is authorized.

## Verification and reproduction

```powershell
python experiments/variable_packet/verify_encoded.py
python -m unittest discover -s verification -p test_*.py
python scripts/workflow.py check
```

The runner executes actual words on ByteEngine, which extends the existing
cycle model and timed receiver. The existing UART encoder drives P2 at each
clock and an independent center-sampling monitor decodes P1/start/data/stop.
It checks output bytes, engine faults, FIFO occupancy, continued execution
and return invalidation. This is a pin-level SOFTWARE MODEL check, not RTL.

Coverage: all lengths 0..16; maximum zero/FF/A5 payloads; repeated requests;
every truncation and bad-stop position of a representative frame; lengths
17 and 255; wrong command; either checksum byte corrupted; clean recovery.
Raw words exercise all 4096 operation/operand combinations, disabled/current
decoder rejection, reserved values, bounds, count underflow, nested/empty/
invalid returns, call fallthrough overflow, taken/untaken targets and aborts.
512 CRC byte/seed cases compare with binascii.crc_hqx, each requiring exactly
eight update edges. All TX/immediate feed values and lifecycle aborts are
checked. Full assemble/disassemble/reassemble must reproduce all 59 words.

The two-byte receive FIFO is unchanged. Stop-and-wait tests peak at one byte;
blocking TX remains a throughput limit. This task does not add autonomous
TX, a larger FIFO or lossless streaming. The earlier event-model buffering
sweep is not automatically a cycle-model throughput qualification.

Source identity, hashes, Python version/platform, image/listing, exact case
measurements and pass/fail are saved under ignored runs/variable-packet-encoded.
AI contribution: Codex specified/encoded these private operations, extended
the software model, authored assembly and tests and reviewed the evidence.
Public ISA/loader and all hardware remain unchanged.


Verified committed model f299cd2: PASS, 38 independent UART
pin episodes / 3,046,040 execution edges, every payload length 0..16,
and a corrupted-image negative control rejected by the UART checker.
4096 operand encodings, 512 CRC byte/seed cases and 512 extra feed-source
cases pass, along with bounds, target, lifecycle and compatibility checks.
All recorded source hashes still match. The 59-word image SHA256 is unchanged.
111 pre-existing software tests and structure checks pass. First reply start
is six cycles after final checksum FIFO consumption / seven after enqueue
for the isolated length sweep (0.30 / 0.35 us at nominal 20 MHz), with FIFO
high water one. These are cycle-model measurements, not FPGA/RTL results.
Reviewed summary: BYTE_PACKET_ISA_RESULTS.json; raw logs/image/listing:
runs/variable-packet-encoded. No physical size or maximum frequency is known.
