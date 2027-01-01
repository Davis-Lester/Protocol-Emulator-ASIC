# Opt-in autonomous TX RTL implementation

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

This isolated codex/autonomous-tx-rtl branch implements the 26c620e software
contract. It enables the programmable engine to queue validated replies while
continuing receive/parsing, with explicit ownership and lifecycle semantics.
No synthesis, GDS, Vivado, FPGA fixture or KV260 execution is part of this work.

## Hardware and software integration

`ENABLE_AUTONOMOUS_TX` defaults to zero in both protocol_core and the Tiny
Tapeout top. Enable it explicitly for the new path; packed serial support
is also required. The dedicated `autonomous_tx.v` module contains a 32-byte
snapshot FIFO and independent integer-clock frame serializer. Queue storage
is retained across reset as dead data; validity, pointers, active frame and
timing state are reset/aborted. The active shift register is additional to
the 32 queue slots. No new instruction stream or second PC is required.

The E...6A TX_PUT/TX_RX/TX_IMM/TX_DRAIN encodings and framing/configuration
record are unchanged from AUTONOMOUS_TX_SPEC.md. The public assembler and
disassembler now accept them with ISA v2. Public/private assemblers produce
the identical 45-word /135-byte CRC16 image, with 19 free words and SHA256
845694e93b707ac355e4e4d2c209e5caa14ffce95f7ba861bd8f97f543fe64f5.
Capability bit 4 is advertised only when the parameter and packed support
are enabled. The capability-aware host loader rejects unsupported images
before STOP/load mutations. Default-off hardware still rejects execution
of these escape words.

The queue copies bytes rather than holding pointers into packet storage.
Its producer is either the core or host, never both. Core enqueue snapshots
TX/RX/immediate data, stalls on full, and uses its own wait counter. A finite
timeout faults TX_TIMEOUT and aborts pending transmission. The consumer can
pop an existing entry before same-edge enqueue, permitting full replacement;
new data cannot bypass an empty FIFO. Ready computation predicts dequeue
without feeding abort/fault back into a combinational readiness loop.

Frames support width 5..8, even/odd/no parity, LSB/MSB, one/two stop bits,
idle inversion, 4..65535 clocks/bit and 0..65535 inter-frame gap clocks.
TX_DRAIN waits through the full final stop interval. HALT/fault/STOP abort
instead of implicitly draining. Reset/deselection also clear configuration;
STOP/CLEAR retain configuration but empty the queue and release pins. The
existing top-level selection/reset gates release outputs on deselection.

The configured pin is exclusively driven while running, including idle.
Conflicting OUT/OE/TXBIT/packed-serial writes fault before side effects.
Legacy GET_TX is rejected while configured, and host WRITE_TX is rejected
for engine-owned TX or while stopped. Existing legacy FIFO data is kept
separate. Open-drain and active timed-RX pin conflicts are rejected. The RTL
checks the actual configured timed-RX pin, rather than assuming it is P2.
Other top-level USB/RMII modes retain their existing host routing and resets.

## Atomic host commands

The SPI front end stages at most four payload bytes. Three stopped-only
commands therefore carry the versioned ten-byte configuration without widening
that interface. Bytes are sent in the order of Config.pack()/configuration().

| Command | Payload | Action |
| --- | --- | --- |
| 0x13 | record bytes 0..3 | Begin/replace header staging |
| 0x14 | record bytes 4..7 | Stage bit period and gap; requires header |
| 0x15 | record bytes 8..9 | Validate all fields and atomically commit; requires both prior chunks |
| 0x16 | empty | Disable TX and discard staging, while stopped |
| 0x17 | empty | Read four status bytes |

Configuration's bit-period/gap/timeout fields remain little-endian within
the record; the existing core payload bus right-aligns SPI bytes. Failed
validation leaves committed state unchanged. Out-of-order fragments report
BAD_STATE, bad length BAD_LENGTH, invalid fields/pin conflicts at commit
BAD_COUNT, and unsupported features BAD_COMMAND. Running configuration and
conflicting CONFIG_OD/CONFIG_TIMED_RX changes report BAD_STATE. STOP/CLEAR,
disable and reset discard partial staging. A new header begins a new staging
sequence. Truncated SPI frames never reach the core request interface.

