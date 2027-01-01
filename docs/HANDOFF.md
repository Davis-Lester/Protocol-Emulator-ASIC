# Current design and evidence

The [50 MHz engine](ARCHITECTURE.md) is the storage build of the Protocol Emulator ASIC. The [ASIC top](../src/protocol_emulator.v) enables the serial, packet, byte/CRC, autonomous TX, queued SPI, FOLD and storage features. A capability read returns flags `FF`. Reset starts in the base decoder. The host selects ISA 2 before loading an extended program.

## Which hardware do the tests describe?

[Main layout 51979229600](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51979229600) was built from `38cb31e6b459d493d30bfd337c1a469901118155` for 8 × 4 tiles on IHP CMOS5L. Worst setup and hold margins were +2.321 ns and +0.169 ns. All 25 functional gate jobs and 10 prechecks passed. The [layout guide](guides/layout.md) explains the timing work.

The earlier candidate and main have matching routed Verilog. Later program tests reused that hardware. The [evidence table](COMPETITION.md#evidence-by-revision) identifies each build, archive and trace. The [software checks](SETUP.md#check-a-checkout) compare 11 physical inputs before applying those results to another checkout.

## What can someone reproduce?

- [Switch protocols](evidence/PROTOCOL_SWAP.md) on one selected instance, with a pause to reload.
- [Change retry behavior](evidence/TRANSACTION_GATE.md) without changing the pins or the hardware.
- [Run new wire formats](evidence/INVENTED_PROTOCOLS.md) on the routed netlist.
- [Compare FPGA results](evidence/README.md#fpga-tests) with simulation. Jobs 2442–2444 used internal peers on a separate FPGA clock. Neither the FPGA nor simulation establishes fabricated silicon or external electrical compatibility.

Local work covers programs, documentation, model and evidence review. The official Tiny Tapeout flow remains the physical reference. [Earlier revisions](legacy/README.md) used different clocks, feature sets and test fixtures.
