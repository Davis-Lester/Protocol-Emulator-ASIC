# Queued-transfer and event RTL

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Local Codex owns isolated `codex/full-duplex-rtl` from 28e0ccd, implementing the
encoded model specification in FULL_DUPLEX_ISA.md. This advances reusable
post-fabrication programmability with CPU/wire overlap, counted completions,
local event branches and bounded recovery. Server physical EDA ownership is
unchanged. No synthesis, GDS, FPGA, KV260, remote push or merge was performed.

## Implementation and availability

`src/queued_transfer.v` contains eight pending bytes, eight completion bytes,
a reserved active receive slot, one independently timed SPI byte shifter,
profile staging, event state and soft-wait counters. The core decodes the
specified 7A/8A extension words. It retires accepted submissions independently
of wire completion, snapshots latch/literal bytes, exposes all four counts,
branches on local events and delivers counted receive data to the RX latch.
Existing autonomous UART TX and timed RX execute concurrently.

`ENABLE_QUEUED_TRANSFER=1` with packed serial enabled selects this extension;
core AND ASIC-top defaults remain zero. Capability bit 5 is advertised only
when available. The disabled generate branch removes the module dependency
from legacy standalone core builds. The production/test source manifests and
Questa runner include the new source for explicit enabled builds. Default top
behavior is unchanged, but the changed RTL source has no new physical
qualification. No old GDS/netlist identity is claimed for this implementation.

Production v2 assembler/disassembler supports the new mnemonics and rejects
invalid fields/branch targets. Capability-aware `tools/queued_ops.py` loads the
canonical ten-byte record and provides queue put/pop/status helpers.
`tools/serial_host.load` rejects queued images when capability bit 5 is absent.
Current qualified pre-extension silicon artifacts do not advertise this bit.

The encoded profile/instruction contract and single-byte-per-CS scope are
unchanged. The model wait-age diagnostic now saturates at 65535 rather than
using an unbounded Python integer during infinite waits; no readiness,
timeout outcome or pin behavior changes. RTL and model share that finite
bookkeeping definition. No autonomous background watchdog or DMA is implied.

## New host transport contract

All commands use the existing host SPI format/status codes. Queue put/pop are
atomic and require a running host-owned profile; engine-owned access rejects.
Configuration and disable require stopped state. Existing SERIAL configuration
selects ISA v2 before executing the new instructions.

| Command | Payload | Reply payload | Meaning |
| --- | --- | --- | --- |
| 0x18 PROFILE_HEAD | record bytes 0..3 | none | Start staged profile |
| 0x19 PROFILE_TIMING | record bytes 4..7 | none | Requires preceding head |
| 0x1A PROFILE_COMMIT | record bytes 8..9 (08 08) | none | Validate all fields/pin owners, commit atomically |
| 0x1B PROFILE_DISABLE | none | none | Invalidate profile/queues |
| 0x1C QUEUE_STATUS | none | four bytes | flags, pending count, completed count, diagnostic |
| 0x1D QUEUE_PUT | 1..4 data bytes | none | Atomic pending FIFO append |
| 0x1E QUEUE_POP | one count byte, 1..4 | count data bytes | Atomic oldest-first completion removal |

Status flags: bit 0 configured, bit 1 engine owner. Diagnostic: bit 0 active,
bits 3:1 last timeout reason (0 none, 1 admission, 2 pop, 3 drain, 4 event),
upper bits zero. EVENT_ACK(8) clears the reason along with the new timeout
flag. STOP/reset/abort also clears it. Counts exclude the active shifter.
Bad lengths return BAD_LENGTH, staging/ownership/pin-use operations return
BAD_STATE as applicable, invalid committed profiles/counts return BAD_COUNT,
and capacity failures return FIFO_FULL/FIFO_EMPTY. Rejections change neither
the committed profile nor accepted FIFO contents. Invalid staging never
replaces a working profile. No host API expansion beyond four bytes per
queue transaction is made.

