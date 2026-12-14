# Autonomous RX KV260 stress handoff

Local Codex owns `local/kv260-autonomous-stress`, based on `9477a59`.
The new `stress` build profile uses an independent FPGA UART source and
center-sampling reply checker around the unchanged production top. This
measures sustained programmable replies and recovery, advancing the
post-fabrication programmability goal without adding ASIC hardware.

## Acceptance

The Arm executable runs 21 cases on one bitstream. Only the first case
resets the ASIC. All subsequent cases STOP/CLEAR and reload the same
unconditional echo image; they do not reset the ASIC. Scenario 8 provides
a short 64-byte recovery stream. No SPI commands are issued while each
source stream and checker are active. The host polls fixture status only.

| Workload | Cases and expected result |
| --- | --- |
| Long varied-payload streams | Four 2,000-frame cases, 25-clock gaps; exact replies, no fault |
| Tight service interval | 2,000 frames with three-clock gaps; exact replies |
| Saturation | 2,000 back-to-back requests; overflow 0x82, fewer replies, then clean recovery |
| Sender baud offset | 168- and 181-clock bits, three launch offsets each, 2,000 frames each with 200-clock gaps; exact replies |
| Bad stop and recovery | Three bad-stop cases; framing fault 0x81 and no reply, each followed by 64 clean echoes |
| Checker negative control | Corrupt a sampled reply bit; checker must detect errors, then clean 64-byte recovery |

Total offered traffic is 24,387 frames. Payloads start A5, 00, FF, 55, AA,
then use a deterministic index-derived pattern. Sender offsets relative
to the configured 174-clock receiver bit time are +3.571% and -3.867%.
Launch offsets are 0, 23, 69 and 161 whole engine clocks as applicable;
these are not fractional-cycle asynchronous phase coverage. Scenario 1
is reserved and is not part of the executable's case list.

The peer shares the engine's nominal 20 MHz FPGA clock. Different integer
bit periods exercise digital rate mismatch, but do not establish external
oscillator, analog metastability, pad, board, jitter or electrical tolerance.
No cables or external peripherals are required. This is unconditional
echo; the original conditional reply program has a different service cost.
Faulted saturation cases are checked for the expected fault and recovery,
not guaranteed delivery of every offered byte.

Fixture signature is 9. Control bits [2:0] are SPI, bit 3 ASIC reset
release, bit 4 peer enable, bit 5 checker injection, [9:6] scenario,
[12:10] launch offset times 23 clocks, [15:14] observation page.
Observation [7] is done, [6] checker error and [4:0] the ASIC status pins.
Pages 1/2/3 expose sent/reply/mismatch counters in [23:8]; page 0 exposes
the divided clock count in [27:16]. Completion waits 20,000 engine clocks
after the last request before declaring done.

## Local verification

Run `python fpga/kv260/run_stress.py` from this checkout using the established
Windows native Verilator/GCC environment. It builds and runs the actual
host executable against `kv260_stress`, saves versions, commands, exit
statuses, source hashes and full logs under ignored `runs/kv260-stress-*`,
and requires all 21 case markers plus the final PASS marker.

The initial local simulation passed all 21 cases. Saturation returned 1,160
complete replies and fault 0x82; bad stops produced 0x81; injection produced
64 detected mismatches; subsequent recovery cases passed. The final-source repeat in `runs/kv260-stress-7cp9074q` also passed all
21 cases using Verilator 5.026 and GCC 14.2. All compiled RTL, fixture,
host, program-generation and runner hashes match the current source.
Infrastructure checks passed. Local Bash syntax checks were blocked
before startup by the sandbox denying MSYS named-object creation; the
ECE shell scripts and Vivado flow remain unexecuted here. No Vivado or physical board result
is claimed until the user supplies those reports and job output.

## PowerShell: upload

From the main Windows project directory, with UF VPN connected:

```powershell
$bundle = ".\runs\kv260-autonomous-stress\runs\kv260-autonomous-stress-src.tar.gz"
scp $bundle "${bundle}.sha256" davislester@linux.ece.ufl.edu:~/
```

The bundle is generated after committing this branch with
`python fpga/kv260/package_stress.py`. Its outer checksum file uses LF
line endings. The internal manifest records all transported source files;
SOURCE_REVISION records the committed source identity. No installed tools,
PDKs, generated builds or credentials are included.

## ECE compute server: build and transfer

Use the university-supported Vivado compute host, as for previous builds.
Do not run this build on the KV260 headnode.

```bash
(
  set -e
  cd ~
  sha256sum -c kv260-autonomous-stress-src.tar.gz.sha256
  work=$(mktemp -d ~/kv260-stress-build.XXXXXX)
  tar -xzf kv260-autonomous-stress-src.tar.gz -C "$work"
  cd "$work/kv260-autonomous-stress-src"
  bash fpga/kv260/ece_stress.sh
)
```

This verifies the internal manifest, sources `/apps/reconfig/enable`, builds
the AArch64 executable and routed bitstream, checks Vivado max/min timing,
and transfers the three submission files to `~/kv260-stress-submit` on the
headnode. Enter your normal password when SCP requests it. Preserve the
printed build path for collection. No GitHub push or ASIC GDS run is needed.

## Headnode: submit

```bash
cd ~/kv260-stress-submit
set -o pipefail
sha256sum -c SHA256SUMS &&
  kv-submit -s ./protocol_demo -b ./protocol_demo.bin 2>&1 | tee stress-job.log
cat SHA256SUMS
```

Acceptance requires all 21 case PASS lines and:

```text
PASS KV260 autonomous RX stress and recovery
```

Overflow 0x82 and bad-stop 0x81 in their designated cases are expected.
Injected mismatches are expected only for the explicit checker test.
Any `FAIL`, missing completion marker, or failed build/timing check blocks
qualification. Send the complete job output and both binary hashes.

## Collect checkpoint after the board run

On the ECE compute server, change to the extracted source directory printed
by the build. Then run:

```bash
read -r -p 'Completed KV260 job number: ' job
builds=(runs/kv260-build-*)
test "${#builds[@]}" -eq 1 &&
  python3 fpga/kv260/collect.py "${builds[0]}" --job "$job" \
    --output "$HOME/kv260-job-${job}-build.tar.gz"
```

Download that archive and the headnode's `stress-job.log` to
`runs/kv260-autonomous-stress/runs/hardware-checkpoint-<job>/` on Windows.
Keep the headnode SHA256SUMS for association with the collected binaries.
The collector verifies archive payloads but cannot establish board job
association without comparing the submitted hashes and job log.
