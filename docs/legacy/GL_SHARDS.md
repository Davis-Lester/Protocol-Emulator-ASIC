# Gate-level regression shards

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Local Codex, 2026-12-17, isolated branch `codex/gl-shards`.
The purpose is to complete functional verification of the programmable
byte/CRC extension against the already routed hardware.

## Timeout diagnosis

The authenticated log for run 49908870651, job 153908242670, shows Icarus
compilation completed and cocotb started `test.test_engine_pins` at
2026-12-16 23:48:19 UTC. The job cancelled the running vvp process near
05:48 UTC after the six-hour limit. It emitted no assertion-failure message
between test startup and cancellation. No completed results.xml exists.
Complete waveform data blocks reach 153.667825 ms (FST timescale -12),
about 80% of the 192.484303054 ms known full-suite endpoint. The global
waveform end-time field was unfinalized, so this conclusion uses completed
value-change blocks, interpreted against the public libfst implementation.
This establishes simulation progress and runtime exhaustion, without
establishing which check was executing at cancellation. The original test simulates two routed DUTs
concurrently and dumps the complete hierarchy to FST. The uploaded results
archive is 142,757,445 bytes. No functional pass is inferred from a timeout.

The raw log was initially unavailable through public access. Following the
user's explicit authorization, local Codex used existing sign-in access for
this GL log only. Credentials were neither displayed nor stored in results.

## Job map and retained checks

| Shard | Checks |
| --- | --- |
| 0 | Reset/mode contract, asynchronous host, loading/abort/error cases, pulse, UART TX/RX, FIFO bursts |
| 1 | SPI modes |
| 2 | I2C rates, NACK, repeated START and stretching |
| 3 | JTAG and independent Python TAP scoreboard |
| 4 | PS/2 keyboard RX |
| 5 | PS/2 echo |
| 6 | SWD/SWJ and independent Python DPIDR scoreboard |
| 7 | Packed serial |
| 8 | Timed RX |
| 9 | Autonomous RX |
| 10 | Fixed packet reply |
| 11 | RMII and USB priority |
| 12..16 | All five original USB trace scenarios |
| 20 | CRC lengths 0..8, 81 reply bytes |
| 21 | CRC lengths 9..16, 140 reply bytes |
| 22 | Both bad-CRC bytes, invalid length, recovery, 21 reply bytes |
| 23 | All eight bad-stop positions and recovery, 64 reply bytes |
| 24 | All seven truncated prefixes and recovery, 56 reply bytes |
| 25 | STOP/restart, live reply deselection/reset and invalidated image, 21 reply bytes |

The CRC counts total 383. Each CRC shard enforces its exact count and retains
its independent UART receiver and CRC checker. USB shards partition the
original trace at reset markers, retain every word and report updates, and
check one scenario each. The total remains 10,745 words. Pulse, UART and FIFO
Python scoreboards run in shard 0. The default unsharded suite remains
available and retains the original task sequence and concurrent CRC test.
Shards start independently from reset; they do not preserve state between
separate jobs. Recovery sequences within each test remain intact.

Each shard elaborates one routed DUT. Unused engine/CRC DUT instances are
excluded at elaboration. Full-hierarchy waveform dumping is disabled for
shards, while checks, logs and scoreboard traces remain. No protocol waits,
bit periods, CRC computations, timeouts or hardware are shortened or changed.

## Reuse and CI behavior

Pushes to `codex/gl-shards` run the new GL workflow against `tt_submission`
from successful GDS run 49908870651. They skip a fresh GDS build. The archive
SHA256 is `cd588859e256c353689d25ca148492a0d08c950ef140107bd8115a835642847b`.
Its source manifest identifies `6800afc333e3424c80d0d605959d00e01c55f9e8`.
The routed netlist SHA256 is
`0a809289f0279d087e178ad626a712bd5cfafc62e4c3d9603d22ebce0178e7d5`.

The artifact is downloaded into a separate directory, preserving the current
checkout for identity checking. The artifact guard compares current `src/` and `info.yaml` against the
artifact's source commit, checks the PDK identity and requires exactly one
netlist. These paths cover the current production RTL, physical config and
constraints; extend the guard if future physical dependencies live elsewhere.
Physical changes fail the guard and require a new GDS run. No live database
is copied or modified. A netlist hash/manifest record is uploaded per job.

The reusable matrix follows the official GL action's Icarus 13.0, functional
models, cocotb and pinned CMOS5L PDK setup. It checks results.xml explicitly,
uses unique artifacts, keeps other shards running on a failure, and limits
concurrency to four jobs. Each job has a 350-minute timeout. The standard GDS
workflow calls the same matrix using its own newly generated artifact for
future physical runs. The Tiny Tapeout GDS action and physical settings stay
authoritative. Workflow dispatch can also select a source run ID.

## Verification and remaining qualification

All 23 routed shards pass locally in the final serial run. Their CRC and
USB totals match the original suite. Representative engine, USB and CRC
configurations compile with Icarus 13.0; CRC shard 20 also completes its
81-byte RTL test with the start/done interface under Icarus. All 117
software tests, actionlint workflow checks and infrastructure checks pass.
The default full RTL entry point also passes in runs/questa-engine-t2a7_1lb,
including all 383 CRC reply bytes and all independent scoreboards, with
zero compile/simulation errors or warnings.

Commands, hashes and reviewed local results are recorded in
GL_SHARDS_RESULTS.json. Full logs and downloaded tools/PDK models stay in
ignored runs/gl-shards/. Local functional gate-level tests use Questa Intel
Starter 2023.3 with the exact routed netlist and PDK functional models. Timing
is supplied by the separately successful physical run, without local SDF.
Icarus representative compilation and default RTL testing are recorded
separately. Local parallel Questa attempts hit the one-session license limit;
remaining checks were serialized and those errors are not functional passes.

CI wall time for the new matrix is unmeasured. Completion under GitHub's
limit requires the pushed run to finish. A local Questa pass does not replace
that Icarus/cocotb evidence. Local Codex owns this branch, testbench/CI changes
and local execution. GitHub CI owns the next matrix execution after the user
pushes. AI assistance performed log analysis, coverage partitioning,
implementation, verification and this handoff. No KV260 run is needed.

## Completed sharded GL qualification

Run 50156142269 at a203360 passes all 23 Icarus/cocotb GL jobs. Every XML
result, pass marker, archive digest and identical netlist identity was
inspected. Totals remain 383 CRC reply bytes and 10,745 USB trace words.
Longest job: 37 minutes 59 seconds. This resolves the CI runtime blocker.
The reused physical source is 6800afc from successful GDS run 49908870651,
whose GDS, precheck and fanout jobs passed. Qualification applies to that
production source with the a203360 harness. No merge or hardware run was
performed. Local Codex reviewed evidence and updated the handoff with AI
assistance. See GL_SHARDS_CI_RESULTS.json for the artifact record.
