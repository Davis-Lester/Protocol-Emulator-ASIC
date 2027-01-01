# Queue-local fault specialization: measured rejection

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

One isolated experiment based on unchanged queued2ec5b67 and the proved
composite _23928_/Y predicate. Local Codex owns formal/RTL/mapping execution;
server physical EDA ownership unchanged. No placement,routing,GDS or KV260.

## Evidence-linked hypothesis and implementation

For a recognized queued word, every term of the proved ten-term fault tail
is false. The only possible faults are PC range,q_bad and queued-branch target
range. SAT proves this implication in the actual core for arbitrary state,
and proves the corresponding specialized control_fault equals exec_fault!=0.
A deliberately omitted q_bad guard fails. This is not bypassing illegal
encodings or ownership; q_bad remains required,including its ownership checks.

Candidate uses procedural if(q_instruction): PC range,then q_bad,then branch
range. All nonqueue words retain the original priority decoder for control;
the8-bit diagnostic decoder is unchanged for every instruction. No registers,
ISA,loader,pin,cycle,timeout,reset or asynchronous abort changes. An unknown
q_instruction follows the generic path; unknown guards inside the known
queue class retain the original procedural-if behavior.

Actual-core SAT equality and tail-exclusion lemma pass.65536 Questa probes
cover queued encodings,invalid PC/word counts,ownership,unknown arguments,
X/Z fields and unknown opcode/class selection. This is tested four-state
coverage,not exhaustive four-state formal equivalence. Existing model/RTL
regression passes422442 compared cycles,including all537 cancellation cases,
all SPI modes/orders,H3/10,encoding/branch limits,pressure,timeout,contention,
ownership and frozen feature-off behavior. Expected-output mutation rejects.
53-word top-level CRC/SPI/UART pin test and event-race test pass. Maintained
45/47-word same-instance STOP/reload regression passes all pin/lifecycle and
mutation checks. Historical15002-cycle supplement was not rerun or counted.

An initial scratch extraction script had a Python brace typo and was fixed
before any accepted SAT run. Positive-final and negative logs are explicitly
parsed; a process exit is not used as a proof by itself.

## Fresh matched pre-layout measurements

Same actual ASIC top/wrapper,8x4,pins,source order,official20ns,I/O/reset/load,
uncertainty/derates,normalized generated SDC. Pinned image d90af780...,Yosys0.71,
LibreLane3.1.0rc1,OpenSTA3.1.0,CMOS5L e73adb4045731ddec21634146d536380057f6a26.
Both arms select all7 PC-Q launch pins to all register data pins; all three
corners measured freshly with finite slack/TNS and completion markers.

| Metric | Original | Queue-local candidate | Gain |
|---|---:|---:|---:|
| Slow PC setup slack(ns) |12.830376|12.669302|-0.161074|
| Typical PC setup slack(ns) |15.333973|15.248976|-0.084997|
| Fast PC setup slack(ns) |16.816282|16.757633|-0.058649|
| Mapped area(um2) |327134.3166|325417.9320|-0.5247%|
| Cell count |19673|19993|+320|
| Sequential cells |2995|2995|0|

The specialization regresses worst PC timing at every corner. Overall ideal
slow slack also regresses from-7.596420ns to-7.696764ns. Ideal hold unchanged.
Zero inferred latches,unmapped cells and synthesis check errors; seven flow
lint notices remain in retained logs. Slightly smaller area does not justify
a timing regression. No claim that the queue instruction's own conditional
path cannot be faster; the measured global PC endpoint group is what matters.
No gate-by-gate causal attribution or Fmax claim is made from these numbers.

Decision: REJECT. It fails the predefined>=1ns useful gain screen and worsens
timing. Candidate source retained only at
runs/queue-local-fault/candidate_core.v; production core restored byte-for-byte.
Only official stages01-12 through STAPrePNR executed. Generic80/80 caption is
not evidence of layout. These ideal clock/wire estimates are NOT routed
extraction; old queued-1.276192ns physical deficit remains unchanged. No GDS
is warranted by this result; main fallback remains untouched.

## Evidence

- runs/queue-local-fault/:candidate source,proof extraction and SAT logs,
  bad-word mutation,four-state bench/commands and full-regression driver.
- runs/queue-local-regression/:full vectors,source/command/result identities,
  compile/simulation/event/53-word logs and expected-output negative control.
- runs/questa-reprogram-5y5idbls/:maintained no-reset lifecycle pin evidence.
- runs/queue-local-map/:source hashes,exact launch command,12-minute cap,
  stages01-12,mapped netlist,generated constraints and full warnings.
- runs/queue-local-cost/:six fresh corner command/Tcl/log/result records,
  scripts retaining period guard,source/config/SDC matching checks.
- runs/queue-local-review/:result.json and verified SHA256SUMS.json bind review.

Replay requires the retained local pinned Docker image/PDK volume and native
Questa/Verilator tools; no network,install or library download was performed.
No main,remote-ref,publication,CI,server or board change. Reviewed summary only is
committed; generated outputs and PDK libraries stay untracked. AI-assisted
hypothesis,implementation,verification and measurement documented here.
