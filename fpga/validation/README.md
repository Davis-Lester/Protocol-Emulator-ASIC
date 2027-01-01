# F5 attended validation

One build, one submission. Use a new directory on each build. Public
hardware base cd0ee558502e92863050afbb81aa2e70c6501ccb. The test fixture wraps this hardware. Verify all 11 protected ASIC inputs before
staging the six sources. The top selects FPGA synchronous reset plus
queue, FOLD and storage. Capability flags must be FF. The fixture uses
internal peers, a nominal 20 MHz engine clock and the board AXI host.
Wall-clock times scale by about 2.5 from the 50 MHz ASIC simulations.

F5 uploads timed input tokens before each batch and captures running,
output enable and driven-pin changes. It checks expected MISO on each
rising host clock, checks Tern lane ownership, counts faults and guards
against overflow. ARM checks every event and deliberately rejects one
changed state and one changed timestamp per batch. Batches independently
rearm and reset the engine. The invented and policy sequences each
remain selected and out of reset from their first through final load.

- invented uses the exact archived main-gate comparison for Kite, Rill
  and Tern. 256 bytes, 296 valid challenges with 40 timeout cases, 509
  shared-lane exchanges. Require 742605 clocks and 7205 changes.
- policy compares 56/64/56 words with malformed, valid and identical
  retry packets. Expect 32/16/32 SPI bytes, 270302 clocks, 1762 changes.
- tx and reset batches use gate windows 0 through 615. They include all
  request-bit mutations, bad stops and prefixes, lengths 1-16, duplicate
  and stale traffic, 128 scripted transactions in 288 attempts, three
  missed ACKs, seven STOP and seven reset cuts with replays. Channel
  loss and corruption are precomputed sender decisions. After restart
  a completed write can repeat. No durable exactly-once guarantee.
- gap exercises 40 malformed-prefix and recovery windows, including
  known losses. Matching a recorded failure boundary is intentional.
- mix uses RTL records for 64 legal instruction images, with eight
  extra STOP and eight extra reset trials before reload. Check 80 launches.

The harness partitions traffic to fit memory. Transaction partitions
start on a new sequence-01 boundary. Each partition gets fresh loader
setup. Input MISO on the emulated peripheral is high for transactions
because these programs discard readback. Reset cuts mask public pins
at the designated recorded clock. The FPGA fixture keeps ena high.
Deselect-only tests remain simulation evidence. No asynchronous reset
qualification or external electrical timing is implied.

## Reproduce locally

The original build used a site-specific transfer command. The included script prints the staging location and leaves transfer to the operator.
Its archive hash will differ from the historical job. The 24-file
comparison in the job report applies to the original F5 source bundle.
Reproduction requires the saved reference folders listed in vectors.py.
They are excluded from source control. A fresh checkout alone supports
the software checks in the [competition guide](../../docs/COMPETITION.md).


From the repository root run python scripts/check_fold_inputs.py --storage,
then python -m fpga.validation.prepare .. with UCRT64 Verilator 5.026
and g++ available. The parent directory supplies the exact evidence
files pinned by SHA-256 in vectors.py. The generated source archive
contains everything for ECE. The staging check reopens the archive,
compares hashes and tests the fixture with the same C++ comparison
code as the Linux driver. In a separate simulation the last expected
capability bit is deliberately wrong. Require rejection at clock 774.
No such injection is compiled into the AArch64 transport.

[Job 2444](../../docs/evidence/KV260_F5.md) passed attended validation and
artifact verification. Timing results apply to that build only.
