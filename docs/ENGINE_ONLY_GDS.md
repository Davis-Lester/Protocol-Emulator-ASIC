# Isolated engine-only GDS handoff

Branch codex/engine-only-gds starts at verified engine-only checkpoint
2a2ce8a. Local Codex owns preparation, local checks and review. The user will
push/start the official run; server physical EDA ownership is unchanged.
No remote publication, GDS, P&R, mapped GL, Vivado or KV260 run was launched.
KV260 remains on hold.

## Candidate and setup correction

Production RTL and its five-file source profile are unchanged from the
verified engine-only implementation: protocol_emulator, protocol_spi,
protocol_core, autonomous_tx and timed_rx. All programmable ISA features,
64-word program memory, byte/count operations and autonomous RX/TX remain.
USB/RMII stay as references and are not instantiated. Former mode straps
remain ignored; uo[7:5] remain zero. No cycle behavior or board mode changed.

The engine retains the 8x4 allocation and 20 ns clock target. Explicit engine
I/O budgets remain max 2 ns/min 0 ns, with official fallback SDC first, then
the engine rules in both PNR/signoff. No clock relaxation, new false path or
multicycle exception was added. Existing physical repair/antenna settings
and signoff violation limits are retained.

Preparation found a powered-netlist integration issue: OpenSTA's all_outputs
includes VPWR/VGND inouts, so the old 24-port count guard rejected a 26-port
powered design. engine_io.sdc now selects uo_out*, uio_out* and uio_oe*
explicitly, excluding power supplies while retaining all 24 signal outputs.
A mapped candidate with added supply inouts reproduces the issue and loads
the corrected SDC successfully. The report is inspected for Error lines,
rather than relying on OpenSTA's exit code. Updated guards reject the old
all_outputs approach and still check valid/missing-clock/wrong-period/
missing-input/missing-output cases. No timing limit on a real signal was
removed. Actual routed behavior remains to be established.

## Verified local evidence

The earlier model/reference evidence remains applicable to the unchanged
RTL: 4,113,965 model/RTL edges, disabled-core comparison and deliberate
mismatch control, plus 3,995,056 frozen full-top pin comparison cycles with
ignored UI inputs toggling, all retained protocols and independent checks
of 383 legacy /1055 autonomous CRC16 reply bytes. The prior raw evidence
hashes were verified, and all design/model/test sources match after normal
CRLF/LF checkout conversion. They were not needlessly simulated again.
The two deliberate changes are constraint output selection and its guard.

All 25 retained GL-interface shard selections were freshly compiled and run
against behavioral RTL with GL_TEST's unparameterized top. Every shard
passes with zero compile/simulation errors or warnings. This is verification
of the gate-test harness, not a mapped gate-level pass. Retained IDs are
0..10, 20..25 and 30..37; dedicated USB/RMII IDs 11..16 remain excluded.

All 137 software/reference tests pass. ASIC-top Verilator latch/multiple-
driver checks are clean, workflow lint passes, and all five constraint
negative/positive guards pass. The actual old full-chip tt_submission
artifact is rejected by the physical-input identity guard. Current source
manifests and clock/constraint references are checked. Infrastructure/diff
checks are recorded separately from design verification.

ENGINE_ONLY_GDS_SETUP_RESULTS.json binds final source and raw local evidence
hashes. Full output remains in ignored runs/. Prior behavioral evidence is
in the separate engine-only worktree; its original reviewed report and raw
result/log hashes are explicitly bound. Tool versions/commands are present
in those reports and fresh shard manifests. No library/netlist is committed.

## Official-flow and artifact contract

The new branch is eligible for gds.yaml's push path; the study branch
codex/engine-only remains excluded. The official action stays
TinyTapeout/tt-gds-action@ttihp27a with ihp-sg13cmos5l. Its inspected metadata
currently selects LibreLane 3.1.0rc1 and IHP revision
e73adb4045731ddec21634146d536380057f6a26, matching the strict GL artifact guard.
The inspected files/URLs are preserved with the setup evidence. Mutable
upstream references mean actual resolved versions must be read in the new
run; the local probe is not a completed tool/PDK qualification.

The GL call receives the same fresh GDS run ID. Manual GL retries require
an explicit source run ID; there is no fallback to the old full-chip netlist.
Physical source changes force rejection of old artifacts. Four parallel GL
workers and existing per-shard bounds are retained. The antenna metric gate
runs before dependent GL/precheck jobs, requiring all final counts present
and zero. Fanout is checked at all three corners. RTL/software CI also runs
on the push. The FPGA push workflow remains disabled for this branch.

The prior synthesis comparison reduced area from 498854.3490 to
235849.8114 um2 (52.7217%) and register bits from 5770 to 2652. Its ideal-clock
setup slacks were -28.9330 /-4.8791 ns; both miss 20 ns in an unbuffered local
mapping. These are headroom evidence, not routed closure or a frequency claim.
The full-chip GDS pass does not physically qualify the new engine-only top.

## Push and acceptance

An explicit URL is used because the linked repository has no origin remote:

```powershell
git -C "C:\Users\Lester\.codex\worktrees\engine-only-gds\protocol-emulator-asic" push https://github.com/Davis-Lester/Protocol-Emulator-ASIC.git codex/engine-only-gds
```

Review the new run's exact source/PDK/tool identity and resolved engine SDC,
all-corner setup/hold at 20 ns, zero applicable antenna/slew/capacitance/fanout
violations, DRC/LVS, precheck and all 25 GL shards. Record placed/routed area,
utilization, repair/clock overhead and congestion to compare headroom with
the reviewed full-chip result. Preserve GDS_logs, tt_submission, precheck,
GL shard artifacts and full workflow logs. Successful process exit alone
is insufficient. No current physical pass, merge or board result is claimed.
AI assistance prepared/checked this setup, identified the supply-port issue,
corrected its scope and documented the concrete handoff.
