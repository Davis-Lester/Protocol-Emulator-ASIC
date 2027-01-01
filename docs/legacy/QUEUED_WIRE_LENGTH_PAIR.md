# Matched post-GRT repair:200um versus100um

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Decision: REJECT100um;retain200um reference. Both arms completed from identical
cloned pre-repair state,with only maximum wire length changed.100um improves
local driver load but worsens overall slow setup and adds6.738% area. No
promotion or detailed-route/GDS follow-up is warranted by this result.

## Matched experiment and stop boundary

Exact unchanged queue hardware source2ec5b6708d47329208803b32b72630b7b5c99056.
User authorized Local Codex to execute this bounded local checkpoint pilot;
server full-flow/signoff ownership remains unchanged. Original baseline and
PDK mounted read-only;two fresh ignored arm workspaces. Initial state is the
original41-openroad-repairdesignpostgrt/state_in.json with39-globalrouting ODB.
All10 common referenced views and33 staged inputs were verified before and
after. Actual resolved configs differ ONLY in
GRT_DESIGN_REPAIR_MAX_WIRE_LENGTH:200 versus100. Both final SDCs are byte-identical,
SHA25611e2f9db3f4a56f1197a4102f7941ccd69a12f91750242fc28e61f4ca61d2cca.
Clock20ns,8x4,pins,I/O/reset/load/derates unchanged. Existing40% slew,10% cap,
2.5ns setup and0.15ns hold repair margins,buffer removal/cloning unchanged.

Pinned image d90af780ed57005a767946aeb1f354a19c93097cfa09f31c09140146cf096701;
LibreLane3.1.0rc1,OpenROADlln-26.4.post5,OpenSTA3.1.0,Yosys0.71;
CMOS5L e73adb4045731ddec21634146d536380057f6a26. Version commands and3 corner
Liberty hashes are saved. Network disabled,no downloads/installs.

Both used the supported Classic --from OpenROAD.RepairDesignPostGRT --to
OpenROAD.ResizerTimingPostGRT,threads1,15min caps. Actual stages:
1.RepairDesignPostGRT,2.DiodesOnPorts,3.RepairAntennas,4.ResizerTimingPostGRT.
Only global routing and legalization occurred. No DetailedRouting,RCX,
streamout,DRC/LVS,GDS or KV260/ECE/board action. Neither arm hit its cap.
Generic80/80 progress text is not evidence of later stages.

## Fresh timing,hold and area

Fresh analysis reads each final saved ODB/SDC,requires saved global routes,
re-estimates parasitics with pinned set_rc.tcl,propagates clocks,and checks
period20ns. No inherited state/final timing metric used. All7 PC launches
into queue64,PC-feedback7 and RX8 endpoints selected and counted;global worst
paths and electrical/annotation/placement checked separately at3 corners.

| Global-route estimate |200um|100um|
|---|---:|---:|
|Slow setup WNS(ns)|+3.424878|+2.461512|
|Typical setup WNS(ns)|+9.540461|+8.971616|
|Fast setup WNS(ns)|+12.654895|+12.669773|
|Slow hold WNS(ns)|+0.779107|+0.725299|
|Typical hold WNS(ns)|+0.393072|+0.361427|
|Fast hold WNS(ns)|+0.171539|+0.154750|
|Cell area(um2)|496474.27|529926.36|
|Cells|33357|37958|
|Sequential cells|2995|2995|
|Timing-repair buffers(flow classification)|14935|19542|

Control reproduces prior reviewed stage44 slow WNS+3.424878 exactly.
100um loses0.963366ns slow setup and adds6.73793% area. Fast global setup
improves0.014878ns because the worst path changes,but all targeted PC/queue/RX
groups worsen;do not cherry-pick that number. Slow group results:

|PC-source endpoint group|200um|100um|
|---|---:|---:|
|Queue|3.424878|2.461512|
|PC feedback|3.647026|2.618251|
|RX|3.863960|2.918528|

