# Protocol Emulator documentation

[Project](../README.md) · [Pinout](info.md) · [Instruction set](ARCHITECTURE.md) · [Host SPI](guides/host.md) · [Tech stack](TECH_STACK.md) · [Results](COMPETITION.md)

**Start with [the engine](guides/engine.md)** to see how adding two instructions turns a UART responder into a UART-to-SPI bridge. Both programs run on the same 50 MHz design. The host changes the program through a dedicated SPI port, leaving all eight programmable pins available.

## Use the chip

| Question | Guide |
| --- | --- |
| How do I know the chip is alive? | [Wire the host and generate a 400 ns pulse](info.md) |
| How do I write a program? | [Instructions, clock counts and fault codes](ARCHITECTURE.md) · [Assembler](../tools/README.md) |
| How do I update a sensor value without reloading the code? | [Upload and replay a byte list](guides/host.md#replace-data-without-changing-instructions) |
| Which pins does my device need? | [Wiring and protocol examples](guides/examples.md) · [Program library](../programs/README.md) |
| How can I try it without hardware? | [Run the model and read a trace](SETUP.md) |

## See the same hardware do different jobs

- [Switch from SENT to NEC to a serial bridge and back](evidence/PROTOCOL_SWAP.md). The trace shows the pauses for loading and the SPI activity during the UART reply.
- [Add three invented protocols after routing](evidence/INVENTED_PROTOCOLS.md). The peers check timing, direction changes and recovery.
- [Handle a lost reply](evidence/TRANSACTION_GATE.md). Compare two programs that receive an identical retry and decide whether to repeat the write.
- [Explore the physical layout](guides/layout.md). See where the instructions live, why two fixed interfaces came out and how the design reached 50 MHz.
- [Build a custom cell](guides/custom-macros.md). Follow two transistors from schematic through layout, extraction and timing, then see why instruction memory was the larger design question.

## Check the evidence

[Measured results](COMPETITION.md) identifies the routed design and separates simulation from FPGA tests. The [test records](evidence/README.md) give exact workloads, reproduction commands and limits. The [design history](legacy/README.md) covers earlier chips and experiments. Use the instruction set above for the current chip.
