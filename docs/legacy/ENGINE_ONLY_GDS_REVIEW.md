# Engine-only physical and gate-level review

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Reviewed 2026-12-20 on isolated `codex/engine-only-gds`. Official
[run 50574000258](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/50574000258)
completed successfully at source `37d02fbd22eed99681529634e76d43ebba8ed630`.
This establishes physical feasibility of the programmable engine profile while
preserving USB/Ethernet as reference implementations. KV260 remains on hold.

## Evidence identity and acceptance

Downloaded the GDS logs, submission (GDS/OAS/LEF/netlist/SPEF), precheck,
all 25 successful GL shard artifacts and the superseded failed shard 25 artifact.
All 29 ZIPs match the GitHub SHA256 digests. Raw archives and the manifest are
in ignored `runs/physical-review/`; no generated EDA views are committed.
`ENGINE_ONLY_GDS_REVIEW_RESULTS.json` records archive IDs/hashes, source/PDK,
corner data, zero metrics, GL cases, and the comparison baseline.

LibreLane 3.1.0rc1 and CMOS5L PDK
`e73adb4045731ddec21634146d536380057f6a26` match the previous qualified run.
Nineteen archived tracked source/config/SDC/manifest files match the source
commit after newline normalization. Numeric physical configuration is unchanged
from the full design; both target 8x4 tiles and 20 ns (50 MHz).
The five-module production source list excludes dedicated USB/RMII references.

Submission netlist SHA256 is
`b2b2ffe8623c9a6674ce6637b277141ed922fca78d7c7d4d05017526c15756d8`.
It matches the final logical netlist in GDS_logs and every successful GL identity.
The separate powered netlist includes supply ports and has a different hash.
All 25 GL XML files contain one passing case, with no errors/failures/skips;
logs independently contain the shard PASS marker and PASS=1/FAIL=0/SKIP=0.
Shard 25's first attempt never simulated because apt received HTTP 403. Its
successful retry artifact 17350251196 supersedes incomplete artifact 17348605662.
Duplicate queued GitHub job records do not invalidate the successful retry log.
GL uses Icarus 13.0 and cocotb 2.0.1 FUNCTIONAL models without SDF backannotation;
extracted all-corner STA provides the timing evidence.

The three final antenna metrics are zero, along with all-corner setup/hold,
slew, fanout and capacitance violation counts, route DRC, Magic DRC and LVS.
The first max/min timing paths agree with final metric slacks at every corner.
The flow error log is empty. All ten precheck XML cases pass, and all three
KLayout report XML item lists are empty. KLayout DRC is skipped within the GDS
flow but independently executed by precheck. No skipped checker is called a pass.

## Routed comparison

Previous qualified design: `e907eebf22b6a1211372849471447321a02143d4`,
[run 50549411687](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/50549411687),
reviewed in `TX_FIFO_GDS_REVIEW_RESULTS.json`. Both use the same flow and PDK.

| Metric | Full design | Engine-only | Change |
| --- | ---: | ---: | ---: |
| Standard-cell area (um2, excludes filler) | 898,790 | 424,415 | -52.7793% |
| Standard-cell utilization | 74.3925% | 35.1287% | -39.2638 percentage points |
| Fast setup slack (ns) | +4.152430 | +12.413940 | +8.261511 |
| Typical setup slack (ns) | +3.500890 | +8.369531 | +4.868641 |
| Slow setup slack (ns) | +1.244108 | +1.515010 | +0.270902 |
| Fast hold slack (ns) | +0.176452 | +0.173425 | -0.003027 |
| Typical hold slack (ns) | +0.386519 | +0.387946 | +0.001428 |
| Slow hold slack (ns) | +0.148209 | +0.775004 | +0.626795 |

The 474,375 um2 cell-area saving is substantial. Die allocation remains 8x4;
filler is not useful logic, so total instance area including filler is not the
comparison metric. Timing passes all corners, but slow setup improves by only
0.271 ns. The critical reported slow path starts at engine.pc[2] and remains an
engine decode/control path; removal does not eliminate that architectural limit.
This supports an engine-first baseline and measured reusable extensions, not a
claim of unlimited feature capacity or a newly qualified maximum frequency.

Engine I/O budgets intentionally replace the dedicated PHY budgets/mode-net
exceptions. This is a comparison of final product profiles, not a controlled
identical-constraint experiment. Earlier matched-top synthesis independently
measured a 52.72% area reduction. Six dedicated USB/RMII traffic shards are
reference-only; all 25 retained engine/byte/CRC/autonomous-TX shards pass.

## Warnings and limits

The official lint reports one SYNCASYNCNET notice on reset_pipe, whose reset
contract is retained. Earlier local clean lint used a different invocation;
it does not imply the official lint is warning-free. Reset/STOP/deselection
coverage passes in the retained GL suite; this is not an analog reset proof.

Five dangling input/antenna-property notices correspond to ignored ui[7:3].
Critical disconnected-pin count is zero. Parasitic reports list 110 raw
unannotated drivers per corner, with zero remaining after the flow's filtering.
EST-0026 missing-route notices occur in intermediate global-route repair steps
41 and 44, not final extracted STA. Final route DRC, LVS and filtered annotation
checks are clear. Clock fanout before CTS, a transient placement negotiation
notice and conservative max-wire-length repair warnings remain in the archive.
Unsupported LEF58 CUTCLASS enclosure notices are recorded; the separate
CMOS5L KLayout precheck is clean. VSRC_LOC_FILES is unspecified, so no chip-level
IR-drop qualification is claimed. XOR and EQY are skipped in the official flow.

Review commands: authenticated artifact downloads with SHA256 checks;
`python runs/physical-review/review.py` (exit 0 after correcting review helper
netlist selection and metric-name matching), plus explicit prior-zero-metric,
physical-config, annotation and connectivity assertions (exit 0).
The helper compares logical-to-logical netlists; the powered netlist is not
expected to be byte-identical. No design changes were needed for this review.

Local Codex owns this evidence review/handoff; server EDA ownership is unchanged.
AI assistance downloaded, parsed, checked and summarized the evidence. No new
EDA/board run, remote push or merge was performed. KV260 remains on hold.
