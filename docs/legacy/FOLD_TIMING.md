# FOLD timing repair on fold-gds

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Local Codex reviewed [run 51670499066](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51670499066)
at 6e7abc6341c3d41efbda9db3e03a5901571f55e1. GitHub artifact 17809480091
(GDS_logs) matched SHA-256
4360148fa3c3a45fc2a47e9b0c45a200577f7a9d24eabc52bd6126874c7761db.
The failed GDS job skipped downstream GL and precheck.

## Extracted diagnosis

Stage 58, nom_slow_1p08V_125C, 20 ns. See max.rpt, checks.rpt,
violator_list.rpt and final/metrics.csv under runs/wokwi in that archive.

* All 222 setup violations launch from _33320_/Q (engine.pc[5]).
  The worst endpoint _32277_/D feeds the queued limit register bit 6.
  Setup slack was -2.124851 ns, TNS -208.865578 ns. Fast hold was
  +0.147566 ns. Typical setup was +6.137341 ns.
* Two slew pins share net _06141_. The A221OI driver _29730_/Y and
  A22OI load _29738_/A2 measured 3.043655 and 3.046925 ns against
  2.507400 ns. Their approximate Manhattan separation was 178 um.
  SPEF capacitance was 0.153169 pF versus 0.1036 pF estimated.
* The same worst setup path had +2.762018 ns at stage 44. The old 2.5 ns
  repair target skipped setup entirely. Several loads grew substantially
  during routing and extraction. For example _23553_/Y grew from about
  0.024 to 0.039 pF, adding 0.29 ns at one NOR4. This is a distributed
  PC/control path problem. The evidence does not isolate the FOLD shifter.

## Controlled change

Shorten the post-global-route wire repair threshold from 200 to 150 um
to split the failing connection. Raise the post-global-route setup repair
margin from 2.5 to 5.5 ns to cover the observed 4.887 ns loss with some
headroom. Preserve all signoff corners, 20 ns, hold targets, derates, I/O,
8x4 footprint, RTL and reset. The FOLD input guard covers the new config.

## Local checkpoint method

Start from the verified artifact stage 39 ODB (SHA-256
9a2ba216871b25e0a1b4fb82d8114e598b6aa1995011265f13ea91eb8d21e553).
Use the local LibreLane 3.1.0rc1 image
ghcr.io/librelane/librelane@sha256:d90af780ed57005a767946aeb1f354a19c93097cfa09f31c09140146cf096701,
OpenROAD lln-26.4.post5 and CMOS5L e73adb4045731ddec21634146d536380057f6a26.
Replay stages 41, 43 and 44 offline with the archived settings, resolved
PNR SDC, four OpenROAD threads and the same PDK libraries. The archived
antenna operation uses repair_antennas with three iterations, 20% margin
and congestion allowed. Control stage 44 ODB and netlist match GitHub
byte for byte. ODB SHA-256 is
8c7c5502dceb0245f2c69b08d5c7462c94c49dd0bb84bc41baf2f491afb12a67.

For a sensitivity check only, multiply routing layer capacitance in a fresh
read of each ODB. Keep library timing, clock, derates and wire resistance
fixed. The 1.8x point was selected against the failed control, where it
gave -2.07777 ns setup and -200.417 ns TNS. This is a fit to one run.
The 1.5x point approximates the specific slew net's extracted capacitance.
Neither point predicts the exact route. Production RC settings are unchanged.

## Results and decision

| Global-route estimate | Original | Candidate |
|---|---:|---:|
| Worst setup, ns | +2.762018 | +5.480354 |
| Worst hold, ns | +0.134926 | +0.156949 |
| Cell area, square um | 500676 | 512078 |
| 1.8x wire C setup, ns | -2.07777 | +2.10687 |
| 1.8x wire C TNS, ns | -200.4170 | 0 |
| 2.0x wire C setup, ns | -3.27247 | +1.26417 |
| Global antenna nets after timing repair | 1 | 1 |

Local scripts and logs are in ignored runs/ under the fold-gds worktree.
See commands.json, replay.py, base/ and fix/ logs, control.log, gate.log,
basestress.log, fixstress.log and equiv-fix/proof.log. The first local
candidate hit a 360 second cap. Restarting only stage 44 from stage 43
completed with an 1800 second cap. No result uses the interrupted layout.

Stage 41 inserted wire16178 between the two slew pins. Stage 44 resized
431 instances, swapped 38 pin pairs, inserted 16 setup buffers and 15
hold buffers. Cell area grew 2.28%. The original worst path reached
+5.5395 ns. The new limiting path starts at pc[3] and ends at the
independent RX remaining counter bit 2. Intermediate missing-route warnings
during rerouting cleared on fresh ODB read. Placement passed. Final global
congestion overflow was zero. Fresh max slew, capacitance and fanout
reports showed no violations. All five capacitance points from 1.0x to
2.0x passed the candidate setup and slew screen.

The saved candidate stage 44 netlist SHA-256 is
b8b19f63d319c15fcf0e7dc77dfc586946b6b89557740e41b58b8d84c9eff9a6.
Yosys 0.71 SAT proved identical D, CLK and asynchronous reset pins for
2995 matched flops plus all outputs under arbitrary common state and
inputs against the archived stage 44 netlist. This covers two-state
Boolean behavior only. The input guard passed and separately rejected
reverting either config change. workflow.py check passed infrastructure.

Proceed to one official fold-gds run. After global rerouting the candidate
has one antenna violation on _05913_ at wire15884/A (Metal3 cumulative
202.29 versus 200). The control had one on net1233 at the same stage and
zero after official detailed-route repair. Preserve that repair and require
zero final antenna violations. Check extracted setup, hold and electrical
limits at every corner, routing, DRC/LVS, precheck and all GL shards.
No new detailed route, extracted signoff, GDS, CI or FPGA result is claimed.
