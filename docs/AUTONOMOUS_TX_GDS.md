# Isolated autonomous TX GDS candidate

The `codex/autonomous-tx-gds` branch prepares a fresh official-flow physical
experiment from synthesis review `b69d6b1`. Candidate implementation is
`3eb7c04`; the following `296edd8` corrects synthesis report accounting.
Local Codex owns setup, regression and review. The user owns the push/run;
server physical EDA ownership is unchanged. Nothing has been pushed or
physically qualified by this task. KV260 remains on hold.

## Candidate and flow

The ASIC top now defaults ENABLE_AUTONOMOUS_TX to 1. The protocol_core
parameter remains default-off for explicit standalone configurations.
No memory size, clock target, production constraint, FPGA source or pin
assignment changes. The dedicated 32-byte queue, framing controls and
ownership/STOP/reset behavior are the previously verified implementation.
Full-top lint exposed an unused upper bit in its frame index. Equivalent
modulo-eight index arithmetic now states the consumed three bits explicitly;
a fresh model comparison verifies that cleanup. No lint waiver was added.

The encoded CRC16 image remains 45 words /135 bytes, leaving 19 words free:
SHA256 845694e93b707ac355e4e4d2c209e5caa14ffce95f7ba861bd8f97f543fe64f5.
It is SPI-loaded at runtime, rather than embedded in the ASIC netlist.

info.yaml and test/Makefile list the same twelve production source files,
including autonomous_tx.v. The allocation is 8x4; clock_hz is 50000000 and
CLOCK_PERIOD is 20 ns. Existing fanout, CTS, route-repair, all-corner slew,
hold margins and RMII/static-mode constraints remain intact. Local generic
Yosys synthesis without parameter overrides retains the autonomous engine
and 5769 total register bits, and reports zero check problems. This is a
structural check, without mapped area/timing or physical qualification.

