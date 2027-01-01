# Building a custom CMOS cell for the protocol emulator

[Documentation](../README.md) · [Final chip layout](layout.md) · [Verification results](../COMPETITION.md)

What would it take to replace a piece of this processor with a circuit designed transistor by transistor? The obvious target was the instruction memory. The first circuit we laid out was much smaller. It was a **two-transistor inverter**.

An inverter has an easy truth table. That made it a good way to find out whether the schematic, the physical layout, the router and the timing tools agreed about the same circuit. Even this tiny block exposed problems with metal spacing, device recognition, placement coordinates, power connections and the geometry around the cell.

**The inverter made it into an experimental routed design.** It passed the physical checks described below. The [50 MHz ASIC](layout.md) uses standard cells for its logic and storage. The custom memory work reached the interface and area study stage. There is no custom SRAM in the submitted layout.

[Transistors](#start-with-two-transistors) · [Layout checks](#the-first-layout-failed) · [Extracted delays](#what-the-wiring-cost) · [Integration](#placing-the-cell-inside-the-chip) · [Timing](#could-the-timing-tool-trust-the-model) · [Memory](#why-instruction-memory-was-the-interesting-target) · [Records](#where-the-numbers-came-from)

## Start with two transistors

We drew the schematic and testbench in Xschem and built the physical cell in Magic using the IHP SG13CMOS5L process. Both transistors share a gate signal, `IN`. Their drains meet at `OUT`. Each source connects to its own supply, with a physical contact for the well or substrate.

![CMOS inverter schematic with a shared input, joined drains and separate body ties to VDD and VSS](../images/diagrams/inverter-schematic.svg)

*Redrawn from `inverter.sch` using the Xschem wire coordinates and device dimensions. The horizontal connections on the right of each transistor tie its body to its supply.*

When IN is low, the PMOS pulls OUT up. When IN is high, the NMOS pulls it down. The PMOS is twice as wide as the NMOS. One way to judge that sizing is to compare how long the output takes to rise and fall under the same load.

The testbench drove the input between 0 and 1.2 V with 50 ps rising and falling edges. It placed a 10 fF capacitor on the output. A DC sweep located the switching point at **0.618684 V**, close to the midpoint of the supply. A transient simulation measured both directions of propagation delay.

## From the schematic to the layout

![Two views of the inverter GDS at the same scale. The PMOS sits above the NMOS. Metal1 joins the gates in the center and the drains on the right.](../images/diagrams/inverter-layout.svg)

*Both views come from the original `inverter.gds`. The left view hides Metal1. The right view shows all six drawing layers. The colors, labels and dashed cell boundary are annotations.*

On the left, look for the two places where orange polysilicon crosses green active silicon. Each crossing forms a transistor channel. The upper crossing is twice as tall as the lower one, matching the 0.60 µm and 0.30 µm widths in the schematic. The isolated green regions at the far left are the well and substrate taps.

On the right, follow **IN** along the center blue trace to the two gate contacts. The blue trace on the right joins the drains at **OUT**. The short horizontal runs from **VDD** and **VSS** connect each source to its tap. The white squares mark contacts between layers.

## The first layout failed

In the schematic, connecting two terminals takes one wire. In the layout, each connection needs enough material around its contacts, enough separation from adjacent conductors and a legal path through the right layers. The first layout had violations in three places.

| What the rule checker flagged | What changed in the layout |
| --- | --- |
| Metal1 rules `M1.b`, `M1.c1` and `M1.d` | Extended metal at the ends and landing pads and increased spacing between Metal1 shapes. |
| Active-area rule `Act.d` | Enlarged the active region at the tap. |
| Implant rule `pSD.k` | Increased the effective p-type source/drain implant area. |

The revised standalone cell passed the maximal geometry and antenna checks. Metal density was checked later on the integrated design. Density depends on the surrounding layout, so passing the cell check alone could not answer that question.

### Why a successful command still meant a failed circuit check

Layout versus schematic (LVS) compares the devices and connections extracted from the layout with the intended circuit. The first KLayout process returned exit code **0**. Its report said **FAIL**. The schematic reader had counted **zero devices**.

The simulator represented each transistor as a PDK subcircuit instance with an `X` prefix. The comparison flow needed four-terminal MOS records. The translation kept the same models, nets, widths and lengths. For example, the electrical reference described the two devices as follows.

```spice
.subckt inverter IN OUT VDD VSS
MP OUT IN VDD VDD sg13_lv_pmos w=0.60u l=0.13u
MN OUT IN VSS VSS sg13_lv_nmos w=0.30u l=0.13u
.ends
```

Read each transistor line in drain, gate, source, body order. The last two connections show why the well and substrate contacts matter. The comparison deck accounted for the taps through the bulk nets. The corrected strict-port check matched both MOS devices, their dimensions and all four ports.

That experience changed what counted as a pass. A useful LVS result has to show the expected devices, named ports and a matching netlist. Process status alone missed the most important failure in this experiment.

## What the wiring cost

The schematic treats a connection as a single node. The fabricated wire has resistance, and nearby conductors couple through capacitance. Magic extracted **10 resistors and 14 capacitors** across the four resistive nets, along with the two transistors. We ran the extracted circuit through the same testbench, keeping the external 10 fF load in place.

| Measurement | Schematic | Extracted layout | Change |
| --- | ---: | ---: | ---: |
| Output high to low | 78.8466 ps | 85.1723 ps | +6.3257 ps |
| Output low to high | 73.1772 ps | 79.0494 ps | +5.8722 ps |
| DC switching point | 0.618684 V | 0.618684 V | No change at reported precision |

The wiring added about **8%** to both delays. The cell still switched at the same DC voltage to the precision of the report. A truth-table test would have missed that timing cost entirely.

This was a typical-corner, rule-based extraction. It did not model the package, board, surrounding routes or final fill. The 10 fF load is a repeatable comparison point. The load seen after placing the cell in the chip was considerably larger.

## Placing the cell inside the chip

For the experiment, a signal entered on `UI_IN[7]`, passed through an input buffer and the custom inverter, and reached `UO_OUT[7]`. This gave the extracted connectivity check a complete path to follow. **That path belongs to the experiment.** Use the [current pin map](../info.md) when connecting to the released design.

A hard macro gives the surrounding flow several descriptions of one circuit. Each tool needs a different part of the description.

| View | What the tool needs to know |
| --- | --- |
| Verilog declaration | Which signals cross the block boundary. |
| LEF abstract | How much room to reserve and where the router can reach each pin. |
| GDS geometry | Which shapes to merge into the final chip layout. |
| Schematic and extracted SPICE | Which circuit was intended and what electrical effects the layout added. |
| Supply map | Which chip power nets feed the local rails. |
| Timing-only Liberty tables | How delay and output transition vary with the incoming edge and output load. |

### A 1.42 µm coordinate mismatch

The LEF described a **2.950 × 4.640 µm** block with origin **(1.420, 0.150) µm**. The GDS used that local origin, while the merge step expected a lower-left placement reference. The two files could agree perfectly on size and still put a route beside its pin.

| Local coordinate | Lower left (µm) | Upper right (µm) |
| --- | ---: | ---: |
| Original geometry | (−1.420, −0.150) | (1.530, 4.490) |
| After translation | (0, 0) | (2.950, 4.640) |

The adapter checked the original bounding box against the LEF, translated the stream by **(+1.420, +0.150) µm** and checked the resulting box again. It preserved the original release files. The experiment fixed `u_inverter` at **(858.000, 354.000) µm** in the placement description.

The four Metal1 pin rectangles were each 0.30 × 0.22 µm. The horizontal origin offset alone was nearly five pin widths. This is why comparing cell names and dimensions was insufficient.

### Power, fill and the neighboring well

The inverter exposed `VDD` and `VSS` on Metal1. The chip used `VPWR` and `VGND`. The integration mapped the names and connected the cell through Metal2 and Metal3 to Metal4. The final connectivity check followed both supply paths as well as the signal path.

After routing, the experiment reapplied the pinned fill recipe, corrected Metal2 and Metal3 density and extended the NWell **outside the inverter at the top level** to clear the `NW.d` spacing rule. The well fix depended on the neighboring geometry at this placement. Copying its coordinates to a different design would be unsafe.

| Full experimental stream check | Recorded result |
| --- | --- |
| Maximal design rules, including off-grid geometry | 0 markers |
| Metal density | 0 markers. Metal2 reached 36.56% and Metal3 reached 40.66% against a 35–60% window. |
| Antenna rules | 0 markers |
| Strict-port LVS | Netlists matched |
| Connectivity | All 41 used top-level ports checked, including the inverter path and its supplies |

The checkpoint rebuild started with **already routed geometry**. Repeating the origin handling, fill corrections and well extension reproduced the passing GDS apart from its library and structure timestamps. That establishes repeatability of the finishing steps. It does not establish a fresh RTL-to-GDS build.
## Could the timing tool trust the model?

The standalone test used 10 fF. The routed inverter saw a total output load of **47.6337 fF**. Using the single schematic delay for that path would have ignored both the extra load and the different speed of the incoming edge.

The experiment characterized three timing-only Liberty views with input transitions from **10 to 400 ps** and external loads from **0 to 60 fF**. Independent SPICE runs checked 225 added grid points and 15 points between grid lines. The latter matter because a routed circuit rarely lands exactly on a table entry.

OpenSTA 3.2.0 used the tables on the integrated design. The audit checked delay and output transition, rising and falling output edges, minimum and maximum analysis, and three corners. That gives **2 × 2 × 2 × 3 = 24 lookups**. All 24 stayed inside the characterized range. The largest effective load used in a lookup was 46.9943 fF.

| Experimental corner | Full-design setup slack | Full-design hold slack |
| --- | ---: | ---: |
| Fast, 1.32 V, −40 °C | +28.861 ns | +0.102 ns |
| Typical, 1.20 V, 25 °C | +28.389 ns | +0.277 ns |
| Slow, 1.08 V, 125 °C | +27.576 ns | +0.592 ns |

Total negative slack was zero for setup and hold at each corner. These are the worst paths across the **earlier experimental design**. They are neither inverter propagation delays nor the timing margins of the [current 50 MHz layout](layout.md#what-the-layout-checks-established).

The timing views had limits. The cell used typical extracted resistance and capacitance, and the nominal routed parasitics excluded final-fill coupling. The study did not qualify cell-specific electrical limits, leakage, switching power or allowable supply current. The timing tables were kept separate from the standalone cell release.

## Why instruction memory was the interesting target

The inverter taught us how to integrate a cell. To find a block where custom layout might actually help, we measured where the area went in an [earlier JTAG build](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/45207561284). The measurement came from synthesis, before clock-tree insertion, physical repairs and fill.

| Part of that build | Measurement |
| --- | ---: |
| Total mapped cell area | 178,625.072 µm² |
| All flip-flops | 50.87% of total cell area |
| All multiplexers | 26.24% of total cell area |
| Flip-flops identified directly by instruction-memory output nets | 1,536 cells, 75,246.797 µm² |

The count matches the architecture exactly. **64 instructions × 24 bits = 1,536 storage bits.** Those flip-flops alone accounted for 42.13% of mapped area. They are already included in the flip-flop row. Multiplexers also serve other logic, so assigning their entire area to memory would overstate the opportunity.

### What a replacement would have to preserve

The critical requirement was how the engine fetches the next word. The existing [instruction store](../../src/protocol_core.v) accepts a write on a clock edge while stopped. During execution the program counter selects a word without an extra registered read cycle.

| Operation | Required behavior |
| --- | --- |
| Load | Write one complete 24-bit word at a six-bit address when the host write is accepted. Keep every other word unchanged. |
| Commit | Let execution begin only after the host has supplied the declared word count and committed the image. |
| Fetch | Present the word selected by the program counter in the current cycle. Preserve the timing of branches and pin changes. |
| Run past word 63 | Keep the controller’s wider range check. Address 64 must fault rather than wrap to word zero. |
| Reset | Invalidate the program in control logic. There is no requirement to erase 1,536 physical bits. |

Consider a branch to an instruction that drops a pin. If a replacement memory adds a fetch clock, the falling edge can move by 20 ns at 50 MHz. A program that relies on exact pulse widths can then fail even if every stored bit reads back correctly.

The study left three options open. Keep the standard-cell array, build a latch-based array, or design a custom SRAM. A fair area comparison would include address decoding, read selection, write circuitry, power access and the space needed to place and route the block. A smaller bitcell alone cannot establish a smaller chip.

**The memory study stopped at the interface proposal, behavioral reference and measured baseline.** The archived record does not establish a verified custom memory layout or a speed or area gain. The final implementation retained standard-cell storage. The [layout guide](layout.md#where-the-program-lives) shows the memory that actually went through the official flow.

## Where the numbers came from

The custom-cell work used IHP SG13CMOS5L at [PDK revision 89d42ee6](https://github.com/IHP-GmbH/IHP-Open-PDK/tree/89d42ee6d2fd9b50b86a1aada6fee6673c3e6008) and an isolated LibreLane 3.1.0.dev6 experiment. The earlier production comparison used 3.1.0.dev4. The experimental checkpoint did not establish an equivalent rebuild in that runtime.

The following identifiers refer to the archived engineering records. The source bundle and physical databases are outside this repository. The hashes identify the files for anyone with a copy.

| Record | SHA-256 |
| --- | --- |
| Xschem source `inverter.sch` | `6ec9b13e57cd9e627d3703aad79737996463072a96d275f1d5abb20088b5390c` |
| Standalone Magic export `inverter.gds` | `69243f73816b1c4587d3b0059de4828988fc91c44f624bf570cab3481a9de54c` |
| `inverter-handoff-89d42ee6-dev6.tar.gz`, 928 verified payload files | `a7edb88f46b0aa5d51a132cc3f847ddd52a5986c737ff4599f1de788a3114701` |
| Experimental full-chip `pdn-fix/nwell-spacing/final.gds` | `9394778b6a5c14f37360a20f5c3be9e7603b74c305bf1f3c66d02145ea5f3492` |
| Earlier JTAG synthesis log archive, source `e43fd6c627526a69138462fc3dcaabd901254c45` | `42c31404ac169b8fc05ece862a7df30d14e0ecfea9c635841893202788b147f0` |

Inside the inverter bundle, `macro-release-89d42ee6/evidence/parsed-results.txt` contains the standalone measurements. Under `production-experiment/`, the integration record is split across `pdn-fix/nwell-spacing/results.txt`, `checkpoint/README.txt` and `characterization-extended/RESULTS.txt`. For the separate official storage build, use the [current evidence table](../COMPETITION.md#evidence-by-revision).
