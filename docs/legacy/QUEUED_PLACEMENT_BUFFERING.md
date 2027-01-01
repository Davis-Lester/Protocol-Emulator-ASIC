# Placement and buffering assessment: supported next experiment

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Latest status: the planned200um/100um pilot has now completed and REJECTS
100um (worse setup,+6.738% area). See QUEUED_WIRE_LENGTH_PAIR.md. Earlier
unexecuted-plan wording below is historical. No detailed routing or GDS ran.

Conclusion: routed evidence strongly supports wire loading,buffer placement
and buffer topology as MATERIAL contributors. It does not prove that placement
alone is the cause or that a single repair closes50MHz. Pause speculative RTL
rewrites. This turn analyzes existing evidence and installed flow implementation;
no new STA,repair,placement,routing,GDS,RTL edit or KV260 run was performed.

## Routed evidence,not ideal estimates

Exact queued2ec5b67 routed witness: slow WNS-1.276192ns,TNS-84.909180ns;fast hold
+0.171760ns. All95 listed failing paths sharePC[3],covering queue,PC feedback
and RX destinations. These are report-listed paths,not an exhaustive endpoint
census. Representative summed clock-to-Q/combinational cell arcs are20.590547ns
(queue),20.419701ns(PC),20.234712ns(RX witness). Buffers contribute12.813359,
12.673831,11.615839ns respectively:62.23%,62.07%,57.41%. These are NOT slack
fractions and exclude capture/setup/uncertainty contributions.

At proved composite gate _23928_/Y,reported output load0.071537pF and slew
0.955539ns accompany0.997664ns cell delay; downstream buf1 adds0.516449ns.
SPEF _13951_ has exactly one driver(_23928_/Y),one receiver(wire15632/A),
0.0692469pF wire/coupling capacitance and504.3752ohm source-sink resistor-path
sum. Wire/coupling is96.80% of reported load. Ground entry sum0.042656045pF,
coupling entry sum0.026590822pF. These sum to D_NET within rounding.

Slow-library buf1 A average cap0.00211528pF,max rise range0.00228989pF.
SPEF cap plus that edge-specific range maximum matches reported0.071537pF
within report rounding. Thus the load is not explained by a large number of
receiving pins. Signal pin Manhattan separation185.294um is already verified
from the saved routed ODB. Resistance-path sum is NOT wire length or Elmore
delay. Actual path detour/layer-length decomposition was not newly measured.

Small explicit net-delay increments (~0.15ns across a witness) do NOT clear
routing of responsibility: wire capacitance degrades cell slew/delay and
requires buffering. Conversely,buffer delay is not purely removable routing
penalty; intrinsic library delay and required fanout distribution also matter.
Do not claim the1.514ns two-cell sum is wholly recoverable.

The mapped ideal studies only moved the PC-to-queue witnesses: scalar presence
+0.299496ns,queue-local specialization-0.161074ns,banked read+0.083255ns. Their
worst source isPC[0],unlike routedPC[3]. They demonstrate small/fickle mapped
logic gains; they do not measure the dominant routed load. No ideal result is
subtracted from the extracted deficit. Original router/antenna were clean,
but final full DRC/LVS is incomplete; qualification is not established.

## What the supported flow already does

Pinned image d90af780ed57005a767946aeb1f354a19c93097cfa09f31c09140146cf096701;
LibreLane3.1.0rc1/OpenROADlln-26.4.post5;CMOS5L revision
 e73adb4045731ddec21634146d536380057f6a26. Installed Python/Tcl source inspected
read-only and hashed. Baseline ALREADY enables post-GRT repair and timing:

- GRT_DESIGN_REPAIR_MAX_WIRE_LENGTH=200um
- MAX_SLEW_PCT=40,MAX_CAP_PCT=10
- GRT_RESIZER_SETUP_SLACK_MARGIN=2.5ns,HOLD_SLACK_MARGIN=0.15ns
- setup gate cloning,buffering and buffer removal enabled.

Simply enabling repair or increasing a default margin is not new evidence.
repair_design_postgrt.tcl explicitly invokes repair_design -max_wire_length,
-slew_margin and -cap_margin,then supported detailed legalization/global routing.
It currently always runs initial GRT even though its RUN_GRT option exists;
do not assume setting that option false restricts routing. Post-timing buffer
removal stays enabled in both arms; inspect whether inserted buffers survive.