TNS0 at all3 corners in both arms. Fast hold passes the0.15ns screen but has
only0.004750ns headroom in100um. Predeclared>=0.5ns gain,setup nonregression
and<=1% area-growth gates FAIL. Electrical/placement/congestion/equivalence
checks pass. Positive estimated slack does NOT establish routed closure:
unchanged original extracted WNS remains-1.276192ns,no new extraction.

## Did buffering actually change?

Yes. The composite driver _23928_ stays a21oi1 at(890.4,506.52)um. Connectivity
shows the critical link changes from one buf1 to three buf1 stages;first
receiver pin separation falls185.294um ->93.134um. Track by connectivity:
wire15632 now serves a different net in100um,so its name alone is misleading.
Original sinks _29905_/B and _24159_/A2 remain downstream of the new chain.

Fresh slow through-gate report:

|_23928_/Y quantity|200um|100um|
|---|---:|---:|
|Estimated load(pF)|0.042034|0.011606|
|Output slew(ns)|0.573010|0.186697|
|Cell delay(ns)|0.611291|0.195643|
|Worst through-gate setup slack(ns)|3.424878|2.577760|

Local cell delay improves0.415648ns,but the full through path worsens0.847118ns;
extra upstream/downstream buffering and path selection matter. This is strong
confirmation that local load can be improved,NOT that globally forcing more
buffers fixes timing. Final GRT wirelength increases1914631 ->2021788um.
The100um policy is too blunt for this design;no further knob sweep admitted.

## Logical equivalence and integrity

Both repaired netlists match the common checkpoint in a formal two-state
next-state/output proof. All2995 register instance/master identities match.
Their Q values are paired arbitrary inputs;the miter compares every register
D,CLK and async RESET_B function,plus all24 top output bits. Both SAT -verify
runs succeed. Identical flop/reset cell types plus equal next-state/clock/reset
functions establish the Boolean state-machine correspondence. This is not
SDF/gate-delay or exhaustive four-state X/Z equivalence. A deliberate repaired
register-D inversion is rejected with exit1 and a parsed proof failure.
Both arms are therefore equivalent transitively through the common reference,
without assuming unchanged counts imply equivalence.

Final fresh annotations are the SAME25 known unannotated drivers (unused
ui_in[3:7] and20 disconnected clkload outputs),zero partial. All6 electrical
violation sections empty;check_placement commands complete with no errors.
Final GRT overflow0/0/0 both arms;demand rises193048 ->199469,not new overflow.
Intermediate missing-route warnings during repair and the resizer's warning
that these short wire caps are below its delay-optimal length remain in full
logs. They were not ignored:final fresh routes/annotations were checked.
No detailed-route DRC or antenna signoff is claimed from GRT checks.

The first read-only STA attempt lacked an internal _PNR_EXCLUDED_CELLS helper
variable. It failed before measurement. Archived under
sta-200-initial-helper-error. Supplying the same empty optimization-only
helper value for both read-only analyses resolved it;no optimization runs in
those analyses and no clock/path/I/O timing exception changed. Successful
measurements and failed attempt are recorded separately.

## Reproduction/evidence

Ignored runs/repair-wirelength-pair/ contains prepare.py,run.py,commands.json,
inputs.json,per-arm launch/flow logs and full views. commands.json records exact
container argv,exits and times. Original inputs are not overwritten.
measure.py ARM reruns fresh read-only three-corner STA;build_equiv.py ARM
builds the matched-register miter;equiv-ARM/command.json gives the exact solver
invocation. Existing result directories intentionally prevent silent overwrite.
For deliberate re-analysis,archive their output directory first. Target-gate
Tcl/commands and read-only ODB geometry scripts are retained separately.
result.json captures gates;SHA256SUMS.json binds reviewed sources/views/logs.

Reviewed documentation only is committed. RTL,production constraints,qualified
main,remote refs,CI and FPGA remain untouched.100um is NOT promoted. User-
authorized local pilot execution/AI assistance documented;server signoff
ownership unchanged. Stop remains before detailed routing/GDS as requested.
