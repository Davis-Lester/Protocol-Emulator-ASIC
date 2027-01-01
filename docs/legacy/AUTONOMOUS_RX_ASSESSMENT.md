# Autonomous timed RX assessment

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Local Codex owns this assessment on local/autonomous-rx-assessment,
based on becd4f4. Its candidate instruction encodings exist in an isolated
software model. The public assembler and RTL retain their current interfaces.

## Branch consolidation

GitHub main resolved to c791d63dd34a3751fc3d2adf8ed65b70a4353415
through git ls-remote during review. It contains the USB merge.
The verified demo branch becd4f4 contains 34 subsequent commits from
the shared ancestor 1b980cb. These include Ethernet integration,
packed serial, fanout repair, independent timed RX and both hardware
checkpoint records.

Both local/serial-v2-physical at ad31a25 and local/serial-rx-integration
at e8286b5 are ancestors of local/serial-rx-profile-demo at becd4f4.
Merge the latest verified demo branch once to consolidate that history.
git merge-tree --write-tree main becd4f4 completed without conflicts,
producing tree 5797aff1ac42a8db3916ed7758c209884d7df35d.
The primary checkout contains unrelated local changes and an older local
main. Use the task worktree for publishing its branch, then a pull request
targeting main. Verify the remote branch head before merging.

The primary checkout and task worktrees use separate Git repositories.
The review imported the cached main object through a local bundle to
compare ancestry, and checked its ID against GitHub directly.

## Measured gap and proposed operations

The existing timed receiver has its own two-byte FIFO. SPI can drain it,
but instructions cannot read it. Existing equality branches inspect the
engine RX shifter. TXBIT and packed transmit use the TX shifter.

| Candidate instruction | Proposed model encoding | Behavior |
| --- | --- | --- |
| GET_TIMED_RX timeout | 0xE00002 OR timeout shifted left four | Wait for a timed FIFO byte, consume it into rx_shift, and advance PC |
| MOV_RX_TX | 0xE00006 | Copy rx_shift into tx_shift in one clock |

GET alone permits conditional fixed replies using the existing BRRX
and LOAD_TX. The copy additionally permits an arbitrary received byte
to be transmitted using TXBIT or a packed LATCH source. Both operations
reuse existing shifters. Program memory remains 64 words.

These encodings are reserved in the current v2 decoder. A production
implementation needs an advertised opt-in capability and assembly and
disassembly support. Availability must be checked before loading an image.
Old devices must reject images requiring these operations through the
host loader's capability check.

## Ownership and cycle contract

Add a stopped-only owner selection command, provisionally 0x11 with a
one-byte payload, zero for host and one for engine. Reset chooses host.
A successful change flushes any partial frame, queued bytes and error flags.
Reserve status bit five for engine ownership. The command and bit are
proposals pending RTL implementation.

Host-owned mode keeps existing SPI READ_TIMED_RX behavior. Engine-owned
mode rejects that command with BAD_STATE, while status remains readable.
This removes competing consumers. CONFIG_TIMED_RX retains the selected
owner. STOP, CLEAR, reset and deselection disable and flush the receiver.
The proposed explicit owner state returns to host on those events.
Natural HALT and instruction faults preserve ownership, queued data and
sticky receive errors for host inspection through status. Host recovery
uses STOP or CLEAR before rearming.

GET_TIMED_RX tests pre-edge FIFO occupancy. With available data, it loads
the oldest byte into rx_shift and retires in one clock. It does not alter
the packed parity accumulator. A completing frame cannot bypass an empty
FIFO on the same edge. A full FIFO may accept a completing frame when GET
consumes its head on that edge. STOP suppresses instruction consumption.

Timeout zero waits indefinitely. A nonzero timeout counts empty execution
edges and faults with RX_TIMEOUT on the last unsuccessful edge. An
already queued byte succeeds on that edge. Disabled or host-owned receive
is an illegal instruction condition. GET observes sticky framing and
overrun before accepting data and traps with provisional codes 0x81 and
0x82 respectively, preserving the queue. The program releases outputs on
fault. Error reporting and partial frame handling require RTL comparison.

## Workload and model results

Run python -m experiments.serial_rx.autonomous from the repository root.
The saved result includes source hashes and the source commit under
runs/autonomous-rx/results.json.

Both workloads use 174 clocks per UART bit and the existing two-stage
input synchronizer at a nominal 20 MHz. An independent input schedule
sends A5, 11 and A5 with 260 idle clocks after each full frame.
Every modeled TX output and enable is checked during each reply.

| Program | Words | Expected replies | Host FIFO operations during execution |
| --- | ---: | --- | ---: |
| Conditional fixed reply | 16 | 5A, EE, 5A | 0 |
| Conditional dynamic echo | 16 | A5, EE, A5 | 0 |

Replies begin five clocks after enqueue for A5 and six clocks for the
other command, or 250–300 ns at 20 MHz. This measures from the receiver's
stop-bit sample and enqueue, which occurs before the complete stop-bit
interval ends. It is a modeled latency on separate TX/RX pins.

Directed checks cover exact timeout, exclusive ownership, framing failure,
CLEAR, host-mode readback, STOP, reset, no empty bypass, and a full FIFO
simultaneous pop/push. The model reuses SerialEngine and TimedReceiver.
It is insufficient evidence of RTL behavior, mapped area, routed timing,
clock tolerance or external interoperability.

## Recommendation and implementation gate

Implement GET_TIMED_RX first with explicit ownership and capability
discovery. Add MOV_RX_TX in the same bounded experiment because the
dynamic echo exercises it directly. Differentially compare the model
and RTL on ordinary and coincident FIFO events, rejected host reads,
timeouts, disabled configurations, overflow, framing failures, abort and
reset. Measure mapped area against a65ecd9 before selecting the candidate.

Then add an independent serial peer to a KV260 fixture for autonomous
command/reply tests and sweep request timing and host inactivity. This
will require a new FPGA bitstream. The job 1847/1848 fixture's input paths
provide loopback but cannot independently issue arbitrary external requests
while the engine is producing replies. After RTL verification, run the
official GDS, corner fanout, precheck and gate-level suite.
