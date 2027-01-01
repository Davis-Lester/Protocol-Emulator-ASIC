# New limiting path: investigation and next experiment

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Execution update: the one proposed candidate was tested and REJECTED.
Slow estimated WNS is3.304331ns versus200um3.427182ns and buffer-only3.717583ns.
The NOR path improves locally,but global routing detours another control net.
See [the completed pilot](QUEUED_NOR4_PILOT.md). The investigation below records
the original hypothesis;it is not an outstanding implementation recommendation.

Recommend one bounded checkpoint experiment: strengthen mapped gate _23555_
from sg13cmos5l_nor4_1 to nor4_2, moving it one row into a screened empty site.
Test this on the retained buffer-only experimental checkpoint, with a matched
buffer-only control and the unchanged 200 um reference. This is a proposed
physical-cell change, not an implemented fix or an accepted timing result.
The prior buffer candidate and 200 um baseline retain their existing status.

This investigation advances physical feasibility of the programmable queue
engine without changing its ISA, program format, state or cycle behavior.
It used read-only diagnostic STA/ODB/library inspection in the isolated
codex/queued-admission-timing worktree at 09c04fe. No RTL, netlist, placement,
constraint or route was modified. No optimization, synthesis, detailed route,
GDS, CI or ECE/KV260 work ran.

## What became limiting

Exact hardware source remains 2ec5b6708d47329208803b32b72630b7b5c99056.
Inputs are the saved control/candidate ODBs, netlists and SDCs from
[the targeted buffer pilot](QUEUED_BUFFER_PILOT.md). Their 76 evidence hashes
were rechecked. Four fresh diagnostic jobs reloaded both checkpoints at slow
and fast corners, required the 20 ns clock and saved global routes, propagated
clocks, and estimated parasitics with the same pinned RC configuration.
Both input mounts and the PDK were read-only. These are global-route estimates.

The fixed PC[2] (_32274_/Q) -> queue pq[7][0] (_31188_/D) path already had
3.731833 ns slow slack in the 200 um control, only 0.304651 ns behind the old
worst path. It has 3.717583 ns after the buffer move; the 0.014250 ns difference
accompanies full global rerouting. Reducing the PC[3] composite branch exposed
this existing competing path. Its shared sequence includes:

PC[2] -> nine BUF1 stages -> fetch/control logic and buffer trees ->
_23527_ NAND4 -> _23555_ NOR4 -> _23556_ AND3 -> downstream control ->
queue-input mux -> hold15136 -> queue D.

Fresh slow reports select one worst path for each of 79 monitored endpoints:
64 queue, 7 PC feedback and 8 RX registers, launched from all seven PC bits.
All 79 selected paths in the buffer-only arm traverse _23555_/Y; none traverse
the prior _23928_/Y target. In the unchanged control, all 79 selected paths
instead traverse _23928_/Y. This establishes common-path coverage within those
groups; it is not an enumeration of every possible timing path in the chip.

For the new worst path, the data-path cell arcs total 15.694476 ns, including
40 ordinary buffers (9.187717 ns, 58.54%), the endpoint delay cell (0.633506 ns)
and other cells including launch clock-to-Q (5.873253 ns). Explicit net
increments total 0.072145 ns. Wire loading also increases cell delay/slew;
the small explicit net sum does not establish negligible wire cost. The first
nine BUF1 arcs alone total 2.049127 ns. Broad buffer-tree changes remain a
larger, more disruptive hypothesis than one common gate replacement.

## Why select this gate

| Slow estimated arc | Delay (ns) | Output slew (ns) | Output load (pF) |
| --- | ---: | ---: | ---: |
| _23527_ NAND4 | 0.434341 | 0.389696 | 0.018903 |
| _23555_ NOR4 | 0.701558 | 0.682733 | 0.023360 |
| _23556_ AND3 | 0.395044 | 0.076769 | 0.005789 |

NOR4 is the largest logic-cell arc and its slow output also loads the following
AND3 timing arc. It drives nearby _23556_/C (5.369 um Manhattan) and remote
_24844_/B (169.270 um). The library has NOR4 drive strengths 1 and 2, both
with output function `!(A+B+C+D)`. NOR4_2 is not excluded by the pinned PDK's
synthesis/PNR exclusion patterns and has no Liberty dont_use flag.

A slow-library two-dimensional interpolation screen includes the increased
NOR4 D falling-input capacitance: 2.60066 -> 5.06979 fF. This increases the
preceding NAND4 load from 18.903 to 21.37213 fF. With fixed output loads/wires,
the NAND4/NOR4/AND3 arc sum changes 1.463227 -> 1.204797 ns, a nominal
0.258430 ns local estimate. Axis meaning, units and interpolation range were
checked. The original average-input-capacitance screen is retained separately.

