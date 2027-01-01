# NOR4 strength and one-row move: measured result

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

REJECT the combined candidate. Equivalence, placement, hold and area checks
pass, but slow global-route estimated worst slack regresses to 3.304331 ns,
versus 3.717583 ns for the buffer-only control and 3.427182 ns for 200 um.
Retain the unchanged 200 um reference. No detailed routing or GDS follow-up
is justified by this result.

This bounded physical-feasibility experiment follows
[the limiting-path investigation](QUEUED_LIMITING_PATH.md). It tests one new
candidate, with no RTL/ISA/state/cycle change, in codex/queued-admission-timing
starting at 32d3d31. Hardware source remains
2ec5b6708d47329208803b32b72630b7b5c99056. User authorization covers this local
checkpoint execution; server full-flow/signoff ownership remains unchanged.

## Matched inputs and change

Three disposable arms use identical 20 ns, 8x4, pin, I/O/reset/load, derate,
uncertainty and routing settings:

- Baseline: unchanged 200 um post-GRT timing-repair ODB.
- Buffer control: retained wire15632 BUF1->BUF8 move beside _23928_.
- Combined candidate: buffer control plus _23555_ NOR4_1->NOR4_2, moved
  (675.360,551.880) MX -> (675.360,548.100) R0 on ROW_144.

The new masters have different pin order. All seven connections were saved,
disconnected, and explicitly reconnected by name after replacement:
A=net2296, B=net2344, C=_13613_, D=_13590_, Y=_13615_, VDD=VPWR, VSS=VGND.
Connectivity assertions passed. Relative to the buffer control, only this
gate's master/location/orientation changed. Relative to 200 um, only this gate
and wire15632 changed. All other instances, net endpoints, ports and die/core
geometry match. Full placement checks passed before and after routing.

Each arm runs the same pinned common/grt.tcl full global-routing step, without
resizer optimization or detailed routing. Original checkpoint and PDK mounts
are read-only; outputs are ignored scratch. Normalized route environments
differ only in input/output paths. All SDC commands match the original;
generated comment timestamps differ. Clock20ns, early/late derates0.95/1.05
and uncertainty0.25ns remain unchanged. Both controls reproduce every prior
corner timing/group metric exactly.

## Fresh results

Each final ODB/SDC is independently reloaded and checked for the clock and
saved global routes. Parasitics are freshly estimated using pinned set_rc.tcl;
inherited metrics are not used. Seven PC launches and 64 queue, 7 PC-feedback
and 8 RX endpoints are selected/count-checked, alongside global timing.

| Global-route estimate | 200 um | Buffer only | Combined NOR4 candidate |
| --- | ---: | ---: | ---: |
| Slow setup WNS (ns) | +3.427182 | +3.717583 | +3.304331 |
| Typical setup WNS (ns) | +9.542389 | +9.712008 | +9.456326 |
| Fast setup WNS (ns) | +12.654895 | +12.654895 | +12.654895 |
| Slow hold WNS (ns) | +0.779107 | +0.779715 | +0.779715 |
| Typical hold WNS (ns) | +0.393072 | +0.392991 | +0.393071 |
| Fast hold WNS (ns) | +0.171539 | +0.171497 | +0.171538 |
| Cell area (um2) | 496474.2720 | 496490.6016 | 496501.4880 |
| Cell / flop count | 33357 / 2995 | 33357 / 2995 | 33357 / 2995 |
| Global wirelength (um) | 1914091 | 1913716 | 1914033 |

Combined slow WNS loses 0.413252 ns versus buffer-only and 0.122851 ns versus
200 um. Slow PC/queue/RX group gains versus 200 um are respectively
-0.124089/-0.122851/-0.114340 ns. All three corners' monitored setup groups
regress versus both controls. The >=0.5 ns shared/global gain and setup
nonregression gates fail. No additional candidate or tuning sweep was run.

Fast hold passes the >=0.15 ns screen. Area grows 27.2160 um2 (+0.005482%)
versus 200 um, including 10.8864 um2 for the NOR replacement, below1%.
All-corner TNS remains zero. All arms have zero final GRT overflow and clear
placement/electrical checks. Annotation matches exactly:25 known unused-input/
clock-load drivers unannotated,0 partially annotated drivers. Candidate global
demand192977/683729 (28.22%); full routing/placement/STA logs were inspected.

