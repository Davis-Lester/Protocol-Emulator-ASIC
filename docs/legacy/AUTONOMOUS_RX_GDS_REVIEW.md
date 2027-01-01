# Autonomous RX GDS review

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

The uploaded submission identifies source 40c9e3d92e240361f8e32726dea8d18a1e01efc6
and workflow 49171428112. All archived RTL sources match that revision
after line-ending normalization. Archive hashes and parsed metrics are
saved under runs/gds-artifacts/review.json.

The full gate-level test_engine_pins regression passed at 186.230 ms
of simulated time. All ten precheck test cases passed, and the three
archived KLayout rule reports contain zero markers. Final routing DRC,
Magic DRC, LVS, antenna and power-grid violation counts are zero.

| Corner | Setup slack | Hold slack |
| --- | ---: | ---: |
| Fast | +4.7044 ns | +0.1667 ns |
| Typical | +4.3212 ns | +0.3921 ns |
| Slow | +0.7885 ns | +0.3047 ns |

Setup and hold TNS and violation counts are zero at all three corners.
Fanout, slew and capacitance violations are also zero at each corner.
Standard-cell area is 783,175 µm² and utilization is 64.8231%.
The earlier timed-RX layout used 772,662 µm², so this routed result adds
10,513 µm², about 1.36%. Placement, routing and repair differences are
included in that comparison.

The ASIC source now has passing physical, precheck and gate-level evidence.
The corresponding FPGA autonomous workload passed as job 2431, with its
build association reviewed on local/kv260-autonomous-rx. Behavioral
timing-offset sweeps and internal FPGA peers do not establish external
electrical interoperability or analog input metastability tolerance.
