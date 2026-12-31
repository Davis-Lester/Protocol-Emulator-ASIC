# Protocol Emulator documentation

[Project overview](../README.md) · [Pinout](info.md) · [Measured results](COMPETITION.md) · [Layout gallery](guides/layout.md)

The current design uses a single programmable engine. A host loads instructions and data over SPI. The program controls eight digital pins. The layout targets 50 MHz, while many early examples and the FPGA demonstrations run at 20 MHz.

## Start with a question

| I want to… | Read | Try |
| --- | --- | --- |
| See how two instructions change a protocol | [Engine architecture and limits](guides/engine.md) | [Bridge source](../programs/crc16_forward_spi.asm) |
| Load a program from my own host | [Pins and command framing](info.md) | [Host helpers](../tools/README.md) |
| Talk to an existing peripheral | [Protocol examples](guides/examples.md) | [Assembly library](../programs/) |
| Switch protocols without a reset | [Four runs on one engine](PROTOCOL_SWAP.md) | [Recorded pin transitions](images/diagrams/protocol-swap.svg) |
| Design a custom wire format | [Kite, Rill and Tern](INVENTED_PROTOCOLS.md) | [Wire contracts](../experiments/invented/SPEC.md) |
| See what happens after a lost reply | [Retry demonstration](TRANSACTION_GATE.md) | [Sender and recovery rules](TRANSACTIONS.md) |
| Inspect the physical implementation | [Layout gallery](guides/layout.md) | [Physical source and hashes](COMPETITION.md#evidence-by-revision) |

## Instruction reference

Start with the [assembler](../tools/README.md) and [base instruction set](ARCHITECTURE.md). The implementation reports its enabled extensions through the host capability byte. The storage build reports `FF`. Earlier design notes describe the defaults when each feature was introduced.

| Feature | What it lets a program do |
| --- | --- |
| [Timed receive](TIMED_RX_PROFILE_DEMO.md) | Sample a serial input on a configured schedule. |
| [Byte storage and CRC](BYTE_PACKET_ISA.md) | Count payload bytes and check a packet before replying. |
| [Autonomous transmit](AUTONOMOUS_TX_SPEC.md) | Queue bytes and continue executing while hardware sends them. |
| [Queued transfers](QUEUED_TRANSFER_RTL.md) | Start SPI work, handle events and read completions later. |
| [FOLD](FOLD_RTL.md) | Turn bits from a changing value into timed output. |
| [Host storage](STORE_RTL.md) | Replace up to 16 data bytes while stopped and play them once or cyclically. |

The [ASIC top](../src/protocol_emulator.v) selects the active features. The [core](../src/protocol_core.v) implements the instruction decoder. The [input manifest](../scripts/store_inputs.json) identifies the 11 files used to check hardware identity.

## How the results were measured

- **Software** · [Model guide](../model/README.md), [tests](../verification/README.md) and [reproduction commands](COMPETITION.md#reproduce-without-an-eda-installation).
- **RTL** · [Pin-level tests](../test/README.md), [instruction combinations](PROGRAM_COMBINATIONS.md) and [packet interruptions](TRANSACTION_RTL.md).
- **Functional gates** · [Protocol switching](PROTOCOL_SWAP.md), [retry behavior](TRANSACTION_GATE.md) and [invented wire formats](INVENTED_PROTOCOLS.md). These simulations use a routed netlist without delay annotation.
- **FPGA** · [CRC rejection](KV260_FULL_CRC.md), [program switching](KV260_SWAP.md) and [28-batch validation](KV260_F5.md). Internal peers supplied the signals.
- **Physical design** · [Measured margins and build identities](COMPETITION.md#evidence-by-revision). Static timing analysis covers the routed design.

## Earlier designs and research

The reports below explain how the design evolved. Their clocks, pin maps and hardware features apply to the revisions named in each report.

| Topic | Selected records |
| --- | --- |
| First packet responder | [35-word implementation](PACKET_RTL.md) · [Physical study](PACKET_PHYSICAL.md) |
| Serial and storage tradeoffs | [Variable-length packets](VARIABLE_PACKET_STUDY.md) · [TX timing](AUTONOMOUS_TX_TIMING.md) · [Storage writes](STORAGE_WRITE_TIMING.md) |
| Earlier hardware | [Programmability audit](PROGRAMMABILITY_AUDIT.md) · [USB and Ethernet costs](USB_RMII_COST_REVIEW.md) · [Engine-only design](ENGINE_ONLY.md) |
| Timing closure | [Placement and buffering](QUEUED_PLACEMENT_BUFFERING.md) · [Physical verification](QUEUED_PHYSICAL_VERIFICATION.md) · [FOLD timing](FOLD_TIMING.md) |
| Protocol studies | [Seven-protocol benchmark](SEVEN_RC1.md) · [Dynamic SENT](DYNAMIC_SENT.md) · [Data-dependent timing](DATA_TIMING.md) |

For tool installation see [environment setup](SETUP.md). The original research reports remain at their original paths for reproducibility.
