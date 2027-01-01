# TX FIFO write-control and antenna repair candidate

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Isolated branch codex/tx-fifo-timing starts at 668ad6f. RTL implementation is
aede6bb. Local Codex owns implementation, local checks and review; the user
owns push/run and server physical EDA ownership is unchanged. KV260 is held.

## Failed route and repair

The provided GDS_logs (2).zip matches the parent candidate. Slow setup slack
is -1.421059 ns on pc[2] to independent_tx.sender.fifo[7][3], with other worst
paths also ending in FIFO storage. All slew limits passed after the previous
repair. The remaining antenna net is net28139 at wire28138/A: Metal2
cumulative area ratio 203.78 exceeds 200. Detail routing used all three
antenna repair passes, adding diodes on each pass and leaving one violation.
The archive hash and raw metrics are recorded in TX_FIFO_TIMING_RESULTS.json.

The new enqueue predicate recognizes valid TX_PUT/TX_RX/TX_IMM instructions
and directly checks running, STOP exclusion, PC range, configuration/owner,
reserved fields and available queue space. It no longer waits on unrelated
instruction-family checks through the global priority fault result. Fault
reporting itself is unchanged. Yosys SAT independently proves this admission
predicate equals the original for arbitrary instruction words/shared register
cut points, serial feature enabled and disabled. Only sequential cut-point
cells may be ignored; no combinational operation is omitted. This is an
admission proof, not full sequential core equivalence.

FIFO RAM writes no longer depend on abort. Abort still clears count/pointers
and frame validity immediately. A write on that edge changes only invalid
RAM data; every slot is overwritten before it can become valid again. The
FIFO byte mux uses the qualified offset's low two bits rather than a general
wide arithmetic part-select. Legal host bursts remain at most four bytes;
engine enqueues remain one byte. No FIFO depth, opcode, timing cycle, public
state, pin release or backpressure behavior was changed. No extra stage or
state bit was introduced. The earlier timer cancellation repair is retained.

Antenna repair now requests up to eight detailed-route passes and a 25% detail-route
ratio margin, plus 20% global-route ratio margin (previous resolved defaults
were three/10%/10%). This targets the exhausted repair loop and late geometry
changes. Cell antenna limits, 20 ns clock, hold/setup/slew repair targets and
all signoff timing exceptions remain unchanged. Diodes/rerouting can affect
timing, so every corner must be checked again; these settings do not prove
that the next route is clean.

A new check_antenna.py guard requires all three final antenna metrics to be
present, unique and zero. It executes inside the GDS job after the official
action, before dependent GL/precheck jobs. Nonzero/missing metrics fail the
job and avoid spending GL time on an antenna-invalid result. Unit cases
cover zero, violations, missing/duplicate and malformed values; the guard
also rejects the actual failed-route CSV. No checker threshold is bypassed.

## Reviewed local verification

- 3,767,611 primary plus 346,354 host-burst model/RTL edges pass, 4,113,965
  total. Generator/model hash checks, disabled-core comparison and the
  deliberate mismatch negative control pass.
- Full Questa pin regression passes all existing protocols plus 383 legacy
  and 1055 autonomous CRC16 reply bytes, including the 32-packet stream.
- 200,000 primitive comparison cycles against frozen pre-repair RTL pass,
  checking all serializer outputs and valid burst counts 0..4. This exercises
  all host byte lanes and abort/enable/reset pressure.
- Enqueue admission SAT proof passes both feature configurations.
- All 137 software tests pass, including the antenna guard. Workflow lint,
  infrastructure and diff checks pass. ASIC-top latch/multiple-driver checks
  pass with one inherited rmii_active SYNCASYNCNET notice.

TX_FIFO_TIMING_RESULTS.json binds final source/test inputs, exact commands,
tool versions and log hashes. Runs began at 668ad6f plus working-tree edits;
those captured source hashes match the committed candidate. Full logs stay
in ignored runs/. These are
behavioral/logic/setup results, not new routed timing or mapped GL results.
The model, packet programs and production USB/RMII behavior are unchanged.

Reproduce using the configured local tools (run Questa checks sequentially):

```powershell
python -B -m experiments.autonomous_tx.run_rtl
python -B scripts/questa_engine.py --bin C:/intelFPGA/23.1std/questa_fse/win64
python -B -m experiments.autonomous_tx.run_cancel_equivalence
python -B scripts/workflow.py test-model
python -B scripts/workflow.py check
```

With native Linux Yosys use experiments.autonomous_tx.prove_tx_enqueue and
--yosys /path/to/yosys; --git can select Windows Git for Windows worktrees.

## GDS handoff and architecture review

The top remains TX-enabled, 8x4, 20 ns, CMOS5L, with all 31 fresh-netlist GL
shards. Production USB and Ethernet remain included for this controlled run.
Their usefulness/cost is separately reviewed in USB_RMII_COST_REVIEW.md and
USB_RMII_COST_RESULTS.json. Engine-only costs 52.74% less mapped area in
matched experiments, supporting an engine-first next silicon baseline;
that alternate architecture is not implemented or physically qualified here.

Push only the isolated candidate:

```powershell
git -C "C:\Users\Lester\.codex\worktrees\tx-fifo-timing\protocol-emulator-asic" push https://github.com/Davis-Lester/Protocol-Emulator-ASIC.git codex/tx-fifo-timing
```

This branch enters the fresh official GDS path; the old netlist fails the
physical-input guard because RTL/configuration changed. Review actual FIFO
write paths, setup/hold at all corners, zero final antenna/slew/fanout/cap
violations, DRC/LVS, precheck and all GL shards. Confirm the resolved repair budget/margins (clean early exit is valid)
and inspect final antenna
reports, not only early global-route results. Physical repair overhead,
utilization and congestion must be recorded alongside logic area. No new
routed improvement is claimed until those reports pass. No push/merge, GDS,
Vivado or KV260 run was launched. AI assistance implemented/proved/tested the
repair, strengthened the guard and produced the mode-cost assessment.
