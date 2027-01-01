# Inside the routed ASIC

[Project](../../README.md) / [Documentation](../README.md) / Layout

The [main layout](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51979229600) contains **403,288 transistors** in an 8 × 4 Tiny Tapeout macro on IHP CMOS5L. Its boundary measures 1,724.16 × 710.64 µm. The design fits 36,320 standard cells and about **1.56 meters of routed wiring** inside that footprint.

![Overhead routing view of the protocol emulator](../images/renders/01-routed-chip.png)

## What the layout checks established

**The final design met its 20 ns clock period at all three timing corners.** The flow produced GDS, a second layout format called OASIS, a routed Verilog netlist and extracted wire data. All 25 functional gate jobs and all 10 Tiny Tapeout prechecks passed.

| Physical check | Result | What it tells us |
| --- | ---: | --- |
| Routing and Magic design-rule checks | 0 errors each | The checked shapes and spacing passed the layout rules. |
| Layout versus schematic (LVS) | 0 errors | The circuit extracted from the layout matched the reference circuit. |
| Antenna checks | 0 violating nets | No checked net exceeded the fabrication antenna limits. |
| Maximum fanout | 0 violations | The number of loads on each checked driver stayed within its limit. |

The same circuit behaves differently with manufacturing variation, voltage and temperature. A **corner** is one combination of those conditions. Setup slack measures how early data arrives before its deadline. Hold slack measures how long the data stays stable beyond the required interval.

| Timing corner | Voltage | Temperature | Worst setup | Worst hold |
| --- | ---: | ---: | ---: | ---: |
| Slow | 1.08 V | 125 °C | **+2.321 ns** | +0.747 ns |
| Typical | 1.20 V | 25 °C | +8.872 ns | +0.374 ns |
| Fast | 1.32 V | −40 °C | +12.061 ns | **+0.169 ns** |

The slow corner set the setup limit. The fast corner set the hold limit. Total negative slack was zero for both checks. These are extracted static timing results at 50 MHz. Functional gate tests checked behavior without delay annotation. [FPGA measurements](../evidence/KV260_F5.md) cover a separate implementation.

