# Proven composite control and rejected timing experiment

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Decision: actual composite identity proved; a cycle-preserving timing candidate
was tested and measured, but rejected for physical follow-up. Production RTL
has been restored byte-for-byte to the branch baseline; candidate source is
retained only in ignored runs/fault-presence-check/candidate_core.v.

## Identity

For the exact mapped _23928_/Y from queued2ec5b67, the proved RTL expression is:

```verilog
!((byte_op && byte_kind==3 && byte_remaining==0)
 || (byte_op && byte_kind==14 && !byte_return_valid)
 || (get_timed && (!timed_rx_flags[5] || !timed_rx_flags[2]))
 || ((receive_or || discard_rx) && (!timed_rx_flags[5] || !timed_rx_flags[2]))
 || (get_timed && timed_rx_flags[3])
 || (get_timed && !timed_rx_valid && timed_last)
 || (opcode == 4 && !pin_match && last_check)
 || (opcode == 11 && !rx_space && last_check)
 || (serial_transfer && !serial_active && serial_wait && serial_deadline && !serial_tx_blocked)
 || (opcode==15 && value[0]))
```

This is a shared odd-code fault-tail subexpression, NOT the complete execution
permit or diagnostic fault byte. Independent implication probes identified its
terms; SAT then proved the FULL identity, including reverse implication.
Omitting the byte-count-underflow term fails with exit1. Both mapped0 and
mapped1 have satisfying legal-state witnesses, avoiding a vacuous proof.
Scope: two-state combinational identity with the prior proved selected state
recoding/complement correspondence and legal configuration stages. Other
named states are paired cutpoints; this is not whole-chip sequential LEC or
an X/Z proof. Original raw-state speculation is superseded by this proof.

## Candidate and behavior

Candidate computes a separate scalar fault_present using independent if guards
for all nonzero diagnostic branches, then TRAP's value!=0 if none already
fired. It retains the prioritized8-bit exec_fault for the diagnostic code.
Unknown guards retain original procedural-if semantics. Execute,abort and
clear predicates use the equivalent scalar; no registers,pins,clock cycles,
ISA,loader,ownership,timeout,STOP/reset or asynchronous deselection change.

Actual-core arbitrary-state SAT proves scalar == (exec_fault!=0). An abstract
Questa guard checker passes50784 mixed X/Z/known guard and TRAP-value cases;
this is tested four-state coverage, not exhaustive23-guard enumeration.
The existing real model/RTL suite passes422442 compared cycles, all537
cancellation cases,all SPI modes/orders,H3/10,encoding/branch bounds,pressure,
timeouts,ownership,contention and frozen feature-off behavior. Expected-output
mutation is rejected.53-word host-SPI/UART/SPI peer and event-race tests pass.
The maintained45/47 same-instance STOP/reload pin regression also passes,
including trace mutations,correct CRC replies,loopback and actual overlap.
No claim that the separate15002-cycle historical supplement was rerun.

Initial scratch runner import failed before regression execution; adding the
worktree root to its Python import path resolved it. No RTL workaround was
introduced. All accepted commands/source/log hashes are preserved separately.

## Matched measurement

Pinned image d90af780ed57005a767946aeb1f354a19c93097cfa09f31c09140146cf096701,
LibreLane3.1.0rc1,Yosys0.71,OpenSTA3.1.0,CMOS5L revision
e73adb4045731ddec21634146d536380057f6a26. Same actual ASIC wrapper,source order,
20ns,8x4,pins,I/O/reset budgets,6fF loads,uncertainty and derates. Exact unchanged
config/shared inputs and normalized resolved SDC verified. Existing proven
int(pt) lowering is identical in baseline/candidate. Fresh three-corner ideal
STA measures ALL7 PC launch pins to ALL register-data endpoints in each arm.

| Metric | Original | Candidate | Change |
|---|---:|---:|---:|
| Slow PC setup slack(ns) |12.830376|13.129872|+0.299496|
| Typical PC setup slack(ns) |15.333973|15.534607|+0.200634|
| Fast PC setup slack(ns) |16.816282|16.963636|+0.147354|
| Mapped cell area(um2) |327134.3166|328551.2118|+0.4331%|
| Cells |19673|19760|+87|
| Sequential cells |2995|2995|0|

Zero inferred latches,unmapped cells or synthesis check errors. Seven flow lint
notices remain in full logs; no claim all warnings removed. Corner measurements
exit0 with parsed completion markers,finite slack/TNS and matching constraints.
Candidate overall ideal slow setup remains-7.200406ns vs original-7.596420ns;
these unbuffered pre-placement numbers MUST NOT replace extracted timing.
Ideal hold unchanged across corners. No Fmax or physical closure claim.

Only numbered flow stages01-12 exist, ending at STAPrePNR. The generic80/80
progress caption is NOT evidence of routing/GDS. No placement,route,repair,
streamout,DRC/LVS,GDS or KV260 was run. Source commit/tool/PDK identity,source
hashes,commands/exits and parsed outcomes are in the preserved folders.

The predefined useful-gain screen was >=1ns slow PC-path improvement.0.299496ns
fails it despite small area growth and successful behavior checks. Therefore
no physical A/B is justified and this candidate is not promoted. Existing
queued extracted setup-1.276192ns remains unchanged; qualified main fallback
is untouched. A small ideal gain is not a verified fix for the routed deficit.

## Evidence/reproduction

- runs/composite-control-proof/: guarded reference/cones,implication search,
  identity/negative/witness scripts and full SAT logs.
- runs/fault-presence-check/:actual candidate source,formal scalar check,
  four-state test/commands and temporary comprehensive-regression driver.
- runs/fault-presence-regression/:model vectors,compile/sim/event/53-word
  logs,negative control and result.json.
- runs/questa-reprogram-m_i6_dlu/:maintained lifecycle regression report.
- runs/fault-presence-map/:exact staged source/config manifests,launch command,
 12-minute cap,console/logs,mapped netlist and official generated constraints.
- runs/fault-presence-cost/:measure.py and six per-corner command/Tcl/STA/result
  records;commands.json replays the exact fresh measurements.
- This folder's result.json and SHA256SUMS.json bind reviewed artifacts.

Raw libraries and generated outputs are not committed. Local Codex owns this
isolated implementation/formal/mapping experiment by user authorization;
server physical EDA ownership remains unchanged. No publication/ref/main/CI
or external server/board action. AI contributions documented. Final repository
changes are reviewed evidence/handoff only; rejected candidate remains ignored.