The profile owns clock/TX/RX/CS pins exclusively while configured/running.
Configuration is checked against open-drain, timed-RX and autonomous-TX owners
in both configuration directions. OUT/OE/TXBIT conflict faults; legacy SERIAL
is unavailable while the queued profile owns the clocked transfer resource.
Input sampling, generated clocks and cancellation stay on the system clock.
The top's existing asynchronous deselection gating releases public pins before
conditioned core reset; no new wrapper or analog reset assumption is introduced.

## Verification evidence

Fresh main differential run: 422442 rising edges against QueuedEngine with
real host-boundary loading/configuration commands. It compares public output
values/enables, running/fault/PC, RX/TX latches, timed RX flags, autonomous TX
state, both queue counts, active state, wait age and timeout reason every edge.
A reservation assertion checks completed+active<=8. The same executable checks
the disabled instance against frozen pre-extension core 28e0ccd. Captured
model vectors are accepted for reuse only with matching generator/model/tool
source hashes.

Coverage includes every primary op/argument combination, all branch masks
at boundary targets, all modes/orders at half-periods 3/10, 537 cancellation
phase/action cases, simultaneous SPI/UART active cancellation, full RX/pending
backpressure, soft timeout boundaries, 100-byte randomized host contention,
invalid staging/ownership/atomic-full rejection, infinite wait beyond 65535
edges, malformed UART stop -> event/error branch, and the combined 53-word
CRC16/SPI case. Core reset represents conditioned wrapper deselection in those
phase sweeps; the independent pin bench tests actual top-level ena gating.

Supplement: 15002 additional compared edges exercise the 13-word counted
consumer, all count selectors during active work, and nonzero high-byte
half-period/timeout profiles. Frozen feature-off comparison remains active.
Total: **437444 model/RTL edges**. The deliberate expected-pin mutation is
rejected at row zero with a nonzero simulator exit, confirming the harness
failure criterion. A direct RTL event test checks set-dominant ACK, persistent
level readiness, timeout reason and abort cleanup. The sticky-source test input
is internal; core production use ties it low and aggregates real UART errors.

Independent enabled-top test loads the public host-SPI protocol and all 53
program words, verifies 78 decoded UART reply bytes and eight SPI byte/CS
frames through a loopback peer, checks queued command ownership and invalid
profile rejection, STOP release, restart, asynchronous deselection and reset
program invalidation. The 53-word image is 159 bytes with 11 words free; public
and private assembler images match exactly. Its SPI completions remain buffered
by design: this is bounded concurrent traffic, not unlimited SPI streaming.

The retained default-profile pin regression passes 383 legacy and 1055
autonomous CRC reply bytes and 3995056 frozen full-top reference cycles.
Questa compilation/simulation report zero errors/warnings. All **182 software
tests** pass, including six new public assembler/host tests. Feature-enabled
ASIC-top Verilator lint passes without warnings with filename naming excluded,
and latch/multiple-driver errors enabled. Repository check passes; it is
infrastructure verification, not design verification. No synthesis result,
area/timing/Fmax or mapped GL qualification is inferred.

Simulation elaboration logs retain testbench timescale/width notices; native
C++ compilation retains generated Windows-path escape warnings. These are
not silently classified as a warning-free toolchain. Enabled production RTL
lint is clean. The first differential attempt found branch illegal-mask versus
range fault priority; decode now precedes range checking as in the model.
An enabled-parameter lint width notice was fixed with explicit zero comparisons.

## Reproduce and review

```powershell
python -B -m experiments.full_duplex_isa.run_rtl
# Pass its printed run directory to the supplementary checker:
python -B -m experiments.full_duplex_isa.supplement_rtl <run-directory>
python -B scripts/questa_engine.py --bin C:/intelFPGA/23.1std/questa_fse/win64 --compare-reference
python -B scripts/workflow.py test-model
python -B scripts/workflow.py check
```

QUEUED_TRANSFER_RTL_RESULTS.json records commands/exits, tools, source/image/log
hashes, parsed PASS criteria and limitations. Raw vectors, executables and logs
remain ignored under runs/. AI assistance implemented RTL/host integration,
generated and independently checked traces/peers, diagnosed the decode mismatch,
and documented evidence. Local Codex owns this implementation and verification;
server physical EDA ownership remains unchanged. KV260 is on hold. No physical
run, remote push, merge or publication occurred.