## One supported next experiment,not executed

Replay the SAME original pre-repair checkpoint into two disposable workspaces:
control200um versus test100um max wire length; change NOTHING else.100um is
below the185um source-receiver separation and can test splitting/distributing
the wire load instead of another RTL rewrite. This is a global flow experiment,
not a guaranteed local two-net ECO. No matching earlier200->100 comparison on
this queued baseline was found in the reviewed notes/configs.

Common input is original41-openroad-repairdesignpostgrt/state_in.json,using
39-openroad-globalrouting ODB and the recorded post-CTS SDC. All10 referenced
views were resolved and SHA-verified locally. Preserve original baseline
read-only. Stage exact source/config/assets in each new arm and preserve or
rewrite /out references in the scratch initial-state JSON ONLY. Mount original
baseline root at /out:ro,new workspace /work:rw,pinned PDK /pdk:ro;network none.

Supported container entry point (run separately for LENGTH200 and100):

```sh
timeout -k 20s 15m librelane --manual-pdk   --pdk-root /pdk/ciel/ihp-sg13/versions/e73adb4045731ddec21634146d536380057f6a26   --pdk ihp-sg13cmos5l --flow Classic --jobs 1   --with-initial-state /work/initial-state.json   --from OpenROAD.RepairDesignPostGRT   --to OpenROAD.ResizerTimingPostGRT   --override-config GRT_DESIGN_REPAIR_MAX_WIRE_LENGTH=LENGTH   --run-tag REPAIR_LENGTH /work/design/enabled/config.json
```

This is a command PLAN,not a ready executed bundle or observed success. Exact
prospective argv/mount contract is in ignored planned-commands.json. Staging,
path/config equality and tool/PDK identity must pass before launching. Require
no competing run,>=8GB free,threads1 and identical seed/config/resource limits.
Each arm has15min cap; timeout or missing output is failure,not partial PASS.

Stop after post-GRT timing repair,BEFORE detailed routing,RCX or GDS. Save
before/after repair and timing-repair ODB/netlist/SDC/global routes,logs,area,
buffer/resizing counts and placement/congestion/electrical checks. Recompute
fresh per-corner parasitics/STA from each saved global-route checkpoint; do
not accept inherited initial-state/final metrics. Use the existing reviewed
stage44 STA measurement approach with pinned set_rc.tcl. Compare all7 PC
sources into queue,PC-feedback and RX endpoint groups,not only one renamed
net or cloned gate. Check original shared-net load/slew/topology where it
remains identifiable; identify clones by connectivity/logic,not name guesses.

Fail-fast screen: valid common baseline,unchanged20ns/8x4/pins/I/O/reset/load/
derates;no new unmapped/unannotated surprises,unchanged logical state;verify
mapped netlist equivalence modulo buffers/resizing (do not assume it). Require
>=0.5ns slow shared-group estimate gain,no worse worst setup in other groups,
fast hold>=0.15ns,area growth<=1%,and no new electrical/placement/congestion
violations. Inspect whether the proposed buffer/load change actually occurs.
A prettier WNS with a different unrelated violation is not success.

Even passing this screen is NOT extracted closure. Original global-route
estimate+3.424878ns became routed-1.276192ns,so global estimates alone are
insufficient. A later separately authorized normal detailed-route/extraction
comparison ending at STAPostPNR (still before GDS) would be required to test
actual routed gain. No such run is launched or promised here. Full applicable
DRC/LVS,all-corner timing and GL remain release gates.

## Closed paths and evidence

The earlier fixture did NOT establish a net-restricted detailed reroute;
set_nets_to_route restricts GRT,not TritonRoute. Do not revive the unsupported
local ECO or imply untouched detailed routes stay fixed. The proposed paired
checkpoint replay deliberately uses supported full GRT/legalization on clones.

Raw evidence: runs/placement-buffering-review/{result.json,net-rc.json,
critical-net.spef.txt,checkpoint-verified.json,plan.json,planned-commands.json}.
Existing routed max/hold reports and geometry live in the original private
worktree's queued-enabled-routed-20261220-a and queued-load-eco-dec20-e runs.
No generated views or libraries committed. Reviewed summary/AI-assisted
analysis only;Local Codex review ownership,server physical ownership unchanged.
Qualified main,RTL,constraints,remote refs,CI,ECE/KV260 and board untouched.
