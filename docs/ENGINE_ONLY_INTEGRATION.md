# Engine-only integration handoff

Prepared draft PR title: **Adopt qualified engine-only architecture with autonomous TX**.
Prepared body: [ENGINE_ONLY_INTEGRATION_PR.md](ENGINE_ONLY_INTEGRATION_PR.md).

The isolated `codex/engine-only-integration` worktree starts at remote main
`6f9e9bb88f3c087f80226041201e6161d50ecaa0` and fast-forwards reviewed `b0752ec`.
No open PRs were found. PR #12 is merged; PR #14 supplied the byte/CRC16 main
baseline. Autonomous TX/model/software, physical timing repairs, engine-only
mode/reset handling and constraints, and exact GDS/GL evidence are included.
There were no conflicts or design changes during integration.

All src/, info.yaml and functional test/model/tool inputs are unchanged from
qualified `37d02fb`. The current artifact guard accepts its routed netlist.
The [physical review](ENGINE_ONLY_GDS_REVIEW.md) remains applicable with its
explicit functional-GL/STA distinction, constraints comparison and warning
limits. This does not qualify a new FPGA image or a higher maximum clock.

Fresh checks at `0301b383384957d1fe1c8aec6764715e69539a63` pass: 4,113,965
model/RTL edges including host bursts and mismatch negative control; full
retained pin suite, 383/1055 CRC reply bytes, 3,995,056 frozen reference cycles;
137 software tests; five engine SDC guards; ASIC RTL lint; pulse demo;
infrastructure and source/artifact identity checks. Raw logs remain ignored
in runs/. Captured source hashes were rebound against the final checkout.
ENGINE_ONLY_INTEGRATION_RESULTS.json records commands, tools, logs and exits.
Fresh actionlint was unavailable in checked local environments; YAML parsing,
trigger assertions and repository checks passed. This is explicitly not a new
mapped GL, synthesis, GDS, Vivado or KV260 run.

The only CI change beyond the qualified branch adds this integration branch
to GDS push exclusions. Main/manual GDS and all 25 GL matrix entries remain.
FPGA automatic push stays disabled. After publication, ordinary software/RTL
CI remains pending and must be checked separately from historical qualification.
Merging into main will retain its existing automatic GDS behavior.

The remote integration head does not exist until the user pushes. No remote
PR is claimed yet. Use the prepared body for a **draft** PR against main after
pushing. GitHub CLI is not installed here. With GitHub CLI on the user's PC:

```powershell
git -C "C:/Users/Lester/.codex/worktrees/engine-only-integration/protocol-emulator-asic" push -u https://github.com/Davis-Lester/Protocol-Emulator-ASIC.git codex/engine-only-integration

gh pr create --repo Davis-Lester/Protocol-Emulator-ASIC --base main --head codex/engine-only-integration --draft --title "Adopt qualified engine-only architecture with autonomous TX" --body-file "C:/Users/Lester/.codex/worktrees/engine-only-integration/protocol-emulator-asic/docs/ENGINE_ONLY_INTEGRATION_PR.md"
```

Alternatively, open GitHub's compare page for main...codex/engine-only-integration,
paste the prepared body and choose Create draft pull request.
Local Codex owns integration/review; user owns publication and merge decisions;
server EDA ownership is unchanged. AI assistance integrated and checked existing
work and prepared evidence/handoff/PR text. KV260 remains on hold.
