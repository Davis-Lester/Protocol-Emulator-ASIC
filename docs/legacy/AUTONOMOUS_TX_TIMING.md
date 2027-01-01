# Autonomous TX timing repair candidate

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Branch codex/autonomous-tx-timing is isolated from failed candidate 3abbeca.
Local Codex owns this RTL repair, verification and setup review. The user
will push/start the official GDS workflow; server physical EDA ownership is
unchanged. This advances physical feasibility of autonomous programmable TX.

The uploaded GDS_logs.zip matches the failed candidate RTL after newline
normalization. Slow-corner setup slack is -0.603064 ns, with total negative
setup slack -5.935975 ns. The worst reported path launches at engine.pc[5]
and ends at engine.independent_tx.sender.left[4]. Fast/typical setup slack
is +4.557789 /+4.087800 ns; hold slack is positive at all three corners.
Archive SHA256, corner values, tool commands and verification evidence hashes
are in AUTONOMOUS_TX_TIMING_RESULTS.json.

The instruction/fault abort signal previously controlled the data muxes of
left, gap_left, slot and data, as well as immediate validity. The repair
keeps immediate abort on queue pointers/count and busy. A single registered
cancelled bit scrubs dead timer state on the following edge. Timer read-ahead
uses advance_pop, independent of abort; its results are unobservable when
busy/count were invalidated on that edge. This removes combinational abort
decode from the wide timing/data-register updates, without adding an
instruction, UART bit, enqueue, reply, STOP or reset cycle.

The key invariant is cancelled implies count=0 and busy=0. Empty-FIFO
no-bypass prevents starting a frame on its scrub edge; every new frame
loads its own timers/data. Physical timer values may differ while invalid,
but all public outputs/state remain equivalent. Asynchronous reset still
clears timing state directly. Configuration/producer ownership, immediate
pin release, backpressure, deadlines and drain semantics are unchanged.
One cancellation state bit is added; no new memory or program word is used.

Verification on the exact repaired RTL passes:

- 3,767,611 model/RTL edges plus 346,354 host-burst edges: 4,113,965 total.
  Reused vectors were accepted only after checking generator/model hashes.
  Disabled-core baseline comparison and deliberate mismatch detection pass.
- Full Questa pin regression passes all legacy protocols, 383 legacy CRC16
  reply bytes and 1055 autonomous CRC16 bytes, including the 32-packet stream.
- 200,000 primitive cycles compare every public serializer output against
  frozen 3abbeca RTL, with randomized reset, enable, abort, configuration and
  legally bounded enqueue traffic. The cancellation invariant is checked.
- ASIC-top Verilator latch/multiple-driver checks pass. Two inherited
  SYNCASYNCNET notices remain; no reset-warning waiver was added.
- Infrastructure and diff checks pass separately from behavioral verification.

Full ignored logs are in runs/autonomous-tx-rtl-rogdsp_l,
runs/questa-engine-b7i3pjj_ and runs/primitive-equivalence. An initial
primitive attempt was blocked by the single-session Questa license while
the full regression was running. That blocked attempt is preserved in
runs/primitive-license-failure; the subsequent independent run passed.
Model/program/ISA and all production SDC/configuration files are unchanged.
The 45-word program has the same image and nineteen free words.

Reproduce the focused checks on the configured local tools:

```powershell
python -B -m experiments.autonomous_tx.run_rtl
python -B scripts/questa_engine.py --bin C:/intelFPGA/23.1std/questa_fse/win64
python -B -m experiments.autonomous_tx.run_cancel_equivalence
python -B scripts/workflow.py check
```

Run the Questa checks sequentially with the single-session local license.

The GDS setup remains enabled, 8x4, 20 ns, CMOS5L, with unchanged physical
constraints. All 31 fresh-artifact GL shards are retained. This branch is
not excluded from the push-triggered GDS workflow. The physical-input guard
rejects reuse of the older netlist because the serializer RTL changed.
No clock relaxation, multicycle exception or false path was introduced.
The next official routed run must establish setup/hold closure, DRC/LVS,
fanout/slew/antenna checks, precheck and all GL results. This is a verified
repair candidate, not a claim of measured routed timing improvement.

Push only the isolated branch from any PowerShell window:

```powershell
git -C "C:\Users\Lester\.codex\worktrees\autonomous-tx-timing\protocol-emulator-asic" push https://github.com/Davis-Lester/Protocol-Emulator-ASIC.git codex/autonomous-tx-timing
```

No push, GDS, Vivado or KV260 execution was performed. KV260 remains on hold.
AI assistance analyzed the failing report, restructured cancellation,
performed verification and documented this handoff. Older physical results
remain associated with their original source identity.
