# KV260 reset and MMCM rebuild

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Work is isolated on local/kv260-reset-mmcm from 58629b8. Job 2434 and its
source branch remain unchanged. Local Codex owns implementation and local
verification; user/ECE owns Vivado and board execution.

## Reset change and contract

LUTAR-1 identified the combined rst_n/ena/armed request feeding asynchronous
reset pins on reset_pipe. A new top parameter FPGA_SYNC_RESET defaults to 0,
retaining the original asynchronous assertion and two-edge release path.
Only kv260_packet selects 1. That option samples the combined reset request
on the running engine clock; its release register Q then drives core reset.
No combinational request drives that pipe's asynchronous reset pins.
The board holds reset low for multiple clocks through existing host delays;
ena is fixed at 1. An unsampled reset pulse is ignored in FPGA mode. The
default path still responds to between-clock reset/deselection, requires
rearming with selected reset low and releases after two clocks.

The production top source gains this opt-in parameter; ASIC default behavior
is retained. No claim of new ASIC physical qualification is made for this
source revision. No GDS run is required for the FPGA-only experiment.

## MMCM assessment and constraints

The job 2434 report locates the PS BUFG_PS at BUFG_PS_X0Y81 / region X0Y3
and the MMCM at MMCM_X0Y3 / region X1Y3. Rather than guess a new site, the
packet-only XDC fixes this previously routed MMCM location. The PS buffer
output net uses ANY_CMT_COLUMN, which permits dedicated global clock routing
across columns. SAME_CMT_COLUMN would not describe these reported regions.
CLOCK_DEDICATED_ROUTE FALSE and methodology waivers are not used.
Object guards fail if device hierarchy/site changes. This is a K26 fixture
constraint, not a general FPGA or ASIC placement prescription.

Reference: [AMD UG949 dedicated clock routing](https://docs.amd.com/r/2022.2-English/ug949-vivado-design-methodology/Using-the-CLOCK_DEDICATED_ROUTE-Constraint?contentId=PvvJd1B5CtVlobKVlB6U6A).
[AMD reset guidance](https://docs.amd.com/r/en-US/ug1387-acap-hardware-ip-platform-dev-methodology/Synchronous-Reset-vs.-Asynchronous-Reset).

The routed guard now rejects LUTAR-1 and CLKC-56 as well as TIMING-2/4.
It exports fresh methodology, clocks and clock_utilization reports. Existing
clock ancestry/period and nonnegative setup/hold gates remain mandatory.
Actual acceptance requires inspecting routed timing, pulse width, DRC and
unconstrained endpoints and a fresh 14-case board run with new binary hashes.
Local tests cannot establish primitive mapping, routed legality or timing.

## Local verification

`python fpga/kv260/run_packet.py` runs the actual 14-case host/peer workload
and reset_tb.sv. The directed test checks the default asynchronous reset,
the opt-in synchronous path, between-edge pulses, held reset, two-clock
release, deselection and rearming. Tool versions, source commit/hashes,
commands, exits and logs are retained in ignored runs/kv260-packet-*.

Tcl command-double tests (control-flow/constraint intent, not EDA):

```sh
tclsh fpga/kv260/test_packet_clocks.tcl runs/clock-guard-test
tclsh fpga/kv260/test_packet_physical.tcl
python scripts/workflow.py check
```

There are eight methodology/clock cases and four physical-constraint cases.
Vivado is absent locally; ECE verification remains pending.

## Upload and rebuild

Updated bundle is copied to the primary project's runs/kv260-packet folder.
From that primary directory in Windows PowerShell:

```powershell
$bundle = '.\runs\kv260-packet\kv260-packet-src.tar.gz'
scp $bundle "${bundle}.sha256" davislester@linux.ece.ufl.edu:~/
```

On ece-lnx-03, preserve the old extraction and create a fresh build:

```bash
(
  set -e
  cd ~
  sha256sum -c kv260-packet-src.tar.gz.sha256
  work=$(mktemp -d ~/kv260-packet-reset-build.XXXXXX)
  tar -xzf kv260-packet-src.tar.gz -C "$work"
  cd "$work/kv260-packet-src"
  bash fpga/kv260/ece_packet.sh
)
```

Save the complete output and printed build path. Successful completion
transfers the executable, bitstream and matching SHA256SUMS together to
~/kv260-packet-submit on the headnode. If SCP fails, do not mix new files
with old checksums: transfer all three files together. Send build output
for review before the next board submission. Do not reuse job 2434 hashes.

When accepted, on the headnode:

```bash
(
  set -e
  set -o pipefail
  cd ~/kv260-packet-submit
  sha256sum -c SHA256SUMS
  kv-submit -s ./protocol_demo -b ./protocol_demo.bin 2>&1 | tee packet-job.log
)
```

Collect the new build using collect.py --job <new-job>, as in KV260_PACKET.md.
Keep the new archive, staged SHA256SUMS and job log in a distinct
runs/kv260-packet/hardware-checkpoint-<new-job>/ folder.


Local verification passed with Verilator 5.026 / GCC 14.2.0 in
runs/kv260-packet-mkytl5l8: all 14 packet cases, exactly 32 expected injected
mismatches, and the directed default/FPGA reset contract. Packet cycle
metrics remain identical to job 2434. Compiled HDL/C++ hashes match the
committed 70eee35 inputs. The later build-only adjustment marks the physical
XDC implementation-only and LATE, because OOC IP leaf cells are unavailable
during top synthesis. Eight clock guards, four physical guards, 111 Python
tests, structure and Bash syntax checks pass; logs are in
runs/reset-mmcm-checks. No new Vivado or board pass is claimed.
