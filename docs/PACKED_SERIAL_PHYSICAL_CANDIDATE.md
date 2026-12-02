# Packed serial physical closure candidate

The fanout violation in the enabled f0c43b2 layout traces to the USB
byte-selection logic. The synthesized sg13cmos5l_buf_2 at _30549_/X drives
ten NAND inputs on _13146_. The same ten loads are present after global
placement repair, global routing repair, detailed routing and fill.
The final sign-off limit is eight at each corner. No antenna cell is
connected to the reported branch.

The candidate enables DESIGN_REPAIR_REMOVE_BUFFERS. LibreLane calls
OpenROAD's remove_buffers before post-global-placement repair, allowing
the resizer to rebuild the affected buffer tree under the existing
placement constraints. This is a flow-wide buffer change. Evaluate setup,
hold, fanout, slew and capacitance across all three corners on the next
routed build. Run the normal Tiny Tapeout gate-level test and precheck.

## Archived gate-level reproduction

The baseline input is the final functional Verilog from GDS_logs.zip
for f0c43b2. Its SHA-256 is
0689dedd554824db1d4b3f3099b475d2d9ac4560e969605ce4e88eed8363126c.

The local Questa executables failed at launch with a Windows DLL
relocation error. Verilator 5.026 rejects three of the pinned PDK's UDP
tables. Yosys 0.62 exported functional logic from the typical Liberty
at pinned CMOS5L revision 89d42ee6. All 49 cell types used by the archived
netlist are defined in the export. The Liberty SHA-256 is
6f3008e464f55d3813b9d1caecda3ac9d64fcc4fe850e2d36f329b57fcfc45f5.

From the repository root, stage the archived netlist and the pinned
sg13cmos5l_stdcell_typ_1p20V_25C.lib under runs/gate-f0c43b2 as
gate_level_netlist.v and typ.lib. Set PDK_ROOT to the directory containing
the pinned ihp-sg13cmos5l tree.

```powershell
yowasp-yosys -Q -T -p 'read_liberty -ignore_miss_func -ignore_miss_data_latch runs/gate-f0c43b2/typ.lib; write_verilog runs/gate-f0c43b2/functional_cells.v'
python -m experiments.programmable_serial.run_rtl --verilator-root C:/msys64/ucrt64/share/verilator --packed-pins --gate-netlist runs/gate-f0c43b2/gate_level_netlist.v --gate-models runs/gate-f0c43b2/functional_cells.v --pdk-root $env:PDK_ROOT
```

This checks two-state functional behavior of the routed netlist. The
official Tiny Tapeout gate-level job exercises the PDK Verilog models.
Physical timing, fanout and layout checks require the routed candidate
reports.

The archived netlist passed the focused packed serial regression. The
test discovered v2, rejected an invalid configuration, checked both
header-dependent replies, rejected the malformed header, and checked
terminal pin release and reset to v1. The simulator exited zero and
printed PACKED SERIAL PIN CHECKS PASSED. Local commands, versions and
input hashes are in runs/packed-rtl-imb87o4m/result.json.

[LibreLane placement repair configuration](https://librelane.readthedocs.io/en/latest/reference/step_config_vars.html#repair-design-post-global-placement)
