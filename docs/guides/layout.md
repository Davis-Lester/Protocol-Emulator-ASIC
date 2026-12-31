# From a program bit to a physical cell

[Project](../../README.md) / [Documentation](../README.md) / Layout

The [main layout](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51979229600) occupies an 8 × 4 Tiny Tapeout macro on IHP CMOS5L. Its boundary measures 1,724.16 × 710.64 µm. Start with the routing, then follow a single bit of the program memory down to the devices that hold it.

![Overhead routing view of the protocol emulator](../images/renders/01-routed-chip.png)

## Where the program lives

A program has room for 64 instructions. Each is 24 bits wide. That gives 1,536 bits to remember while the engine runs. The implementation uses individual flip-flops. The cyan markers below show where those registers landed after placement.

![Placement of instruction registers, host data, queues and SPI control registers](../images/renders/03-annotated-logic-placement.png)

The dots mark register origins identified from the routed netlist and placement data. Logic and routing extend beyond those dots. For example, the 128 bits marked for host storage give the host 16 bytes of data independent of the program.

## Zoom into one bit

Both panels show the same 26 × 16 µm window around a flip-flop named `_34132_`. The left view shows the devices and contacts. The right adds wiring. Several nets can cross the same part of the layout because they use different layers.

![The same instruction-memory window with and without overlying metal](../images/renders/04-transistor-and-routing-detail.png)

## Separate the wiring

The exploded view separates four drawn metal layers so you can follow their patterns. The actual spacing is much smaller. The process also offers TopMetal1, which has no drawn geometry in this macro.

![Four metal layers separated vertically for illustration](../images/renders/02-exploded-metal-stack.png)

![Plan views at the same coordinates for M1, M2, M3 and M4](../images/renders/05-isolated-metal-layers.png)

## What the layout checks established

| Routed result | Value |
| --- | ---: |
| Clock period | 20 ns |
| Worst setup slack | +2.321 ns |
| Worst hold slack | +0.169 ns |
| Standard-cell utilization | 43.196% |
| Reported routing DRC errors, antenna violations and LVS errors | 0 each |

Setup checks that data arrives early enough before a sampling edge. Hold checks that it stays stable long enough afterward. Both margins are positive for the reported run. These figures come from routed timing analysis. Measurements on a fabricated part are still unavailable.

Dot generated these views from the [main GDS and placement data](../images/renders/render-provenance.json). The angled view uses illustrative lighting and thickness. The colors and vertical separation make layers easier to read. They do not describe the materials' appearance under a microscope.

**Source** · Run 51979229600, attempt 1, commit `38cb31e6b459d493d30bfd337c1a469901118155`. The [evidence guide](../COMPETITION.md#evidence-by-revision) explains why the earlier gate replay and this build have the same routed Verilog.