The original official Tiny Tapeout GDS action remains authoritative:
[tt-gds-action at ttihp27a](https://github.com/TinyTapeout/tt-gds-action/blob/ttihp27a/action.yml),
with ihp-sg13cmos5l. The inspected action currently selects LibreLane
3.1.0rc1; its [PDK revision list](https://github.com/librelane/librelane/blob/3.1.0rc1/librelane/pdk_hashes.yaml)
selects e73adb4045731ddec21634146d536380057f6a26. That matches the existing
artifact guard. These are observations of mutable official references;
inspect the actual resolved versions in the new CI artifacts. No dependency
or production timing exception was changed to make this trial pass.

## Fresh gate-level regression setup

Pushing this branch enters gds.yaml's fresh-build path. Its GL call passes
that same workflow run ID. The GL workflow now requires an explicit source
run ID for manual retries and has no fallback to older run 49908870651.
The unchanged identity guard compares all src/ and info.yaml against the
artifact commit and checks the expected CMOS5L revision. Labeled synthetic
fixtures accept this candidate and reject the older disabled candidate;
these guard tests do not verify a real gate netlist.

All 23 existing protocol/59-word CRC16 shards remain. Eight new shards make
31 total, with separate compiled images, four parallel workers, fail-fast
false and the existing 350-minute per-job bound:

| Shard | New autonomous TX coverage | Checked reply bytes |
| --- | --- | ---: |
| 30 | Payload lengths 0..8 | 81 |
| 31 | Payload lengths 9..16 | 140 |
| 32 | CRC-high/low corruption and bad-length recovery | 21 |
| 33 | Bad stop recovery at eight byte positions | 64 |
| 34 | Seven truncated-prefix recoveries | 56 |
| 35 | STOP/CLEAR/restart and live deselection/reset | 21 |
| 36 | Eight consecutive maximum-length packets | 168 |
| 37 | Host ownership, full queue, atomic burst rejection, STOP and rearm | 0 |

Common setup in each new shard checks actual SPI loading, capability bit 4,
atomic configuration/rollback, truncated host frames, pin/open-drain and
producer conflicts. Each shard uses the unparameterized top when GL_TEST
is set; an accidentally disabled fabricated path cannot be hidden by a
bench parameter override. Counts and protocol bytes are asserted.

The full RTL regression retains the original 383-byte 59-word packet test
and checks 1055 bytes with the 45-word image, including a 32-packet
maximum-length stream (672 bytes). GL shard 36 uses eight packets to bound
wall time; it does not claim the longer continuous stream was gate-tested.
No prior GDS or board artifact qualifies the enabled feature.

## Reviewed local verification

AUTONOMOUS_TX_GDS_SETUP_RESULTS.json binds final source/test inputs and raw
logs by SHA256. Full output stays under ignored runs/.

- Fresh model/RTL comparison: 3,767,611 primary edges plus 346,354 host-burst
  edges, 4,113,965 total. Disabled-core comparison against frozen pre-TX RTL
  and the deliberate mismatch negative control pass. Verilator 5.026/native
  GCC are recorded in the run manifest.
- Full Questa Intel Starter 2023.3 pin regression passes all legacy protocol
  checks plus both CRC16 images. Simulation completes at 199.7528 ms; compile
  and simulation summaries have zero errors/warnings. Harness deadlines now
  allow 220 ms for the embedded TX fixture and 240 ms for full completion.
- All eight new GL-interface shards pass independently on behavioral RTL,
  using the same defines and unparameterized top as GL. These are not mapped
  gate-level runs. scripts/questa_engine.py --shard reproduces them locally.
- All 135 software/model tests pass. Cached official Icarus 13 compiles the
  GL-interface shard and passes the standalone legacy FIFO edge simulation.
- Lint passes latch/multiple-driver error checks. The unused index diagnostic
  is gone. Two SYNCASYNCNET notices on active/rmii_active remain, confirmed in
  the frozen baseline. Filename suppression follows the official flow's
  existing convention; reset warnings were not suppressed. No zero-warning
  official lint result is claimed ahead of CI.
- Four Tcl constraint-scope/negative guards, actionlint, infrastructure and
  diff checks pass. Infrastructure/guard checks are distinct from design
  simulation or STA.

Earlier setup trials caught strict raw CRLF/LF hash rejection on attempted
vector reuse, native-executable redirection, a Python certificate-chain issue
and OpenSTA's Tcl source-context behavior. Fresh vectors, direct subprocess
capture, verified-certificate Git/PowerShell reads and a real Tcl interpreter
resolved those harness issues. Failed trials remain ignored and are not
used as pass evidence.

During review, the previous synthesis counter was corrected to include 927
synchronous-reset bits in each full-chip variant: 5315 disabled, 5769 enabled.
The net +454-bit cost, area and timing are unchanged. Updated reviewed
synthesis documents record the correction, and the future counter includes
both plain/asynchronous and synchronous-reset generic flop families.

## Push and acceptance

From PowerShell, the following publishes only the isolated task branch.
An explicit destination is used because this linked repository has no origin
remote configured:

```powershell
git -C "C:\Users\Lester\.codex\worktrees\autonomous-tx-gds\protocol-emulator-asic" push https://github.com/Davis-Lester/Protocol-Emulator-ASIC.git codex/autonomous-tx-gds
```

The push triggers the fresh GDS workflow and the repository's RTL/software
checks. Follow the [GDS workflow](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/workflows/gds.yaml).
GDS completion alone is insufficient: review the resolved source/tool/PDK
identities, placed/routed area and utilization, congestion, critical core
and reset paths, setup/hold at 20 ns across the official corners, zero
applicable fanout/slew/antenna/DRC violations, matching LVS, precheck, and all
31 gate-level shards. Preserve GDS_logs, tt_submission, precheck and GL
shard artifacts and complete job logs for review.

The previous unbuffered synthesis estimates miss 20 ns in both variants;
physical buffering, wire/clock overhead and final 8x4 fit are unresolved.
No new physical timing claim follows from this preparation. Nothing is
merged into main, and no GDS/Vivado/KV260 execution was launched locally.
AI assistance prepared the candidate/tests, performed local verification,
corrected register accounting and documented this handoff.
