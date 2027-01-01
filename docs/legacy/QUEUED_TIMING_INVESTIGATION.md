# Queued shared-control timing investigation

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Latest status: the planned200um/100um pilot has now completed and REJECTS
100um (worse setup,+6.738% area). See QUEUED_WIRE_LENGTH_PAIR.md. Earlier
unexecuted-plan wording below is historical. No detailed routing or GDS ran.

Current status: routed-load analysis supports a placement/buffering study
before more RTL changes. A supported,not-yet-executed200um/100um post-GRT
repair comparison is specified in QUEUED_PLACEMENT_BUFFERING.md.
Actual composite control identity now passes. A subsequent
8x8 banked-read experiment also preserves behavior but gives only0.083255ns
ideal slow PC gain; rejected under the1ns screen. Latest path/measurement
review: QUEUED_BANKED_FETCH_REVIEW.md. The next
queue-local specialization has also been tested and rejected: all three
PC timing corners regress. See QUEUED_LOCAL_FAULT_REVIEW.md. A tested scalar
fault-presence candidate improves ideal slow PC slack by0.299496ns,below the
1ns useful-gain screen,and has been rejected/restored. See
QUEUED_CONTROL_COMPOSITE.md for the latest proof and measurements. Historical sections below retain
the earlier uncertainty; the final follow-up supersedes that state blocker.

Regression committed as5c09c64 on codex/reprogram-regression. This separate
codex/queued-admission-timing investigation starts from that exact commit;
its RTL remains byte-identical to queued2ec5b67. Local Codex owns this
read-only attribution work; server physical EDA ownership is unchanged.

The unchanged routed reference has -1.276192ns slow setup,+0.171760ns fast
hold and incomplete final DRC/LVS. Three expensive shared gates occur on
queue,PC-feedback and RX paths. Earlier split-write lost0.858520ns at matched
stage44; fetch-case lost5.685635ns at stage41; class predecode's0.356126ns
ideal PC-path gain failed its1ns screen. None is retried here.

New evidence: mapped Verilog cells can be reconciled to the saved Yosys JSON.
All19673 cell types and EVERY scalar port bit alias agree, establishing the
renaming correspondence rather than guessing from numbered gate names. The
three routed witness cells also match mapped types and pin-role sets; routed
buffers legitimately change some net names. Exact inputs/hashes,script and
support sets remain ignored in runs/control-cone-attribution/.

The _23928_ output's structural fan-in is broad: instruction memory/fetch,
RX ownership/errors,configuration/ownership,host command validation,queue and
UART readiness,program load validity and fault state. This is not evidence
that one queue FIFO write mux alone dominates it. Structural support is not
proof that every leaf is essential. The script's DFS depth is traversal-only,
not longest logic depth or timing. No new delay/slack numbers were generated.

One possible investigation is separating fault-presence/admission from the
8-bit prioritized diagnostic fault code. It is NOT yet an accepted timing
hypothesis: shared ABC logic may already perform this reduction, and the
identified gate is not proved equivalent to exec_fault or execute. Blindly
bypassing generic guards could change abort,background SPI or illegal-word
behavior. No production or temporary candidate RTL was changed to chase it.

Next gate before implementation: prove the selected mapped control function
against an explicit RTL predicate across all relevant state/opcode cases,
including feature-off and unknown-word behavior. Only a genuinely distinct
proven cone reduction merits cycle/model/lifecycle regression and matched
pinned-tool/CMOS5L logic mapping + STA. Require at least1ns improvement on the
shared PC-control path, no material worst-path regression and bounded area
before considering a physical checkpoint. This is a screening gate, not
physical closure; GDS eligibility still requires fresh extracted corner
closure and complete signoff, with20ns/8x4/pins/reset/abort unchanged.

No new improvement is verified and no timing fix is accepted. The honest
result is a stronger attribution prerequisite, not a promise that a scalar
fault wire closes timing. No synthesis,placement,routing,GDS or board work
was run. Limited detailed-reroute remains unsupported and closed. Qualified
main stays fallback. No refs/publication/CI/KV260 change. AI-assisted source
and mapped-connectivity analysis is documented here.

## Follow-up: bounded predicate-equivalence attempt

Local Codex executed formal-only cone lowering/SAT with pinned Yosys0.71 and
CMOS5L functional models. runs/control-predicate-proof/ preserves the miter,
state-map,result,full counterexamples and verified hashes. No timing mapping,
STA,physical or board execution. Server physical EDA ownership unchanged.

The naive name-cutpoint proof was rejected because synthesis FSM recoding
changes state encoding. Recorded one-hot tables were incorporated and a
non-register isa_version alias equation preserved. Three unnamed/complemented
state hypotheses and reachable encoding correspondence remain unproved.
All24 provisional predicate/complement SAT probes found counterexamples;
none is an accepted equivalence proof or proof of original RTL mismatch.
Two-state SAT also does not cover unknown-word four-state behavior.

No evidence-backed rewrite or timing gain is established, so no candidate
RTL or matched timing experiment was admitted. The prerequisite is now
specific: establish sequential recoding/complement-state correspondence (or
preserve common pre-recoding cutpoints), then prove the actual predicate
nonvacuously with a rejecting mutation control. Do not bypass safety guards
on this evidence. GDS and KV260 stay on hold; qualified main stays fallback.

## Follow-up: transformed-state correspondence proved, identity retry fails

Ignored runs/state-correspondence-proof/ holds exact scripts,paired cones,
reset tables,final solver logs,command ledger and28 verified artifact hashes.
Reference and mapped source remain queued2ec5b67; production RTL unchanged.
Local formal execution only; pinned Yosys0.71 and CMOS5L functional library.

Sixteen selected state relations pass reset-base and actual D/reset SAT
comparisons, under matched logical-state cutpoints and legal configuration
stages0/1/2. This covers the previously unproved complemented reset-state
bits,atx_width[3],selected recoded host/configuration FSM bits,and seven
complemented packet-timeout bits (3/4/5/7/8/9/11,the set bits of reset3000).
A separate SAT check proves configuration-stage legality is preserved from
legal current state; reset establishes stage0. A wrong reset-state inversion
is rejected with expected exit1,so the positive check is not vacuous.

This is compositional selected-state correspondence,NOT whole-chip sequential
equivalence or an X/Z proof. Ordinary named state bits remain matched common
cutpoints. The reference combinational isa_version alias is NOT a free state.
Full scopes and limitations are explicit in the ignored result/report.

Retrying12 proposed control identities and their complements with the
corrected mapping and legal-stage condition yields24 counterexamples,zero
accepted identities. The mapped gate is not shown to be any proposed single
predicate under that abstraction. This does not prove an RTL bug or exclude
a composite identity or additional reachable-state invariants. It does
remove the three old state hypotheses as the reason to defer that retry.

No fault-presence bypass or other RTL optimization is admitted on this
result. The user's conditional gate for testing a fix did not pass. No
cycle-change or timing gain is claimed,and no A/B timing mapping or GDS was
run. Future optimization needs the actual composite control equation (or
stronger sequential invariants),not another guessed identity. Reset/abort,
20ns,8x4,pins and main fallback remain unchanged. KV260 remains on hold.
