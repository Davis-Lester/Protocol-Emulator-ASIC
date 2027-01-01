# Design history

[Current documentation](../README.md) · [50 MHz instruction set](../ARCHITECTURE.md) · [Current layout](../guides/layout.md)

These reports describe the hardware or proposal at the time of each experiment. Their defaults, pin assignments, timing, build commands and next steps belong to that revision. In particular, an optional feature in a study may be enabled on the current chip.

| Design question | Original records |
| --- | --- |
| What did the first engine do? | [20 MHz architecture](ARCHITECTURE.md) · [Instruction tradeoffs](ISA_REVIEW.md) |
| How did the engine learn to sample independently? | [Packed serial](PACKED_SERIAL_GDS_REVIEW.md) · [Timed RX](TIMED_RX_INTEGRATION.md) · [Receiver limits](AUTONOMOUS_RX_ENVELOPE.md) |
| Why add packet instructions? | [Packet model](PACKET_ASSESSMENT.md) · [Variable lengths](VARIABLE_PACKET_STUDY.md) · [Byte and CRC operations](BYTE_PACKET_ISA.md) |
| Why remove fixed interfaces? | [USB and Ethernet costs](USB_RMII_COST_REVIEW.md) · [Routed comparison](ENGINE_ONLY_GDS_REVIEW.md#routed-comparison) |
| How did transfers start to overlap? | [Autonomous TX](AUTONOMOUS_TX_SPEC.md) · [Full duplex](FULL_DUPLEX_STUDY.md) · [Queued transfers](QUEUED_TRANSFER_RTL.md) |
| Why did timing closure take several iterations? | [Placement and buffering](QUEUED_PLACEMENT_BUFFERING.md) · [Routing detour](QUEUED_DETOUR_REMEDY.md) · [FOLD timing](FOLD_TIMING.md) |
| How did the chip gain programmable pulse lengths? | [Seven workloads](SEVEN_RC1.md) · [Dynamic SENT](DYNAMIC_SENT.md) · [Conditional delay](MINIMAL_DELAY.md) · [FOLD implementation](FOLD_RTL.md) |
| Why reuse the byte store? | [Storage transfer measurements](STORE_RTL.md#pin-measurements) · [Write timing](STORAGE_WRITE_TIMING.md) |

## The first layout reuse test

The [I²C build](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/45094314290) and [PS/2 Echo build](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/46066892579) shared identical routed Verilog and OASIS. The 60-word Echo program added keyboard behavior on the earlier [frozen engine](../../config/frozen-engine.json). The gate test covered odd parity, ACK rejection, clock stalls, a delayed retry and receiving a subsequent scan code. Both builds used a 50 ns period. The [current design](../COMPETITION.md#evidence-by-revision) uses 20 ns.

## Reproducing the queue baseline

The [queue build recipe](QUEUED_CLEAN_BUILD.md) and [release record](QUEUED_RELEASE.md) belong to the pre-FOLD design. Use them only for that revision.

## Reading old results

[Archived measurements](results/) preserve their original field names and revision identifiers. Local home directories in archived logs have been replaced with placeholders. Two files remain one level up because the software comparisons and release guard read them by path. [Seven workloads](../SEVEN_RC1_RESULTS.json), [dynamic SENT](results/DYNAMIC_SENT_RESULTS.json) and [data timing](results/DATA_TIMING_RESULTS.json) supply historical comparisons. The [queue manifest](../QUEUED_RELEASE.json) identifies an earlier physical baseline.