## Local gain and global regression

The NOR-through path improves 3.717583 -> 3.994250 ns (+0.276667 ns), consistent
with the preceding library screen's approximate local benefit. Its NAND4/NOR4/
AND3 arc sum improves 1.530943 -> 1.254749 ns. The NOR output slew improves
0.682733 -> 0.413656 ns. The experiment nevertheless exposes PC[3] ->
queue pq[7][0] through _23928_ as the global worst path again.

The old-target paths in buffer-only and combined arms have the same130 pins,
in the same order, and the same register endpoints. Their slack changes
3.966214 -> 3.304331 ns, a0.661883ns loss. The largest delay increases are:

| Matched cell arc | Buffer only (ns) | Combined (ns) | Increase (ns) |
| --- | ---: | ---: | ---: |
| _23899_/Y | 0.449759 | 0.897171 | 0.447412 |
| _23926_/Y | 0.431342 | 0.602525 | 0.171183 |
| _23928_/Y | 0.268284 | 0.296382 | 0.028098 |

Unchanged net _13925_ connects _23899_/Y to _23926_/B. Its driver's estimated
load rises0.018066->0.048874pF and slew0.438429->1.014880ns. Saved global guides
show a substantial detour:the Metal3 horizontal leg moves from y511.2..518.4um
to y676.8..684.0um,with long Metal2 legs. These are guide rectangles,not
extracted wire shapes/lengths. The fixed topology,changed guides,load and arc
delays support a rerouting-driven regression. No separate fixed-route sizing
test or extracted causality claim is made. The local table estimate did not
model this global-route change. This evidence supports rejecting this trial,
not asserting that a stronger NOR inherently slows its own path.

## Equivalence, integrity and stop boundary

All three final netlists pass arbitrary-matched-state SAT against the 200 um
netlist:2995 register D/CLK/RESET_B functions and24 top output bits. The
deliberately inverted candidate D control is rejected (expected exit1).
Yosys check reports0 problems. This is Boolean matched-state equivalence,
not four-state,glitch,SDF or physical signoff. No RTL/model/loader change was
made; no redundant full RTL regression was substituted for the netlist proof.

Input evidence remains intact:76 prior buffer-pilot files,33 limiting-review
files,270 earlier pair files,10 common views and33 staged inputs were checked
against saved hashes. Source/ODB/netlist/SDC hashes,tools,commands,exits,caps
and parsed gates are recorded in ignored runs/nor4-strength-pilot/.
Primary files:result.json,eco.json,db-verification.json,sta-results.json,
path-results.json,detour-review.json,*-commands.json and SHA256SUMS.json.
Full global guides,ODB/netlists,STA/proof logs and scripts are retained.

Pinned image d90af780ed57005a767946aeb1f354a19c93097cfa09f31c09140146cf096701;
LibreLane3.1.0rc1,OpenROADlln-26.4.post5,OpenSTA3.1.0,Yosys0.71 b4c586fd;
CMOS5L e73adb4045731ddec21634146d536380057f6a26. Actual tool versions and
three selected Liberty hashes were verified. All route/STA/proof jobs finished
below600/180/180-second caps. Only the expected negative proof exited nonzero.
No downloads,installs,external CI or publication occurred.

Scratch entry points:prepare.py,run_route.py,prepare_verify.py,analyze.py,
prove.py,run_aux.py,inspect_paths.py,review_detour.py and finalize.py. These
depend on retained prior helpers/templates. Review exact recorded arguments
and copy to a fresh ignored folder before reproducing; preserve these results.

No detailed routing,RCX,antenna/DRC/LVS qualification,streamout,GDS or KV260/ECE
action occurred. Old extracted queue WNS-1.276192ns and incomplete final DRC/LVS
status remain unchanged;qualified main4ef8613 remains the fallback. Production
RTL,constraints and200um checkpoint are unchanged. Candidate stays ignored;
only this reviewed summary/status is committed. Local AI-assisted execution
ownership only;server signoff ownership unchanged.
