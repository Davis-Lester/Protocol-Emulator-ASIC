# Isolated byte/CRC16 GDS candidate

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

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

## Third run 49678759031 and setup-reserve candidate

Source 0c47d10 executed ResizerTimingPostGRT, which reported no estimated
setup violations with its default 0.025 ns setup margin and inserted two
hold buffers. Final extracted hold passes in all corners. Worst hold slack
is +0.170311 ns overall and +0.234271 ns at the slow corner.

The run fails one extracted slow-corner setup check at -0.142727 ns.
The startpoint is _56240_, whose Q output is usb_mode in the mapped netlist.
Its path traverses mode-selection logic to output uio_out[2]. This is the
same launch/endpoint pair that had only +0.074484 ns setup slack in the
previous run. The final worst setup slack shifted by about 0.217 ns between
those two routing results. Fast and typical setup slack remain +4.303400 and
+3.698196 ns. Routed/Magic DRC, antenna and LVS error metrics are zero.
The repository fanout check passes all three corners with zero violations.
Dependent precheck and gate-level jobs remain pending successful hardening.

The retry sets GRT_RESIZER_SETUP_SLACK_MARGIN to 0.5 ns, keeping the enabled
post-global-route repair stage and its 0.15 ns hold margin. The 0.5 ns target
is an engineering reserve to trigger setup optimization and protect setup
during hold repair before placement/routing changes. Its adequacy requires
another physical run. The target is supported by the executed LibreLane
3.1.0rc1 resizer script and applies to both setup and hold repair calls.
See the [release resizer script](https://github.com/librelane/librelane/blob/3.1.0rc1/librelane/scripts/openroad/rsz_timing_postgrt.tcl)
and [timing-closure guidance](https://librelane.readthedocs.io/en/latest/usage/timing_closure/index.html).

Configuration comparison confirms this is the sole functional config change.
RTL, the 20 ns clock and I/O timing budgets match the failed-run source.
workflow.py check and git diff --check pass as infrastructure checks.
Local Codex owns this isolated flow candidate. Physical closure remains
unverified. The next run must pass setup and hold together, DRC/LVS,
antenna, slew/capacitance and fanout, followed by precheck and GL testing.

The detailed artifact matches the uploaded log's SHA256,
a993bc00f9f424e52b22ad33ae4df64baa0bb2a82f0a8062ccc57d84aaf76759.
Full logs/reports remain in runs/gds-49678759031. Reviewed metrics are in
BYTE_PACKET_GDS_SETUP_RESULTS.json. AI assistance inspected the reports,
identified the mapped launch register and prepared this configuration retry.

## Fourth run 49718167687 and resizer diagnostic, 2026-12-16

Source a94e517 failed with exactly the same final setup slack -0.142727 ns
and hold slack +0.170311 ns as run 49678759031. There is one slow-corner setup
violation and zero hold violations. The failing launch/endpoint remain
usb_mode (_56240_) and uio_out[2]. DRC, LVS and antenna error metrics are zero.
The artifact SHA256 matches the uploaded log,
42cad04e7431c72faa472569d4bc3d3a56317c9b78c0f697e32667566e3a8a62.

The post-global-route repair log confirms the requested 0.5 ns margin, then
reports no setup violations and inserts the same two hold buffers. Comparing
the emitted repair-stage .nl.v and .def files against the third run shows
byte-for-byte identical logic and placement. The margin-only candidate did
not change the implementation. The prior expectation that extra setup reserve
would trigger optimization was not borne out by this run.

The next isolated candidate sets RSZ_CORNERS to [nom_slow_1p08V_125C]. This
is a diagnostic forcing resizer steps to load only the failing slow model.
The executed release's ResizerStep directly uses this override, while final
STA still iterates all original STA_CORNERS. The previous configuration
loaded all models for the resizer. The command's failure to optimize the
slow signoff violation is observed; a corner-selection cause is a hypothesis.
This configuration must not be described as proven timing closure.
See the [release ResizerStep implementation](https://github.com/librelane/librelane/blob/3.1.0rc1/librelane/steps/openroad.py)
and [resizer configuration](https://librelane.readthedocs.io/en/latest/reference/step_config_vars.html).

Only RSZ_CORNERS changes in this candidate. The post-GRT timing stage,
0.5 ns setup target and 0.15 ns hold target are retained. Infrastructure and
configuration-diff checks pass. A local replay was investigated, but native
OpenROAD and Nix are unavailable in the inspected WSL environment. No actual
optimization of the diagnostic has been run locally. Fresh all-corner signoff
is required, especially fast-corner hold since resizer optimization is now
restricted to the slow corner. Capture evidence that the slow library alone
is loaded during resizer steps and that the implementation changes.

Raw reports remain in runs/gds-49718167687. Parsed comparison and hypothesis
are recorded in BYTE_PACKET_GDS_CORNER_DIAGNOSTIC.json. Local Codex owns the
isolated diagnostic. ASIC qualification remains open. AI assistance performed
the comparison and prepared the explicit corner override.

## Fifth failure and corrected mode contract, 2026-12-16

The slow-only diagnostic in run 49736031021 introduces 4,456 hold violations.
It is superseded by restored all-corner optimization and an explicit
reset-latched mode settling contract. All-corner STA replay on prior routed
views passes with worst setup +0.620697 ns and hold +0.170311 ns. Full RTL
regression also passes. Fresh physical qualification is pending. See
[the detailed review](BYTE_PACKET_STATIC_MODE_TIMING.md) and
[recorded results](results/BYTE_PACKET_STATIC_MODE_TIMING_RESULTS.json).

## Routed pass and gate-level harness repair, 2026-12-16

Run 49873030226 at 5d99ae9 passes official GDS and fanout. Delivered metrics
show worst setup +0.897479 ns, hold +0.186202 ns and zero physical/timing
violation counts described in [the reviewed results](BYTE_PACKET_GL_REVIEW.md).
GL stops during Icarus elaboration on a forward declaration of start_tests.
The isolated testbench repair compiles under Icarus, and the full routed
functional regression passes in Questa. Official GL completion and precheck
review remain qualification requirements. See BYTE_PACKET_GL_RESULTS.json
for exact tool/artifact provenance and current job status.
