# Packed serial and timed RX physical review

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Reviewed the uploaded original ZIPs on 2026-12-03. Archive hashes and parsed metrics are saved beside each archive in review.json.

| Check | Packed repair ad31a25 | Timed RX a65ecd9 |
| --- | ---: | ---: |
| Gate-level regression | Pass | Pass |
| Precheck | Pass | Pass |
| Magic DRC, LVS, routing DRC, antenna | Zero violations | Zero violations |
| Fanout, slew and capacitance, all three corners | Zero violations | Zero violations |
| Worst setup slack | +0.9905 ns | +2.1378 ns |
| Worst hold slack | +0.0035 ns | +0.0216 ns |
| Standard-cell area | 763356 µm² | 772662 µm² |
| Placement utilization | 63.1827% | 63.9530% |

Both use the same 1225260 µm² die. The routed standard-cell area increase is 9306 µm² (1.22%). Timing differences include changed placement and routing and do not establish an intrinsic speed improvement. Positive hold margins remain small.

The timed RX gate-level result closes the previously pending full pin regression for the submitted netlist. The archived suite is the repository test_engine_pins test. KV260 hardware execution of the timed receiver remains pending. Simulation and routed ASIC checks do not establish external cable interoperability.
