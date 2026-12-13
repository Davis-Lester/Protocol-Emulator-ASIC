# Project goals and architecture decision guide

## Primary objective

Build a competitive, open-source Protocol Emulator ASIC whose fabricated
hardware can be reprogrammed for new protocols within documented timing,
memory and I/O limits. The user's goals are to win fabrication support,
gain hands-on ASIC and FPGA experience, and produce a strong engineering
project for their resume. Winning is uncertain. Decisions should maximize
the evidence for architectural flexibility and correctness.

The supplied competition FAQ makes flexibility the main judging
consideration and assigns no numerical weighting. Demonstrated protocols,
distinctive functionality, design and verification methods, and a clear,
reproducible write-up also matter. Architecture development remains active.
Documentation should support that work as it progresses.

Source is the user-supplied announcement and FAQ in
[Pasted text(5).txt](https://chatgpt.com/library?file_id=libfile_3b851326253881919b4219651183878d&account_id=personal).

## What the chip should demonstrate

- Load a new protocol program after the RTL and hardware are frozen.
  Establish the frozen identity through source, bitstream or routed
  artifact hashes, then verify the new behavior against an independent peer.
- Let programs control meaningful behavior, including timing, framing,
  output direction, sampling, turnaround, timeouts and decisions on received data.
- Provide useful, measured performance. Record sustained throughput,
  response latency, clock tolerance and host-service limits for the supported workload.
- Handle malformed traffic, FIFO pressure, reset, abort, bus release and
  recovery predictably. Combine independent protocol checks, model/RTL
  comparison, FPGA demonstrations, gate-level simulation and the official physical flow.
- Supply an assembler or equivalent toolchain, runnable programs, loading
  instructions and a clear description of operating limits.

A focused set of varied protocols can demonstrate reuse. A different
timing or framing profile can also provide useful evidence when it runs
through the same programmable mechanisms and is independently checked.

## Architecture priorities under consideration

Investigate a configurable serial-transfer operation and branches on captured
data or flags first. Assess whether they reduce program and host overhead
across existing protocols and enable new behavior. Define exact cycle
semantics, FIFO ownership, error behavior and compatibility before RTL work.

Then assess independent transmit/receive execution, event scheduling, and
storage capacity using the workloads that need them. Additional execution
contexts, autonomous operations, larger memories and SRAM each introduce
area, integration or timing costs that require measurement.

Favor hardware mechanisms that support several protocol profiles.
Programmable shifting, sampling/launch events, timers, encoding and CRC
assistance are candidates. Software must have enough control to demonstrate
new behavior, and time-critical paths must meet explicit deadlines.

## USB and Ethernet decision

The current dedicated USB and RMII implementations provide checked reference
behavior and FPGA demonstrations. Their final silicon inclusion is open.

Compare retaining them, replacing selected functions with reusable
programmable assistance, and removing them. Measure which programmable
behaviors, response deadlines, area and verification costs each option provides.
The competition values on-chip encoding, CRC and clock recovery in these
stretch goals, alongside its primary flexibility goal.

Changing USB report bytes or Ethernet payload bytes demonstrates application
data control. Adding programmable framing, timing or protocol decisions
demonstrates a broader capability. Configurable USB descriptors alone address
a narrower part of the architecture objective.

## How to choose the next task

Before recommending a next step or starting a substantial feature, consult
this guide and the latest handoff and artifact evidence. State briefly how
the task advances the project goal. A task may enable new programmable
behavior, remove a measured bottleneck, validate correctness, or establish
physical feasibility.

For an architecture proposal, record the following as appropriate.

| Question | Evidence to seek |
| --- | --- |
| What can users change after fabrication? | Programs, host commands, configuration fields and a new behavior they enable |
| Which workloads reuse the mechanism? | Existing and proposed protocol profiles with independent checkers |
| What does it cost? | Program words, registers, buffers, mapped area and routed overhead |
| What performance does it achieve? | Cycle budgets, response deadlines, sustained throughput and sampling limits |
| What is still uncertain? | Explicit unmeasured assumptions and a bounded experiment to test them |
| What determines the decision? | Comparative results and acceptance criteria |

Use synthesis early and routed checks at useful decision points. Layout
colors provide a visual clue about placement density. Placement utilization,
routing congestion, timing, clock-tree and repair-cell overhead determine
usable headroom. Preserve working checkpoints so experiments have a
reproducible comparison point.

Protocol count, maximum clock rate and visually unused area are individual
measurements. Judge them together with programmability, practical utility,
correctness and the available area budget. Custom layout is worthwhile when
it advances those goals with measured benefit.

## Current evidence and limits

The shared engine runs UART, peripheral SPI, I²C, JTAG, SWD and PS/2 from
program images. PS/2 Echo has especially clear historical evidence of a new
program on the same routed hardware as the I²C baseline.

USB and Ethernet currently use dedicated blocks selected at reset.
Their internal FPGA demonstrations passed. External cable interoperability
requires separate hardware evidence. ASIC qualification must be associated
with the exact source commit, particularly after the Ethernet reset repair.

This section is orientation. Read the latest handoff and reports before
reporting current qualification or deciding the next task. The detailed
protocol matrix is in docs/PROGRAMMABILITY_AUDIT.md on
local/programmability-audit. Working checkpoints and audit history remain
useful even while the final architecture changes.
