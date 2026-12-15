# Add verified KV260 programmable packet demonstration

Adds an independent UART packet peer and checker for the 35-word programmable
command/reply engine already merged by PR #12. The demo checks both reply
bytes, malformed/incomplete traffic recovery, receive pressure, baud offsets,
and command-program reload on the same bitstream without ASIC reset.

The packet FPGA fixture opts into synchronous reset-request sampling through
FPGA_SYNC_RESET=1. Its default is 0, preserving the ASIC asynchronous reset
path. Packet-only clock configuration retains PS clock ancestry and fixes
MMCM placement/dedicated routing; routed methodology guards reject the four
previous clock/reset/placement findings. Packaging and checkpoint collection
preserve source identity, generated vectors, constraints and binary hashes.

Validation:
- Reviewed KV260 job 2435 on kv260-18, source b076d02: all 14 cases match
  simulation, including 32 intentional checker errors; source/archive and
  submitted binary hashes verified. See docs/KV260_PACKET_JOB2435.md.
- Vivado 2025.2.1: setup/hold/pulse slack +40.472/+0.014/+2.000 ns; zero
  failing or unconstrained internal endpoints; fresh methodology and routed
  DRC both have zero findings. LUTAR-1, CLKC-56 and TIMING-2/4 are gone.
- Local behavioral packet regression and directed default/FPGA reset tests
  passed on the reviewed implementation. Integration executable sources
  are byte-identical to reviewed 5532640; no new board run is claimed.
- On integration: 111 software tests, eight clock guard tests, four physical
  guard tests, Bash syntax and repository structure checks pass. Structure
  and Tcl command-double tests are not RTL/physical design verification.

Scope and limits: this demonstrates internal FPGA digital behavior, not
external electrical tolerance or new ASIC physical qualification. The top
source adds a default-disabled FPGA option; normal PR RTL/GDS CI should still
run against this exact integration commit before merge. Job 2435 remains
associated with b076d02. No raw generated artifacts or PDKs are committed.

Base: main 8e42734c3ae1bf53428b139834d2e934cd2437f7. PR #12 is already merged;
this PR contains the subsequent FPGA work and reviewed hardware evidence.
Create as a draft after pushing local/kv260-integration. AI contributions
and execution ownership are recorded in docs/HANDOFF.md and linked reviews.
