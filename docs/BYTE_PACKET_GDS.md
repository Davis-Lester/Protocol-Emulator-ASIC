# Isolated byte/CRC16 GDS candidate

Branch codex/byte-crc-gds is based on reviewed synthesis commit e7ae728.
The production top defaults ENABLE_BYTE_OPS to 1. Core module defaults remain
explicit opt-in. The only production RTL change from c6d0912 is that top
parameter default. Existing packed/timed/autonomous/packet prerequisites
are enabled. SERIAL_CAPS now advertises 0F.

The shared official RTL/gate-level bench includes the existing independent
CRC16 SPI/UART test as a concurrent second DUT. In gate-level builds it
instantiates the actual hardened top without parameters. Both DUTs must
complete before the test finishes. Capability expectations are updated to
0F. The explicitly disabled legacy packet fixture continues to expect 07.
The public assembler prepares the exact 59-word image for both RTL and GL.

Local Questa 2023.3 compilation and simulation passed with zero errors and
warnings in runs/questa-engine-s1y20eim. The complete inherited protocol
suite passed and the CRC16 checker validated 383 reply bytes. All 116 Python
tests and scripts/workflow.py check passed. Initial compile attempts exposed
SystemVerilog mode and declaration-order requirements, now corrected.
Raw commands, source hashes and logs are preserved under runs/. No mapped
gate simulation or new physical result is claimed.

Official flow configuration remains 8x4, IHP CMOS5L and 20 ns /50 MHz.
The repository workflow uses TinyTapeout/tt-gds-action@ttihp27a for GDS,
precheck and GL testing. The live action and GL action were inspected on
2026-12-15. Its selected tool/PDK versions must be captured from the fresh
job. The official action remains authoritative.
https://github.com/TinyTapeout/tt-gds-action/tree/ttihp27a

Pushing this branch triggers the existing GDS and RTL test workflows.
Inspect GDS completion, all-corner setup/hold/slew/fanout, DRC, antenna, LVS,
precheck and gate-level tests. Require the CRC16 383-byte completion marker
in the gate-level log. Compare placed area and routed timing to the
qualified packet baseline. Synthesis estimates showed +3.70% full-chip area
and unresolved unbuffered timing, as recorded in BYTE_PACKET_SYNTH.md.

Local Codex owns candidate preparation and verification. User executes the
push and reviews the remote run with Codex. AI contributions include the
default selection and shared testbench integration. GDS execution awaits
the user's push.

## Failed run 49628206727 and mapping correction

Source 8f8dbef failed OpenROAD.GlobalPlacement with GRT-0010 on _44756_.
The detailed GDS_logs artifact SHA256 is
19d8a3abe3ebad400178e497af0b7c44a13137523792c79079f6dedc1d737bce,
matching the job upload log. The downloaded artifact is preserved under
runs/gds-49628206727. The source netlist contains eight
sg13cmos5l_IOPadOut16mA instances and one sg13cmos5l_IOPadOut4mA instance.
_44756_ is one of these output pad cells. These instances remain unplaced
in the DEF entering global placement and its routability check aborts.
The run reached synthesis and placement. Routed timing, DRC/LVS and GL
qualification were not reached.

The flow used LibreLane 3.1.0rc1 and IHP revision
e73adb4045731ddec21634146d536380057f6a26. Its synthesis configuration includes
both standard-cell and pad Liberty views. EXTRA_EXCLUDED_CELLS was unset.
The correction adds ["sg13cmos5l_IO*"] to EXTRA_EXCLUDED_CELLS in config.json
so internal synthesis and physical optimization cannot select these pad cells.
The variable is supported by the executed release. See the
[release configuration definition](https://github.com/librelane/librelane/blob/3.1.0rc1/librelane/config/flow.py)
and [exclusion documentation](https://librelane.readthedocs.io/en/latest/reference/common_flow_vars.html).

Configuration parsing and an audit of the archived synthesized netlist
confirm that the pattern excludes all nine pad instances and retains every
standard-cell type present in that netlist. scripts/workflow.py check and
git diff --check pass. These checks validate the configuration correction.
A fresh official-flow run must confirm the resulting mapping and placement.
No RTL was changed for this repair. Reviewed evidence is in
BYTE_PACKET_GDS_FAILURE.json. Local Codex owns the mapping repair and review.

## Routed hold failure in run 49657485304

Source 2eac591 gets through placement and routing. The synthesized netlist
contains zero I/O pad instances, confirming the previous mapping repair.
The GDS_logs artifact SHA256 is
c37eeba603dae8b568df858f740f0ea3da5c2c77763c28eb9c4f4af4e56a9aba,
matching its upload log. Raw evidence is preserved in runs/gds-49657485304.

Final extracted STA has one hold violation. At nom_slow_1p08V_125C,
uio_in[4] reaches engine.pin_meta[4] (_56196_/D) at 2.249822 ns, against
2.324563 ns required, giving -0.074741 ns hold slack. The input has the
1.5 ns RMII minimum external delay. A delay gate and input buffer already
exist on the path, but final extracted clock insertion/uncertainty leaves
this shortfall. Register-to-register hold passes in every corner. Fast,
typical and slow hold slack are +0.171130, +0.373852 and -0.074741 ns.

Setup passes every corner, with worst slow-corner slack +0.074484 ns at
the RMII TX output uio_out[2]. Slow register-to-register setup is +2.133030 ns.
Routed and Magic DRC, antenna and LVS error metrics are zero. The repository
fanout checker passes all three corners with zero violations. Gate-level
and precheck jobs depending on successful GDS were not reached.

The log shows post-CTS hold repair inserted 10712 buffers with a 0.2 ns
margin. After global routing and design repair, ResizerTimingPostGRT was
skipped because its enabling flag defaults false. The retry enables
RUN_POST_GRT_RESIZER_TIMING, using the existing 0.15 ns GRT hold margin.
This runs timing optimization after design/antenna repair and before
detailed routing. The exact release's Classic flow supports this stage and
defaults it off. It is documented as experimental with potential extra
runtime. See [the release flow definition](https://github.com/librelane/librelane/blob/3.1.0rc1/librelane/flows/classic.py)
and [flow configuration documentation](https://librelane.readthedocs.io/en/latest/reference/flows.html).

Configuration parsing, a baseline comparison confirming only the timing-stage
flag changes, workflow.py check and git diff --check pass. RTL and timing
budgets are identical to the failed run. Local Codex owns this isolated flow
repair. Routed closure of the retry remains unverified until a new official
run. Inspect setup, hold, slew, capacitance, fanout, DRC, LVS and dependent
precheck/GL jobs for that exact commit. Reviewed metrics are in
BYTE_PACKET_GDS_HOLD_RESULTS.json.
