# Timing review and banked-read experiment

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Outcome: behavior preserved and measured,but no useful timing fix accepted.
A distinct8x8 instruction-read decomposition improves ideal slow PC slack by
0.083255ns,below the predefined1ns screen. Candidate retained only in ignored
runs/banked-fetch/candidate_core.v; production core restored byte-for-byte.

## Why the preceding changes did not solve timing

The mapped worst witnesses remain PC[0] -> instruction fetch/control -> pending
queue register,not isolated diagnostic-code logic. Named destination witnesses
are pq[7][0] original,pq[6][0] scalar-presence,pq[1][6] queue-local. The first
buffer-only prefix after PC Q contributes0.738005/0.546563/0.847608ns in those
respective ideal witnesses. Scalar presence helps a little; queue-local
specialization still leaves the generic instruction path and changes global
mapping/fanout. A local source simplification is not a global critical-path
reduction. These are different endpoint witnesses,not causal attribution to
one isolated cell. Exact reports/netlist hashes in path-review.json.

Prior screens are deliberately distinguished:

| Experiment | Measurement stage | Slow-path change |
|---|---|---:|
| Host/engine queue-write split |matched global-route stage44 estimate|-0.858520ns|
|64-entry fetch case |matched stage41 estimate|-5.685635ns|
|Stored2-bit class predecode |matched ideal PC group|+0.356126ns|
|Scalar fault presence |matched ideal PC group|+0.299496ns|
|Queue-local fault specialization |matched ideal PC group|-0.161074ns|

The latter three leave memory selection/fanout upstream and substantial
control downstream. The original extracted routed witness is PC[3],with
large buffer/cell-slew contributions; ideal PC[0] comparisons do NOT measure
that routed load. No ideal gain is subtracted from the-1.276192ns extracted
deficit. Earlier full-case/predecode alternatives are not retried here.

## One new evidence-backed candidate

Coarse8-bank selector,each bank8 words,using unchanged memory64x24,write path,
PC and pipeline. Low3 PC bits select within banks; high3 select a bank with
explicit X default. Unlike the rejected full64-entry case,this retains eight
small dynamic reads and a coarse8-way decode. No stored metadata,extra flops,
new opcode,pin,loader,reset,abort or instruction cycle changes.

Arbitrary1536-bit memory and all7-bit PC values pass the read-function SAT
lemma; wrong-bank mutation is rejected. Packed proof words correspond one to
one with original unpacked RAM entries. Actual-core Questa compares the real
word signal to the original memory[pc[5:0]] for11520 cases: unwritten values,
zeros,ones,overwrites,mixed X/Z data,every normal PC0..127 and every single X/Z
PC bit. Unknown upper bank index returns allX; unknown low index reads allX
inside selected bank; PC[6] remains ignored by memory read exactly as before.
This preserves four-state read semantics; no whole-chip sequential LEC claim.

Existing full model/RTL differential suite passes422442 cycles,all537 cancel
cases,modes/orders,H3/10,encoding/branch bounds,pressure,timeouts,ownership,
contention and frozen feature-off behavior. Expected-output mutation rejects.
53-word CRC/UART/SPI host-pin test and event-race test PASS. Maintained45/47
same-instance STOP/reload regression PASS with byte/CRC,timing,loopback,
overlap,drain,stale-output and negative trace controls. No historical15002-cycle
supplement or software182-test rerun is claimed in this experiment.

## Fresh matched measurements

Same ASIC wrapper/top,20ns,8x4,pins,source order,I/O/reset/load budgets,uncertainty
and derates. Normalized generated SDC and unchanged config/shared inputs checked.
Same proven int(pt) lowering. Pinned image d90af780...,LibreLane3.1.0rc1,
Yosys0.71,OpenSTA3.1.0,CMOS5L e73adb4045731ddec21634146d536380057f6a26.
All7 PC sources to all register-data endpoints measured freshly at3 corners.

| Metric |Original|Banked|Gain|
|---|---:|---:|---:|
|Slow PC setup(ns)|12.830376|12.913631|+0.083255|
|Typical PC setup(ns)|15.333973|15.412447|+0.078474|
|Fast PC setup(ns)|16.816282|16.865341|+0.049059|
|Mapped area(um2)|327134.3166|325568.4516|-0.4787%|
|Cells|19673|19710|+37|
|Sequential cells|2995|2995|0|

Banked worst witness remains pq[6][0]. Its initial buffer prefix is0.488531ns,
lower than original0.738005ns,but the entire path improves only0.083255ns:
changes elsewhere in the witness offset much of the prefix improvement.
These are different endpoints; no isolated causal gate claim. Overall ideal
slow setup is-7.599408ns vs-7.596420ns original,and ideal hold unchanged.
Neither overall ideal slack nor PC-group positive slack is physical closure.
Zero latch/unmapped/synthesis-check errors; seven flow lint notices retained.

Only stages01-12 through STAPrePNR ran. Generic80/80 caption is not layout.
No placement,routing,extraction,GDS or board work. The original extracted
-1.276192ns remains governing physical evidence. The meaningful-gain gate
fails; no physical follow-up is justified. Repeated small logic rewrites
without new load/placement evidence should not be treated as progress toward
closure. Unsupported limited detailed reroute remains closed.

## Evidence and reproducibility

- runs/banked-fetch/:candidate source,arbitrary-read SAT and wrong-bank test,
  actual-core four-state bench,commands/logs and full-regression driver.
- runs/banked-fetch-regression/:vectors,compiler/sim/event/53-word outputs,
  expected-output negative control,source identities and result.json.
- runs/questa-reprogram-4k2jcr1z/:maintained same-instance regression evidence.
- runs/banked-fetch-map/:exact staged sources/config,input hashes,launch argv,
 12-minute cap,stages01-12,mapped netlist/generated SDC/checks and full logs.
- runs/banked-fetch-cost/:six measured corner command/Tcl/log/result records,
  period/selection/finite-value guards and source/config/SDC matching scripts.
- runs/banked-fetch-review/:result.json,path-review.json,verified hashes.

All local only; no network/install,main,remote refs,publication,external CI,
server,ECE or KV260 action. PDK/tool volumes used read-only; libraries/generated
outputs not committed. Local Codex owns this isolated formal/RTL/mapping work;
server physical ownership and qualified main fallback unchanged. AI-assisted
path review,implementation,verification and measurement documented here.
