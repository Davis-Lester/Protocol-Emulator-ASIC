# Opt-in packet command/reply RTL

Local implementation branch: `local/packet-rtl`, based on the reviewed
software assessment at `c86ce9d8affbeb34b3878ddf1bf0d08eba830eb2`.
This implements the 35-word candidate selected in [the assessment](PACKET_ASSESSMENT.md).
Local Codex owns the RTL, software interfaces and behavioral verification.
GDS, FPGA builds and KV260 execution remain deferred.

## Build selection and compatibility

`ENABLE_PACKET_OPS` defaults to **0** in both `protocol_core` and the Tiny
Tapeout top. Set it to 1 in an experimental build to include these operations.
Packed serial, timed RX and autonomous RX must also be built; the standalone
core defaults those features off. Runtime CONFIG_SERIAL must select ISA v2.
An enabled build still rejects packet instructions while ISA v1 is selected.

SERIAL_CAPS (0C) retains its two-byte version/features response. Feature bit
2 advertises this packet extension; bits 0/1 retain packed serial and autonomous
RX meanings. A fully enabled build returns feature byte 07. Default existing
hardware returns 03. The capability-aware loader rejects a packet image on
an older device before STOP, CLEAR or a load command. It requires all three
capabilities and checks assembly/reserved fields before device access.

The experimental accumulator operations from the assessment are **not**
implemented. Memory remains 64 × 24 bits. The byte path reuses the existing
RX and TX shifters and adds no accumulator or arithmetic flags. Recovery
does add a 16-bit configuration register; its execution counter is the
existing shared delay/timeout counter. No area or timing claim follows
from these structural counts.

## Instruction contract

All words below are 24 bits. A branch address is 0–63 in bits 13:8. Unused
bits must be zero, and invalid reserved fields fault as illegal instructions.

| Syntax, ISA v2 | Encoding | Effect |
| --- | --- | --- |
| XOR_RX_IMM value | E0003A OR (value << 8) | RX ← RX XOR literal, literal 0–255 |
| BR_TX_RX target | E0004A OR (target << 8) | Branch if TX equals RX |
| RX_OR failure_target | E0000E OR (target << 8) | Consume timed byte, or branch on error/timeout |
| RX_OR_IDLE failure_target | E0004E OR (target << 8) | Same receive operation, with an unbounded wait |
| RX_DISCARD | E0001E | Flush receive queue, partial frame and sticky receive errors |

RX_OR_IDLE is one flag variant of RX_OR, giving four operation types with
five assembler mnemonics. Arithmetic and compare need no enabled receiver.
Receive and discard require an armed, engine-owned timed receiver; otherwise
they fault with code 1. Arithmetic, movement, branching and discard preserve
packed parity, TX/RX host FIFOs, profile configuration and pin direction.
XOR changes RX and preserves TX. Discard preserves both engine shifters.

Single-edge operations have no branch delay slot. Compare targets are
range-checked only when taken. Receive failure targets are range-checked
only on failure. A bad taken target faults with code 2 and releases pins.

RX_OR tests pre-edge state in this order:

1. Validate the receiver enable and owner.
2. Sticky framing or overrun causes a failure branch without consuming data.
3. A queued byte is consumed into RX and wins over a final timeout check.
4. Otherwise wait, or branch on the last permitted unsuccessful check.

A completing byte cannot bypass an empty FIFO on its completion edge.
A full FIFO can replace the consumed head with that edge's completing byte.
The failure branch preserves the queue and sticky errors for an explicit
RX_DISCARD. It does not latch an engine fault. STOP and reset suppress
instruction consumption/discard.

On its execution edge RX_DISCARD clears receive state and qualifies the
currently synchronized idle level. A start arriving on the next sample
must therefore be recognized. This differs from disarming the receiver:
profile, enable and owner remain active. Bytes in flight may be lost; this
is bounded resynchronization, not lossless overflow recovery.

## Timeout configuration

