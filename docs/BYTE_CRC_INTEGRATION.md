# Byte/CRC16 integration review

This isolated main-based integration assembles reusable byte storage/counting,
the 59-word software CRC16/shared UART serializer program, host tools, model
and RTL verification, FPGA fixes, and reviewed ASIC/GL evidence. It advances
post-fabrication programmability with bounded program/storage/latency costs
and a reproducible physical feasibility checkpoint.

Main was checked at 8d90127921b7de55e5b1e1c56259a58d054794bf. PR #12 is
closed and merged at 8e42734c3ae1bf53428b139834d2e934cd2437f7. The existing
fixed-packet integration and PR #13 FPGA baseline are already in main.
The ASIC/model/GL branch 1dbe652 descends from main and applies by fast-forward.
The FPGA branch 874e450 merges with a docs/HANDOFF.md append-only conflict;
both evidence histories are preserved. No RTL conflict required resolution.

## Evidence identities

- ASIC production src/ and info.yaml are unchanged from physical source
  6800afc. Run 49908870651 passed GDS, precheck and fanout. Testbench and
  model/tool sources match the qualified GL branch 1dbe652. GL run 50156142269
  at a203360 passed 23 jobs, 383 CRC reply bytes and 10,745 USB trace words.
  See GL_SHARDS_CI_RESULTS.json and the preceding physical review records.
- FPGA files and shared production Verilog match the reviewed FPGA branch
  874e450. Job 2437 was built from 22e9853 and reviewed in 874e450. Its
  historical executable/bitstream hashes, 14 measurement rows, timing and
  reset/MMCM warning closure are recorded in KV260_JOB_2437_RESULTS.json.
  This integration does not claim a new FPGA build, binary or board run.
- Historical failed GDS attempts remain documented as provenance. Completed
  physical and sharded GL evidence supersedes their pending status entries.

Integration checks are recorded in BYTE_CRC_INTEGRATION_RESULTS.json. Local
Codex owns integration, conflict review and local model/RTL/host-fixture
checks. Server/official CI execution ownership is unchanged. No GDS, Vivado
implementation or KV260 hardware job is started here. Source equality carries
forward the exact historical evidence; CI for the new integration commit
remains separate and pending push.

## Push and PR preparation

The integration branch skips a fresh GDS build and runs the reusable GL
matrix against successful run 49908870651. The identity guard rejects changes
to physical inputs. Default main/future physical builds retain the official
Tiny Tapeout action and feed their own artifacts into the matrix. The new
workflow changes only add the integration branch to the existing trigger
filters. ASIC constraints and timing budgets are unchanged.

BYTE_CRC_INTEGRATION_PR.md contains the prepared draft PR title and body.
The remote head does not exist until the user pushes, so no remote PR is
claimed yet. After pushing, create a draft against main using that text.
No remote push or merge is performed during preparation. AI assistance
performed integration, verification and documentation; detailed earlier AI
contributions remain in the individual reports and handoff.

Local integration checks passed: 117 software tests, full RTL pin suite
with 383 CRC reply bytes, all 14 FPGA host/fixture cases and reset contract,
both Tcl guard suites, workflow lint and infrastructure checks. The RTL
run has zero compile/simulation errors or warnings. Verilator C++ builds
include vendor-header warnings retained in ignored full logs.

Prepared PR title: Add programmable CRC16 variable packets and qualified FPGA/ASIC integration.
The body is BYTE_CRC_INTEGRATION_PR.md. GitHub CLI is not installed locally;
the remote draft remains uncreated until the branch is pushed. Use the
prepared body in a draft PR against main after publication.
