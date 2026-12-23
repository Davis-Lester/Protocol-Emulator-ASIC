# Targeted buffer checkpoint pilot

The one candidate is legal and equivalent, and improves slow global-route
estimated worst slack by 0.290401 ns. This misses the existing 0.5 ns shared-path
screen. Retain the 200 um baseline; do not promote this candidate for routing.
The experiment measures physical feasibility of the programmable queue engine.
It does not change RTL or qualify the design at 50 MHz.

## Scope and preflight

Source is unchanged queued RTL 2ec5b6708d47329208803b32b72630b7b5c99056;
review branch codex/queued-admission-timing started at be10ad9. The immutable
input is the prior 200 um run's 04-openroad-resizertimingpostgrt checkpoint:

- ODB SHA256: 0cb979ccccdbd4a6929475f19b41f887936b017657c1773dec917c0dc15811e2
- Netlist SHA256: fa7fda7d2e8a2f6532b19f3017381f39b07cc023a7bd76f7da5553121e0fe10c
- Input SDC SHA256: 11e2f9db3f4a56f1197a4102f7941ccd69a12f91750242fc28e61f4ca61d2cca

The sole candidate moves wire15632 from (734.400,536.760) um, R180, BUF1,
to (883.680,506.520) um, MX, BUF8. BUF8 has compatible A/X/VDD/VSS pins,
the same CoreSite and 3.780 um row height, and a 6.240 um width. It fits
ROW_133's empty 871.680..890.400 um interval on the 0.480 um grid.
Pin-to-pin Manhattan separation from _23928_/Y falls 185.294 -> 6.583 um.
The original input/output nets and all other cell placements remain unchanged.
Full OpenROAD placement checks passed before and after global routing; no
legalization movement or other cell change was needed.

Both clones use the same pinned LibreLane common/grt.tcl full global routing,
without resizer optimization or detailed routing. The unchanged control is
rerouted too, rather than comparing a freshly routed candidate to stale routes.
Clock 20 ns, footprint 8x4, pins, propagated clocks, I/O/reset/load/derate
assumptions and routing settings are preserved. Rewritten SDCs differ only
in generated comments: all noncomment commands match each other and the input.

Docker image d90af780ed57005a767946aeb1f354a19c93097cfa09f31c09140146cf096701;
LibreLane 3.1.0rc1, OpenROAD lln-26.4.post5, OpenSTA 3.1.0, Yosys 0.71
b4c586fd37d0ec61bb38fc1a85fd6a2fde48fcd1; CMOS5L PDK
e73adb4045731ddec21634146d536380057f6a26. Three selected Liberty hashes match
the prior run. Baseline and PDK mounts are read-only and network is disabled.
Local Codex owns this authorized bounded pilot; server signoff ownership is
unchanged. No main/user checkout, external CI, ECE or KV260 action occurred.

## Fresh measurements

Each final saved ODB is independently reloaded, checked for a 20 ns clock
and saved global routes, and has parasitics freshly estimated with the pinned
set_rc.tcl. These are global-route estimates, not extracted routed timing.

| Metric | Rerouted 200 um control | Candidate |
| --- | ---: | ---: |
| Slow setup WNS (ns) | +3.427182 | +3.717583 |
| Typical setup WNS (ns) | +9.542389 | +9.712008 |
| Fast setup WNS (ns) | +12.654895 | +12.654895 |
| Slow hold WNS (ns) | +0.779107 | +0.779715 |
| Typical hold WNS (ns) | +0.393072 | +0.392991 |
| Fast hold WNS (ns) | +0.171539 | +0.171497 |
| Slow PC-feedback slack (ns) | +3.648884 | +3.951611 |
| Slow queue slack (ns) | +3.427182 | +3.717583 |
| Slow RX slack (ns) | +3.865793 | +4.158782 |
| Slow path through _23928_/Y (ns) | +3.427182 | +3.966214 |
| Cell area (um2) | 496474.2720 | 496490.6016 |
| Cells / flops | 33357 / 2995 | 33357 / 2995 |
| Global wirelength (um) | 1914091 | 1913716 |

All-corner TNS is zero; fast hold exceeds the 0.15 ns screen. Area increases
16.3296 um2 (+0.003289%). Other monitored setup groups do not regress at any
corner. Both runs have zero final global-routing overflow, no reported
slew/capacitance/fanout violations and clear placement checks. Parasitic
annotation is identical: 25 known unused-input/clock-load drivers unannotated,
zero partially annotated drivers. The control's +3.427182 ns differs from
the saved +3.424878 ns by only 0.002304 ns after full global rerouting.

The targeted gate's slow estimated output capacitance falls 0.041972 ->
0.009800 pF; slew 0.572141 -> 0.198770 ns; gate delay 0.611125 -> 0.268284 ns.
The target-through path gains 0.539032 ns, but the global worst path now
launches from PC[2] (_32274_) into queue pq[7][0] (_31188_), bypassing the
targeted gate. Global/shared-group gains are only 0.290..0.303 ns. This is
positive evidence for local load isolation, insufficient evidence of closure.

## Equivalence, integrity and limits

Both final netlists pass the reused arbitrary-register-state SAT miter against
the 200 um netlist: all 2995 matched flops' D/CLK/RESET_B functions and 24 top
output bits. A deliberately inverted candidate D function is rejected
(expected exit 1). All signal/power net endpoints, ports, die/core geometry,
and other instance identities/locations/orientations are independently checked.
This establishes matched-state Boolean behavior, not four-state or SDF timing.
No RTL/model behavior was edited; a redundant full functional-suite rerun was
not used as a substitute for the netlist proof.

All 270 prior evidence files, 10 common views and 33 staged inputs still match
their hashes. Initial standalone setup failed before routing because the
saved step environment omitted an explicit Liberty corner; identical corner
setup fixed both arms. A DB-check helper initially compared Rect wrapper
strings instead of coordinates; the corrected coordinate check passed.
These failures are retained and were not additional candidate trials.

No detailed routing, RCX, antenna/DRC/LVS qualification, streamout or GDS ran.
The old extracted slow WNS -1.276192 ns remains the queue qualification status.
Qualified main 4ef8613 remains the fallback. No unsupported limited detailed
reroute was attempted. Candidate is retained only in ignored scratch.

## Reproduction and evidence

Raw evidence: [runs/buffer-local-pilot](../runs/buffer-local-pilot/), especially
result.json, eco.json, db-verification.json, route-commands.json,
sta-commands.json, proof-commands.json, aux-commands.json and SHA256SUMS.json.
Full command arguments, exits, caps, logs and final ODB/netlists are retained.
Route caps 600 s/arm; STA/proof caps 180 s/process; all completed below caps.
The only nonzero design-check exit is the expected rejecting proof control.
The initial setup/helper failures are separately retained.

From this worktree, after reviewing the saved mounts and pinned dependencies,
the scratch entry points are run_route.py, analyze.py, prove.py, run_aux.py
and finalize.py under that folder. They depend on the retained prior paired
run, including its proof builder and STA templates. Do not casually rerun or
overwrite evidence; copy the harness into a new ignored folder first.

The failed gain screen does not warrant another GDS run. This pilot leaves
production sources, constraints and the 200 um checkpoint unchanged. Any
future physical qualification needs separately authorized normal routing,
extraction, all-corner checks, DRC/LVS and GL; no such run is prepared here.
AI-assisted experiment and review; no generated views or libraries committed.