This is not candidate STA. It omits changed geometry/effective capacitance,
other input arrivals and downstream propagation. Current SDC late derate is
1.05: the model's original sum becomes 1.536388 ns under that derate, compared
with the actual 1.530943 ns three-arc report. That calibration supports using
the calculation as a screen, not predicting exact improvement.

The next experiment needs at least another 0.209599 ns global gain beyond
the buffer-only arm to reach the existing +0.5 ns screen versus 200 um.
The retained PC[3] target-through path has only 3.966214 ns slack, so even
perfectly fixing this new branch would expose an approximately 0.539032 ns
total-gain ceiling if other paths stayed unchanged. The proposed test has
narrow headroom. No routed gain or closure is inferred from these estimates.

## Placement and correctness preflight

NOR4_1 is 2.880 x 3.780 um at (675.360,551.880), MX. NOR4_2 is
5.760 x 3.780 um and cannot grow in place: a buffer starts at x=678.720 um.
Geometry inspection finds an empty neighboring-row interval
664.800..692.160 um on ROW_144. Proposed location (675.360,548.100), R0,
is on the 0.480 um grid and does not intersect inspected cells/blockages.
This is a geometric screen; actual replacement still needs full placement
checks. Its area increment would be 10.8864 um2, with no added state/cells.

The two masters have the same named pin contracts but DIFFERENT pin order.
Do not use an unchecked positional master swap. Preserve A/B/C/D/Y/VDD/VSS
net assignments by name, assert each connection, and stop on any mismatch.
No RTL-predicate rewrite or additional source-state correspondence is needed
to formulate this same-function cell experiment. The implemented netlist
still requires the full matched-register Boolean equivalence check.

The measured queue endpoint's fastest hold path is its feedback loop, with
0.466477 ns slack and 0.236019 ns in hold15136. A leaf delay-cell edit has
limited shared coverage. Preserve existing hold repair in this first common
gate experiment; no assumption about other endpoints' minimum margins is made.
Do not relax reset/abort, period, derates, uncertainty or hold requirements.

## One execution gate

If authorized to test, use disposable clones and the already demonstrated
full global-routing entry point. The only new change relative to the prior
buffer-only arm is this NOR4 replacement and one-row move. Keep the untouched
200 um checkpoint as the absolute reference; compare a fresh buffer-only
control to separate the new change from rerouting effects. Use the same pinned
image/CMOS5L revision, 8x4 footprint, pins and all timing assumptions.

Before accepting any result:

- Check exact named-pin mapping, all other topology/placement identities,
  source/checkpoint hashes and unchanged normalized SDC commands.
- Prove all 2995 register D/CLK/RESET_B functions and top outputs against the
  200 um netlist, with the existing rejecting wrong-D control.
- Run fresh three-corner STA with complete global-route annotation checks,
  global setup/hold and all queue/PC/RX endpoint groups. Require at least
  0.5 ns slow shared-group and global gain versus 200 um, no other monitored
  setup-group regression, fast hold >=0.15 ns and area growth <=1%.
- Require clean placement/electrical checks and zero global overflow. Inspect
  new worst paths and actual cell connectivity after routing; do not reuse
  inherited metrics. Cap global-routing jobs at 10 minutes each and stop
  before detailed routing, RCX or GDS. Stop on a failed guard; no variant sweep.

This turn did not execute that candidate. It preserves production cycle
behavior by making no implementation change. A later accepted checkpoint
gain would still need separately authorized normal routing/extraction and
full qualification. The old extracted queue WNS -1.276192 ns and incomplete
final DRC/LVS status remain unchanged; qualified main 4ef8613 is the fallback.

## Reproduction and evidence

Raw ignored evidence is in runs/limiting-path-review/: result.json, geometry.json,
liberty-screen.json, four */review.log files, command JSONs and SHA256SUMS.json.
run_geometry.py and run_sta.py use pinned OpenROAD; run_liberty.py performs
the read-only library screen; summarize.py checks identities and parses paths.
All jobs exited 0 below their caps. There was no new functional/proof run
because no implementation changed. Preserve the original inputs; copy the
scratch harness to a new ignored folder before rerunning it.

Toolchain remains image d90af780ed57005a767946aeb1f354a19c93097cfa09f31c09140146cf096701,
OpenROAD lln-26.4.post5 / OpenSTA 3.1.0, LibreLane 3.1.0rc1; CMOS5L
e73adb4045731ddec21634146d536380057f6a26. No downloads/installs/publication.
Local Codex owns this AI-assisted diagnostic review; server physical/signoff
ownership, main/user checkout and KV260 remain unchanged.