New stopped-only host command **12** takes exactly two big-endian bytes,
an unsigned timeout from 1 to 65535. It changes only the packet receive
timeout and does not invalidate the image or select an ISA. The reset value
is **3000**. STOP/CLEAR retain this setting; reset/deselection restore it.
RX_OR_IDLE ignores the configured timeout but still branches on sticky errors.

Status precedence is unsupported feature (1), wrong length (2), running (3),
zero timeout (4), success (0). A queued byte succeeds even on the final
allowed check; an empty-FIFO completion on that edge is not visible yet.

`tools.serial_host.load` accepts `packet_timeout=3000` and configures command
12 when the image requires packet operations. Ordinary older v2 images
retain their existing command sequence. Invalid timeout values fail before
any device access.

## Exact 35-word program

`programs/packet_uart_reply.asm` assembles byte-for-byte to the selected
assessment image. At a nominal 20 MHz it uses P2/RX and P1/TX, 8N1, 174
clocks/bit. Request/reply:

```
A5 01 payload (01 XOR payload)  ->  payload (01 XOR payload)
```

The checksum is an eight-bit XOR, not a CRC. Paired corruptions can pass;
the unescaped sync marker also permits ambiguous nested frames. The
framing/integrity limits and tested quiet recovery intervals in the
assessment remain unchanged. Separate pins permit reply start before the
request's entire stop interval ends. This is not single-wire turnaround.

For a future enabled device, software initialization after a transport is
available is:

```python
from tools.assembler import assemble
from tools.serial_host import load, start
from tools.timed_rx_host import set_owner, configure

words = assemble(source, isa=2)
load(exchange, words, half_period=10, fifo_timeout=64, packet_timeout=3000)
set_owner(exchange, engine=True)
configure(exchange, pin=2, bit_ticks=174)
start(exchange)
```

This is a streaming program, so the finite-program `read_result` helper
does not apply. No hardware execution was performed for this implementation.

## Reproduction and acceptance

Run in this checkout, with Python, Verilator 5.026 and a C++20 compiler:

```powershell
python scripts/workflow.py test-model
python scripts/workflow.py check
python -m experiments.serial_rx.run_packet_rtl
python -m experiments.serial_rx.run_autonomous_rtl
python -m experiments.programmable_serial.run_rtl --verilator-root C:/msys64/ucrt64/share/verilator
python -m experiments.programmable_serial.run_rtl --verilator-root C:/msys64/ucrt64/share/verilator --legacy
```

`run_packet_rtl` compares pins, enables, running/fault state, PC, RX, TX,
receive flags, timeout configuration and packed parity against the original
assessed `ReuseRecoveryEngine` on every supplied edge. It loads state through
host commands and input pins rather than force/deposit into DUT registers.
All 256 payload values and all 256 immediate literals are covered, together
with malformed data, each truncation boundary, bad stop bits, exact timeout
limits, ownership guards, disabled/v1 decode, full/empty simultaneous FIFO
events, sticky errors, discard, parity preservation, STOP/CLEAR/reset and
immediate post-discard start.

The independent UART decoder checks request-selected reply bytes in the
model vectors; every resulting RTL output edge must match those vectors.
A deliberate expected-output mutation must fail simulation, proving that
comparison failure reaches the runner's result. A separate top-level SPI
bench exercises capability discovery, all 35 image writes, timeout/owner/RX
configuration, bad-check rejection, framing/timeout recovery, six checked
reply bytes, and deselection while a reply actively drives the pin.

Each runner saves source commit, input hashes, commands, exit status,
tool versions and full logs under ignored `runs/`. A PASS requires parsed
comparison/assertion markers, not merely a zero tool exit. These are
behavioral simulations with no PDK, extracted delays, timing closure or
physical interoperability claims. The repository structure check is not
design verification.

AI contribution: Codex implemented the opt-in RTL path, flush behavior,
assembler/disassembler and capability-aware loading, generated the exact
candidate program, and authored the behavioral verification and this
contract. Existing physical checkpoints and production defaults were kept
separate from this experimental extension.
