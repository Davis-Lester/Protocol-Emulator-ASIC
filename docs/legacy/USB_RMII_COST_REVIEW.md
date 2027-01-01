# USB/RMII usefulness and same-source cost review

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

This review supports the project's primary objective: useful protocols loaded
into fabricated hardware, with measured performance and feasible physical cost.
The comparison uses the TX FIFO repair candidate aede6bb's production RTL.
USB and Ethernet remain in the actual GDS candidate; removal is experimental.

## Measurements

Four synthesis wrappers tie only the mode-select inputs at reset. All other
source files, ISA features, autonomous TX, tool versions, Liberty mapping and
20 ns timing assumptions are identical. Full allows both straps; the partial
variants force the omitted mode's strap low; engine-only forces both low.
No production feature switch, descriptor or protocol implementation was removed.

| Available modes in wrapper | Mapped area (um2) | Cells | Register bits | Area saved vs full | Unbuffered setup slack (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Engine + USB + RMII | 499052.9502 | 26022 | 5770 | 0% | -28.1591 |
| Engine + USB | 315285.7176 | 17384 | 3530 | 36.82% | -28.9448 |
| Engine + RMII | 419354.5230 | 21061 | 4892 | 15.97% | -16.2747 |
| Engine only | 235830.6468 | 12468 | 2652 | 52.74% | -4.7690 |

Both dedicated modes plus their selection/host overhead consume 263222.3034
um2 and 3118 register bits beyond engine-only in this mapping. Marginal
removal of Ethernet while keeping USB saves 183767.2326 um2; removal of USB
while keeping Ethernet saves 79698.4272 um2. Deltas include mode mux/host
logic and optimization changes, rather than a perfect hierarchical partition.
The programmable engine and its fixed 64-word store are retained throughout.

The latest failed official routed full design has 899351 um2 standard-cell
area and 74.4389% utilization. Timing-repair buffers occupy 286369 um2
(31.84% of that cell area), and clock buffers another 60758.8 um2. Its
same-run synthesis area was 640486.7532 um2. These are direct artifact
measurements; they must not be substituted for the standalone local mapping
areas above because flow, library revision and physical repair differ.
The 60% placement target did not prevent post-repair utilization rising to
74.4%. There is meaningful physical pressure beyond the raw protocol logic.

All four unbuffered setup targets fail. Worst paths in the full and USB
variants involve reset_pipe to USB idle_ticks; RMII-only involves reset to
RMII RX data. The engine-only worst reported path reaches an output from
the reset pipeline. These loads are not physically repaired in this study.
The routed full-chip failure instead ends in the programmable TX FIFO.
Area reduction should help headroom, but these data do not prove that
removing USB/Ethernet alone closes timing or establishes a higher frequency.

## Method and limits

Yosys 0.33, ABC 1.01 and OpenSTA 2.0.17 use the existing pinned local CMOS5L
1.2 V/25 C Liberty (IHP source 89d42ee6d2fd9b50b86a1aada6fee6673c3e6008).
Its SHA256 is 6f3008e464f55d3813b9d1caecda3ac9d64fcc4fe850e2d36f329b57fcfc45f5.
This older local typical library supports a controlled comparison; official
signoff still uses its selected PDK, currently different from that revision.
Mapping is flattened register memory, dfflibmap and ABC, without generic cells
remaining. RMII unused address holes are resolved to zero equally in all
variants. Unsupported scan-flop functions are skipped; non-scan cells are used.

STA assumes ideal 20 ns clock, 2 ns I/O delay, 0.1 ns input transition and
0.005 pF output load. External reset is false-pathed; internal reset paths
remain timed. Unconstrained endpoints are constant mode/status outputs and
the first reset-pipeline D input. No CTS, wire parasitics, fanout repair,
hold analysis, P&R or alternate-mode GDS run is part of this comparison.
The wrappers are cost probes, not qualified alternate chip configurations.

USB_RMII_COST_RESULTS.json records exact sources/library hash, versions,
commands, exits, parsed targets and artifact hashes. Raw output is ignored
under runs/mode-cost-s87f6j_9. The runner is
experiments/autonomous_tx/run_mode_cost.py with explicit --yosys, --abc,
--sta, --techmap, --liberty and optional --git paths. No libraries or generated
netlists are committed.

## Architectural judgment

The current [programmability audit](PROGRAMMABILITY_AUDIT.md) distinguishes
loaded engine programs from the dedicated USB/RMII datapaths. USB contributes
line coding, bit stuffing, CRC, clock recovery and packet turnaround;
Ethernet contributes framing, CRC32, padding and buffering against PHY timing.
They are useful engineering demonstrations and independent reference peers.
The supplied competition goals value those functions, alongside flexibility.
Their current policies are largely fixed in RTL; varying reports or frame
payloads is narrower than programming new timing/framing/decisions. Current
handoff evidence establishes internal fixtures; it does not establish external
USB/Ethernet cable interoperability for this candidate.

My recommendation is an engine-first silicon baseline, preserving USB/RMII
as optional/reference configurations on their existing branches. Removing
both has enough measured area benefit to justify that separate implementation
study. If one dedicated offload must remain, retaining USB is much cheaper
than retaining RMII in this comparison; Ethernet is the strongest first
removal candidate. Its 50 MHz reference requirement also influences the
current shared physical target. No lower clock target was used to manufacture
these area savings or change this repair candidate's timing goal.

Do not assume the present engine already replaces either block. A reusable
replacement must prove line-rate sampling/encoding, CRC, turnaround/deadlines,
buffering and malformed-traffic recovery against independent peers before
retiring the reference implementation. SRAM/program-store structure and
shared control fanout also deserve measurement: the remaining engine paths
still require repair. Headroom should fund reusable mechanisms and measured
post-fabrication behavior, rather than another collection of fixed modes.

The next engine-only implementation would need its own mode/reset contract,
source/profile configuration, engine-appropriate SDC and verification plan.
The current production SDC deliberately expects USB/RMII mode nets and PHY
ports; simply applying the synthesis tie-off wrapper to the official flow
would not qualify a smaller chip. This task leaves production behavior and
all 31 GL shards intact so the pending FIFO/antenna GDS trial stays controlled.
No alternate GDS, FPGA or KV260 run occurred. AI assistance generated the
cost probes, inspected reports and made this architecture assessment.