Status data bytes are flags, queue count, capacity=32 and configured pin.
Flag bits 0..3 are configured, engine-producer, busy and queue-full; upper
bits are zero. Owner/pin are retained fields meaningful when configured.
Status is a pre-edge snapshot; a simultaneous dequeue may admit a write even
if the snapshot count is full. Burst writes of 1..4 bytes are atomic. The
existing TX_READY indication denotes host admission only; it is low for
engine-owned autonomous TX. `tools.tx_ops` provides configuration(),
configure(), disable() and status(); callers stop the engine before changing
configuration. No external host adapter or real transport was exercised.

## Verification and reproducibility

AUTONOMOUS_TX_RTL_RESULTS.json records the final exact source hashes, tool
versions, commands, exit statuses and inspected acceptance markers. Full
outputs remain in ignored runs/. The focused differential runner uses
Verilator 5.026 and native g++; top-level/legacy pin tests use Questa Intel
Starter 2023.3. All are behavioral RTL tests, without a PDK or SDF.

The final fresh-vector run passes 3,767,611 model comparisons plus 346,354
host-burst comparisons (4,113,965 edges total), with disabled-baseline equality
over both sets. Independent SPI/UART checks pass 383 reply bytes. The inherited
full RTL suite passes with zero compile/simulation errors or warnings, and
all 135 software tests pass. Icarus 13 compiles the opt-in top-level bench.
Five parameter-width lint notices (four LOGNOT and one GENIF) are inherited
from the frozen baseline; no new-module width diagnostics remain.

The differential test drives real core host commands to load programs and
stage configuration. It compares pins, PC, running/fault, RX/TX latches,
RX state, autonomous queue occupancy/busy and wait count every edge against
the encoded model. It covers all 4,096 operation/operand patterns, 96 framing
configurations, ownership, backpressure/deadlines, STOP/reset/HALT/fault
phases, disabled decoding, 17 payload lengths, a 32-packet maximum-length
stream, and CRC/framing/truncation recovery. An independent UART/CRC oracle
checks expected packet bytes during vector generation. The disabled DUT is
compared on every edge with the frozen pre-change RTL at 26c620e. A deliberate
expected-output mutation must fail at row zero.

Additional vectors check 100 pointer-wrapping host bursts, full and partial
space rejection, status and final draining. The independent top-level SPI
bench loads the 45-word image and decodes 383 reply bytes. It tests failed
configuration rollback, running-state rejection, partial SPI frames,
producer/pin/open-drain conflicts, STOP/restart and live deselection. The
inherited full RTL pin regression is also run with the new parameter off.

Reproduce on the configured Windows tool installation:

```powershell
python -B -m experiments.autonomous_tx.run_rtl
python -B -m experiments.autonomous_tx.run_spi
python -B scripts/questa_engine.py --bin C:/intelFPGA/23.1std/questa_fse/win64
python -B scripts/workflow.py test-model
python -B scripts/workflow.py check
```

Hash-checked --reuse-vectors is available for iterating RTL without changing
the generator/model dependencies. A final fresh-vector run binds the public
encoder, independent model, RTL and added host-burst checks together. No
internal RTL state is deposited to create protocol traffic.

Earlier setup trials caught missing Verilator environment configuration,
strict-compiler declaration ordering and a testbench baseline-source wiring
issue. These are retained as failed runs and do not supply pass evidence.
Final lint diagnostics and inspected tool warnings are recorded in the
results. Existing parameter-width lint notices are distinct from design
simulation errors. No physical area, timing, power or FPGA compatibility
result is inferred from these tests.

Local Codex owns implementation and local verification. Server EDA ownership
is unchanged. AI assistance implemented the RTL/tools/testbenches, reviewed
the model comparison and documented evidence. Prior GDS/GL/board results
apply to their older source identities, not to this newly enabled feature.
Physical and board execution remain on hold; measure synthesis cost and
review the implementation before considering a new GDS or KV260 run.
