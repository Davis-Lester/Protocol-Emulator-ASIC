# How the engine evolved

[Current documentation](../README.md) · [50 MHz instruction set](../ARCHITECTURE.md) · [Current layout](../guides/layout.md)

These records explain why features were added or removed. Pin assignments, clocks and build commands describe the revision under test. Use the [host guide](../guides/host.md) to program the current design.

| Design question | What changed | Original evidence |
| --- | --- | --- |
| Can a new program replace a hardware redesign? | The first engine used timed pin instructions to implement different buses. | [Original architecture](ARCHITECTURE.md) · [20 MHz examples](examples.md) |
| What happens while the program is busy? | An independent receiver samples the incoming bits. Software still has to empty the FIFO. | [Timed RX](TIMED_RX_INTEGRATION.md) · [Receiver limits](AUTONOMOUS_RX_ENVELOPE.md) |
| How can the chip reject bad packets? | The program counts bytes and checks a CRC before acting on the payload. | [First packet program](PACKET_RTL.md) · [Byte and CRC instructions](BYTE_PACKET_ISA.md) |
| Why remove fixed USB and Ethernet blocks? | The programmable engine recovered routing space and kept the same eight pins. | [Interface tradeoffs](USB_ETHERNET_REVIEW.md) · [Routed comparison](ENGINE_ONLY_GDS_REVIEW.md#routed-comparison) |
| How can UART and SPI overlap? | A program can submit SPI work and collect its result later. Unread results limit throughput. | [Full-duplex study](FULL_DUPLEX_STUDY.md) · [Queue build manifest](results/QUEUED_RELEASE.json) |
| How can a sensor change its pulse width without reloading code? | FOLD makes the delay depend on a data bit. | [Seven workloads](SEVEN_RC1.md) · [SENT](DYNAMIC_SENT.md) · [Timing alternatives](DATA_TIMING.md) · [FOLD design](MINIMAL_DELAY.md) · [RTL](FOLD_RTL.md) |
| How did the design meet the clock target and reduce host traffic? | A timing repair preserved instruction behavior. The host could then reuse the byte store for autonomous playback. | [Timing repair](FOLD_TIMING.md) · [Storage measurements](STORE_RTL.md#pin-measurements) |

## The first layout reuse test

The [I²C build](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/45094314290) and [PS/2 Echo build](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/46066892579) shared identical routed Verilog and OASIS. The 60-word Echo program added keyboard behavior on the earlier [frozen engine](../../config/frozen-engine.json). The gate test covered odd parity, ACK rejection, clock stalls, a delayed retry and receiving a subsequent scan code. Both builds used a 50 ns period. The [current design](../COMPETITION.md#evidence-by-revision) uses 20 ns.

## Earlier FPGA fixtures

The [receiver](KV260_AUTONOMOUS_RX.md) and [stress test](KV260_AUTONOMOUS_STRESS.md) exercised sampling and overload. The [packet fixture](KV260_PACKET.md) checked command handling and recovery. Job 2435 matched all 14 cases at 20.012 MHz, including 32 deliberately injected mismatches. The [variable-length fixture](KV260_BYTE_CRC.md) later exercised the 59-word CRC program. See [jobs 2442–2444](../evidence/README.md#fpga-tests) for the current design.

## Measurements and original reports

[Archived results](results/) contain numerical comparisons, program hashes and the [queue release manifest](results/QUEUED_RELEASE.json) for [run 51458209817](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51458209817). The separate queue-only workflow has been retired. Local home directories in archived logs use placeholders.

Individual FPGA job reports, rejected timing experiments and earlier release instructions remain in Git history. From a full checkout, list the original filenames or read a report without changing branches.

```sh
git ls-tree --name-only 4813b0f:docs/legacy
git show 4813b0f:docs/legacy/KV260_PACKET_JOB2435.md
```
