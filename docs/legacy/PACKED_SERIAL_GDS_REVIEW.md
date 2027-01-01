# Enabled packed serial GDS review

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Reviewed the four archives under `runs/gds-f0c43b2` against commit
`f0c43b2f06b048892a4f030f5286965cf40bbce5`, workflow 46917404053.
Archived core and top sources match the checkout after newline normalization.
The archived top sets ENABLE_PACKED_SERIAL=1.

The run used LibreLane 3.1.0.dev4 and CMOS5L PDK
89d42ee6d2fd9b50b86a1aada6fee6673c3e6008.

| Corner | Setup slack | Hold slack |
|---|---:|---:|
| Fast | +4.9795 ns | +0.1912 ns |
| Typical | +4.7617 ns | +0.4122 ns |
| Slow | +2.7469 ns | +0.1169 ns |

Setup and hold TNS and violation counts are zero. Slew and capacitance
violation counts are zero. All three corners report one fanout violation,
at _30549_/X, with 10 loads against a limit of 8. Repair remains pending.

Final detailed routing reports zero DRC errors, antenna count is zero,
Magic DRC count is zero, and LVS error and mismatch counts are zero.
All ten supplied Tiny Tapeout precheck cases passed. The gate-level XML
records a passing test_engine_pins case at 177,010,153.054 ns simulated
time. This is the existing regression. Packed instruction gate-level
execution still needs explicit coverage.

Routed standard-cell area is 781,947 square micrometers, with 64.7214%
standard-cell utilization. The die area is 1,225,260 square micrometers.
This full design includes USB and Ethernet.

The fanout issue prevents declaring complete physical closure. The earlier
24,419-cycle packed RTL comparison remains separate verification evidence.
