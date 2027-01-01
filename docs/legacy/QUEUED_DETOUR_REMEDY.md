# Controlled global-routing priority experiment

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Decision: REJECT the 1% critical-net-priority remedy; retain the 200 um
baseline. This is one controlled global-routing trial on unchanged NOR4
candidate hardware, with fresh default-order and 200 um controls. It advances
the physical-feasibility investigation without changing cycle behavior.

## Investigation and remedy

The prior trial's _13925_ net joins _23899_/Y to _23926_/B. Its Metal3 guide
leg moved from y511.2..518.4 um to y676.8..684.0 um, with long Metal2 legs.
Estimated driver load rose18.066->48.874fF and slew0.438429->1.014880ns.
This was strong evidence of a global-route detour, without identifying a
unique congestion/search cause. Zero final overflow does not guarantee short
paths for individual nets.

Pinned OpenROAD help confirms global_route supports -critical_nets_percentage;
the similarly named standalone command and per-net routing-layer command are
absent. Selected ONE remedy:global_route -critical_nets_percentage 1, intended
to favor timing-critical nets during full global routing. No parameter sweep,
manual guide editing, capacity/constraint relaxation or limited detailed ECO.
The logs do not export _13925_'s priority membership; applying the flag alone
does not establish that this net was selected or that its detour was repaired.

The authoritative pinned LibreLane common/grt.tcl was copied to ignored
scratch. The remedy adds exactly `lappend arg_list -critical_nets_percentage 1`
before its global_route call; the control uses the original copy. All other
options and the input NOR ODB are identical. This is an experimental checkpoint
pilot, not a completed official Tiny Tapeout flow.

Source is2ec5b6708d47329208803b32b72630b7b5c99056; the isolated review starts
at bda4aca on codex/queued-admission-timing. 200 um uses the unchanged original
post-GRT repair checkpoint. NOR control and remedy both start from the exact
same saved NOR4_2/one-row-move plus BUF8 image. All share20ns,8x4,pins,reset/
I/O/load assumptions,propagated clocks,0.95/1.05 derates and0.25ns uncertainty.
Originals/PDK are mounted read-only,network disabled. Local user-authorized
checkpoint execution only; server physical/signoff ownership is unchanged.

## Fresh measurements

Each saved final ODB/SDC is reloaded,checked for clock20ns and saved routes,
and has parasitics freshly estimated using pinned set_rc.tcl. Global timing
and7 PC launches into64 queue/7PC-feedback/8RX endpoints are checked. Results
are global-route estimates,not extracted routed timing or Fmax.

| Metric | 200 um | NOR default control | 1% priority remedy |
| --- | ---: | ---: | ---: |
| slow setup WNS (ns) | +3.427182 | +3.304331 | +3.304274 |
| slow hold WNS (ns) | +0.779107 | +0.779715 | +0.779715 |
| typ setup WNS (ns) | +9.542389 | +9.456326 | +9.456265 |
| typ hold WNS (ns) | +0.393072 | +0.393071 | +0.393071 |
| fast setup WNS (ns) | +12.654895 | +12.654895 | +12.654895 |
| fast hold WNS (ns) | +0.171539 | +0.171538 | +0.171538 |

Slow global gain versus200um is-0.122908ns; versus NOR control
-0.000057ns. Exact gates are in result.json. Both fresh
controls reproduce all previous corner/group metrics. All-corner TNS is0;
electrical/placement checks clear,annotations25known unused-input/clock-load
drivers unannotated and0partial,final GRT overflow0 in every arm.

Cell area is496501.4880um2,identical to NOR
control (+0.005482%versus200um). All arms have33357
cells and2995flops. Remedy global wirelength1913932um
versus control1914033um; demand192986/
683729. _13925_ guide rectangles are byte-identical
between control and remedy:the long detour remains. Other routing changes do
not constitute a fix for this net. No other candidate was attempted.

## Equivalence and limits

All control/remedy instances,masters,placements,orientations,named signal/
power net endpoints,ports and die/core geometry are identical. Their final
netlists are byte-identical to one another and the prior proved NOR candidate.
Baseline netlist matches the earlier200um netlist byte-for-byte. Normalized
SDC commands match throughout. A fresh arbitrary-matched-state SAT proof of
the remedy against200um passes all2995 D/CLK/RESET_B functions and24top bits;
wrong-D control is rejected (expected exit1). This covers control equivalence
by exact netlist identity,without redundant control proof reruns. Scope is
Boolean matched-state behavior,not four-state/glitch/SDF or physical signoff.

Tool versions and selected Liberty hashes were recorded: image
d90af780ed57005a767946aeb1f354a19c93097cfa09f31c09140146cf096701,
LibreLane3.1.0rc1,OpenROADlln-26.4.post5,OpenSTA3.1.0,Yosys0.71 b4c586fd,
CMOS5L e73adb4045731ddec21634146d536380057f6a26. Prior99 evidence hashes
were verified. Commands,exits,caps,script delta,inputs,ODB/netlists,guides,
fresh STA and proof logs are retained under ignored runs/detour-remedy/.
Main records:inputs.json,routing-delta.json,result.json,path-results.json,
db-verification.json,*-commands.json and SHA256SUMS.json. Route/STA/proof caps
600/180/180s; all completed below caps. Only negative proof exited nonzero.

Scratch entrypoints:prepare.py,stage.py,run_route.py,prepare_verify.py,
analyze.py,prove.py,run_aux.py,inspect_paths.py,finalize.py and write_report.py.
They depend on retained earlier helpers/templates. Preserve these artifacts;
copy the harness to a new ignored folder and review exact mounts before reuse.

No RTL,production constraints,main/user checkout or baseline checkpoint was
changed. No detailed route,RCX,antenna/DRC/LVS qualification,streamout,GDS,
external CI,publishing,installation or KV260/ECE action occurred. Old extracted
queue WNS-1.276192ns and incomplete final DRC/LVS remain;qualified main4ef8613
is the fallback. This failed one-parameter remedy does not qualify the queue
or establish that all routing approaches fail. AI-assisted local experiment
and review; server signoff ownership unchanged.
