Main still contains the dedicated USB/Ethernet product profile and lacks autonomous TX. This adopts the qualified engine-only profile, enabling queued autonomous TX and the 45-word CRC16 reply program while preserving the dedicated protocol RTL and tests as references. Former UI[7:3] mode straps are ignored, UO[7:5] are zero, and dedicated mode commands return BAD_COMMAND.

Includes ownership/backpressure/STOP/reset semantics, cycle-preserving TX/storage timing repairs, engine I/O constraints, the 25-shard retained GL suite and reviewed physical evidence. At unchanged CMOS5L/8x4/20 ns, routed standard-cell area falls 898,790 to 424,415 um2 (-52.8%), utilization 74.39% to 35.13%, and slow setup slack improves +1.244 to +1.515 ns. I/O budgets differ by product profile; no higher Fmax is claimed.

Validation:
- Main checked at 6f9e9bb; no open PRs; PR #12 is already merged. Integration is conflict-free by ancestry.
- src/, info.yaml and functional test/model/tool inputs match qualified 37d02fb. Official run 50574000258 passed GDS, all 25 GL shards, fanout and precheck; archive/netlist identities and remaining warnings are reviewed in ENGINE_ONLY_GDS_REVIEW.md/JSON.
- Fresh integration checks: 4,113,965 model/RTL edges and negative control; full pin suite including 383 legacy/1055 autonomous CRC reply bytes; 3,995,056 frozen full-top reference cycles; 137 software tests; five SDC guards; RTL lint; demo; infrastructure; qualified-netlist reuse guard. Exact commands/hashes are in ENGINE_ONLY_INTEGRATION_RESULTS.json.

The integration branch skips duplicate GDS on push; main/manual official flow remains enabled. FPGA fixtures retain historical identities and are not qualified for this changed core. KV260 stays on hold. No new physical/board run or merge is included. AI implementation, verification and evidence-review contributions are documented in HANDOFF.md and supporting reports.
