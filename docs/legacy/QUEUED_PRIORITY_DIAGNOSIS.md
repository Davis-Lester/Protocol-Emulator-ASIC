# Why the priority trial did not establish a detour remedy

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Recommendation: one matched, explicitly 10% priority experiment comparing
unseeded routing with fresh placement-RC-seeded routing. Seed timing before
global_route; refresh global-route RC after it. No such routing trial ran in
this review. Production and candidate hardware remain unchanged.

This investigation addresses measured physical feasibility of the programmable
queue engine. It uses the isolated codex/queued-admission-timing worktree at
cc87430, source2ec5b6708d47329208803b32b72630b7b5c99056, and the exact saved
NOR4 input and constraints from the prior experiment. Main remains untouched.

## Established findings

1. The installed FastRoute core defaults to10%, not0%. The previous explicit
   1% trial narrowed the configured fraction; it did not demonstrate enabling
   an otherwise disabled feature. This default was not verified before that
   trial and the earlier interpretation is corrected here. Local binary
   evidence:FastRouteCore setter stores float at offset0x154; its constructor
   initializes that field to10.0 from address0x611b960. Installed global_route
   Tcl calls the setter only when the option is supplied. The pinned LibreLane
   grt wrapper supplies no percentage by default. Runtime membership of
   _13925_ is still not established by those facts.
2. The previous script read ODB/SDC,set RC and propagated clocks,then routed.
   It first estimated parasitics AFTER routing. A read-only replay at that
   exact pre-route boundary reports33370 unannotated drivers,0partial,
   typical-corner worst slack+12.63ns and target-through slack+13.19ns.
   Cached global guides in an ODB do not establish annotated STA parasitics.
3. On the same in-memory design, supported estimate_parasitics -placement
   changes worst slack to+10.00ns,target-through slack to+10.07ns,with2141
   unannotated drivers and0partial. The target path witness changes endpoint.
   The target's displayed load/slew/delay also change. This demonstrates a
   materially different timing picture; it does not prove a particular net's
   rank or membership. The2141 remaining drivers must be classified before
   accepting that seed for a routing experiment.
4. The prior 1% run did execute congestion iterations (four extra iterations),
   so 'no congestion iterations ran' is not an explanation. Its _13925_
   guides match default-order guides exactly,with the long Metal2/Metal3
   detour. Other route changes reduced total global wirelength101um,so the
   flag was not evidence of a completely identical routing result.

[OpenROAD's routing documentation](https://openroad.readthedocs.io/en/latest/main/openroad/grt/README.html)
describes percentage-based worst-slack selection with preference during
congestion iterations. It does not promise a shortest route for a named net.
Current upstream documentation is corroboration; installed binary/Tcl and
saved reports are the authority for this pinned experiment. The binary's
git_sha1 string is GITDIR-NOTFOUND,so an upstream Git commit is not invented.
Its SHA256 is79713f04a4ec7a1e6fa9a09651846a2bfcef56516b78557fb1f3f00400f2545e.

## What remains unknown

The exported APIs expose a percentage setter and general net/routing methods,
but no verified selected-net list was obtained. Static updateSlacks inspection
shows STA slack queries and conditional selection logic; this review does not
assign internal flags to _13925_ or infer membership from assembly alone.
An old upstream positive-slack issue is not treated as proof for this binary.
Both observed timing pictures have positive slack,which reinforces the need
to inspect actual ranking rather than assuming selection.

The exact capacity/search decision that produced the U-shaped detour remains
unproven. A final zero-overflow result is compatible with that route. The
established defects in the earlier trial are its unverified default assumption
and missing pre-route RC annotation. Neither observation alone proves the
unique cause of _13925_'s route or guarantees that seeding will fix it.

## One bounded next experiment

Use identical NOR4 candidate input for both arms,explicitly set
-critical_nets_percentage10 in both,with identical 20ns/8x4/pins/clock/I/O/
reset/load/derate assumptions. The ONLY experimental factor is fresh
estimate_parasitics -placement before global_route in the seeded arm. Use
the existing supported full-GRT entrypoint; no source/tool patch,capacity
relaxation,manual guide edit,clock change or percentage sweep.

Preflight and stop gates:

- First require the explicit10% unseeded control to reproduce the previous
  default-order result within stated report precision. Stop on a material
  mismatch rather than silently treating the earlier control as equivalent.
- Classify the2141 unannotated seed drivers; require _13925_,its critical
  launch/control/capture cones and clocks to have usable finite timing/RC.
  Capture pre-route ranks/net-slack evidence where supported. If membership
  cannot be observed,retain that limitation instead of calling it proven.
- Save full global guides and compare _13925_'s geometry,wirelength/load/slew,
  as well as all global setup/hold and queue/PC/RX groups. Fresh saved-GRT STA
  at slow/typical/fast corners must replace inherited metrics. Include the
  retained200um checkpoint as the absolute reference.
- Require >=0.5ns slow global/shared-group gain versus200um,no other monitored
  setup-group regression,fast hold>=0.15ns,area growth<=1%,clear placement/
  electrical checks,known complete critical annotation and zero global overflow.
  Check all instance/net/port/constraint identities and the2995-state/top-output
  miter with rejecting control,or exact netlist identity to an accepted proof.
- Cap routing at10min/arm,diagnostics at3min/process. Stop on a failed guard,
  after this one comparison,or before detailed route/RCX/GDS. No fallback
  parameter sweep. A checkpoint gain alone would not establish routed closure.

This is a timing-initialization remedy,not a claim of better hardware. Its
cycle behavior is preserved by leaving all RTL/cells/placement/connectivity
unchanged. No implementation change or new equivalence result is claimed here.

## Evidence and ownership

Ignored runs/priority-diagnosis/ holds constants.json,constructor/setter/
updateSlacks disassembly,installed Tcl/API probes,diagnose.log and its exact
command/exit,plus source/tool/input hashes. Diagnostic execution exited0 under
180s and wrote no design outputs. Probe helpers first encountered absent shell
utilities and a binary-wrapper UTF8-read error; neither was a design run.
Pinned binutils2.46 was then discovered locally; no installation occurred.

Toolchain remains pinned image
d90af780ed57005a767946aeb1f354a19c93097cfa09f31c09140146cf096701,
OpenROADlln-26.4.post5/OpenSTA3.1.0/LibreLane3.1.0rc1 and CMOS5L
e73adb4045731ddec21634146d536380057f6a26. Original ODB/SDC/PDK mounts read-only,
network disabled for local tool execution. Read-only public documentation was
consulted; no external design transfer/publication occurred.

No synthesis,optimization,new route,DRC/LVS,GDS,KV260 or ECE action occurred.
The200um baseline and old extracted queue WNS-1.276192ns remain unchanged;
qualified main4ef8613 is the fallback. Local authorized AI-assisted diagnostic
ownership only;server physical/signoff ownership unchanged.