[Area budget](#why-stop-at-43-percent-utilization) · [Where the program lives](#where-the-program-lives) · [USB and Ethernet](#why-usb-and-ethernet-came-out) · [Timing repair](#how-a-passing-path-missed-its-deadline) · [Final critical path](#the-final-critical-path)

## Why stop at 43 percent utilization?

The final design uses **521,885 µm² of standard cells**, or **43.196% of the core area**. The 8 × 4 tile allocation fixes the outer boundary. Inside that boundary, the placement tools can spread cells apart to give wiring and timing buffers room. The remaining percentage does not translate directly into space for another block.

The design already meets the goals for this version. A host can replace a program, change its data independently and run two serial interfaces at once. The [three protocols written after layout](../evidence/INVENTED_PROTOCOLS.md) are the strongest test of that decision. They ran on the existing routed design without adding a single cell.

Adding another dedicated interface would bring new routing, timing and verification work. I would revisit that tradeoff if a required protocol could not fit the instruction memory or meet a wire deadline with the current engine. For the demonstrated workloads, there is no reason to add logic just to raise utilization.

## Where the program lives

A program has room for 64 instructions. Each is 24 bits wide. That gives 1,536 bits to remember while the engine runs. The implementation uses individual flip-flops. The cyan markers below show where those registers landed after placement.

![Placement of instruction registers, host data, queues and SPI control registers](../images/renders/03-annotated-logic-placement.png)

The dots mark register origins identified from the routed netlist and placement data. Logic and routing extend beyond those dots. For example, the 128 bits marked for host storage give the host 16 bytes of data independent of the program.

## Zoom into one bit

Both panels show the same 26 × 16 µm window around a flip-flop named `_34132_`. The left view shows the devices and contacts. The right adds wiring. Several nets can cross the same part of the layout because they use different layers.

![The same instruction-memory window with and without overlying metal](../images/renders/04-transistor-and-routing-detail.png)

In a separate experiment we designed a [custom CMOS inverter](custom-macros.md) and traced it from the schematic to a routed test layout. That work also measured how much area the instruction memory used in an earlier build.

## Separate the wiring

The exploded view separates four drawn metal layers so you can follow their patterns. The actual spacing is much smaller. The process also offers TopMetal1, which has no drawn geometry in this macro.

![Four metal layers separated vertically for illustration](../images/renders/02-exploded-metal-stack.png)

![Plan views at the same coordinates for M1, M2, M3 and M4](../images/renders/05-isolated-metal-layers.png)

## Why USB and Ethernet came out

An earlier design used reset straps to select a dedicated low-speed USB HID device, an Ethernet interface using RMII, or the programmable engine. The fixed interfaces could handle specialized traffic, but their gates occupied space even when the chip was running a completely different program.

How much room did those blocks take, and would removing them shorten the critical path? Two routed builds used the same flow, process library, 8 × 4 footprint and 20 ns clock constraint.

| Routed design | Cell area excluding filler | Utilization | Slow setup slack |
| --- | ---: | ---: | ---: |
| [Engine with USB and Ethernet](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/50549411687) | 898,790 µm² | 74.39% | +1.244 ns |
| [Engine alone](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/50574000258) | 424,415 µm² | 35.13% | +1.515 ns |

Removing those modes freed **474,375 µm², or 52.8% of the original cell area**. The tile allocation stayed the same. That left room for features that multiple programs could use, including queued SPI transfers, data-dependent timing and host-loaded storage. The tradeoff is real. Programs on the current chip cannot select the old dedicated USB or Ethernet engines. Their [USB](../../src/usb_hid_device.v) and [Ethernet](../../src/rmii_mac.v) implementations remain in the repository as references.

The timing gain was much smaller. Slow-corner setup improved by **0.271 ns**. The longest path still started at the program counter and passed through instruction control logic. The [matched physical comparison](../legacy/ENGINE_ONLY_GDS_REVIEW.md#routed-comparison) explains why the next round of work focused on how signals travel across the engine.

## How a passing path missed its deadline

During development of FOLD, an instruction that helps software turn data into timed pulses, an early timing estimate looked comfortable. [The routed build](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51670499066) then missed the 20 ns target. The same path lost nearly **4.89 ns** between two stages of that run.

| Stage of the failed build | Slow setup slack | What the tools knew |
| --- | ---: | --- |
| Global routing, stage 44 | +2.762 ns | Estimated wire routes and electrical loads |
| Post-route extraction, stage 58 | −2.125 ns | Detailed wire geometry and extracted resistance and capacitance |

All 222 reported failing setup paths started at bit 5 of the program counter. The worst ended at bit 6 of a queued-transfer limit register. A single change of instruction address had to propagate through the logic that decides which state to update. The evidence pointed to shared control logic and its wiring. It did not isolate the new FOLD shifter as the cause.

The electrical checks provided another clue. On one connection, the driver and load were about 178 µm apart. Extracted capacitance reached 0.153 pF against an estimate of 0.104 pF. The signal took about 3.05 ns to transition, exceeding its 2.51 ns limit.

### What changed in the flow

- **Repair long connections earlier.** Lowering the wire-repair threshold from 200 to 150 µm brought the 178 µm connection into range for repair. A buffer can split the electrical load so one gate need not drive the entire connection.
- **Leave more margin for detailed routing.** The old 2.5 ns repair target skipped a path showing +2.762 ns. Raising the target to 5.5 ns made the tool work on paths that could lose several nanoseconds after extraction.

The repair target guides optimization. The actual clock period stayed at **20 ns**. The change preserved the RTL, cycle behavior, reset, pins and footprint. The subsequent [FOLD main build](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51866173312) passed with **+2.090 ns setup and +0.161 ns hold**. Those are the worst margins across that build, which can come from different paths than the original failure.

[Timing investigation](../legacy/FOLD_TIMING.md) · [Physical configuration](../../src/config.json)

## The final critical path

The final design added a way to change sensor data without reloading the program. A host command carries four bytes, but the [storage writer](../legacy/STORE_RTL.md) writes one byte per system clock. It writes the first byte when the command is accepted and the remaining three over the next three clocks. The host SPI interface allows at least eight clocks per half-period, so those writes fit inside the existing transaction without an extra busy poll.

In the final storage build, the most timing-sensitive setup path ran from the engine’s running flag to **bit 4 of storage byte 13**. The control signal must reach the logic that decides what this bit will store on the next clock.

| Slow-corner report | Value |
| --- | ---: |
| Data required time | 21.152273 ns |
| Data arrival time | 18.831713 ns |
| Remaining setup margin | **2.320560 ns** |

The report accounts for clock arrival and register timing, which is why the required time differs from the nominal 20 ns period. The tightest hold path was a separate feedback path on P3’s output-enable register. It passed with **0.168528 ns** at the fast corner.

The detailed router reported 1,556,597 µm of wire and 216,573 vias, the vertical connections between layers. Its routing total excludes the pre-existing shapes inside individual cells. That distinction explains why the Metal1 panel above shows dense cell wiring even though the detailed router reported its wire length on Metals 2 through 4.

## How the transistors were counted

The logic and storage cells contain **298,294 transistors**. Another **104,994** act as capacitors to stabilize the local power supply. Together they account for the 403,288 transistors in the macro.

The cell counts in the GDS matched the extracted SPICE netlist. For each cell type, the count uses the number of MOS devices in the [CMOS5L cell schematics](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/e73adb4045731ddec21634146d536380057f6a26/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/cdl/sg13cmos5l_stdcell.cdl) multiplied by the number of placed instances. A transistor with several gate fingers counts once. The total excludes circuitry outside the macro.

## How to check the numbers

In the main run’s `GDS_logs` archive, start in `runs/wokwi/`. The following paths identify the measurements for this specific build. Instance names can change on a rebuild.

| File | What to look for |
| --- | --- |
| `final/metrics.csv` | Per-corner slack, cell count and area, utilization and physical checks |
| `46-openroad-detailedrouting/openroad-detailedrouting.log` | Final wire length by layer and via count |
| `58-openroad-stapostpnr/nom_slow_1p08V_125C/max.rpt` | First setup path, `_32835_` to `_34064_` |
| `58-openroad-stapostpnr/nom_fast_1p32V_m40C/min.rpt` | First hold path, `_33741_` back to itself |
| `final/nl/tt_um_davis_lester_protocol_emulator.nl.v` | The Q connections that identify those three registers |

ChatGPT 6.3 Astra generated these views from the [main GDS and placement data](../images/renders/render-provenance.json). The angled view uses illustrative lighting and thickness. The colors and vertical separation make layers easier to read. They do not describe the materials' appearance under a microscope.

**Source** · Run 51979229600, attempt 1, commit `38cb31e6b459d493d30bfd337c1a469901118155`. The [evidence guide](../COMPETITION.md#evidence-by-revision) explains why the earlier gate replay and this build have the same routed Verilog.
