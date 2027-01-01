# Isolated engine-only implementation and comparison

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Branch codex/engine-only is based on reviewed full-chip checkpoint 5111d6a;
its physical identity is e907eeb, qualified by official run 50549411687.
Implementation commit 7340685 removes dedicated mode instantiation from the
product top. Local Codex owns this architecture, RTL/setup, verification and
local synthesis/STA task. Server physical EDA ownership is unchanged.
No GDS or KV260 execution was requested or performed. Nothing was pushed.

## Product and reference contracts

The product contains protocol_emulator, protocol_spi, protocol_core,
autonomous_tx and timed_rx. All existing programmable ISA features, 64-word
program store, byte/count/CRC16 support, autonomous receive and queued TX
remain enabled as before. Core, host-SPI, receiver and transmitter RTL are
byte-identical to the qualified reference after newline normalization.
Only top-level mode/reset routing changes; no instructions or programs change.

ui[2:0] retain the host SPI interface. ui[7:3], including former USB/RMII
straps, are reserved and ignored during reset and execution. They are not
extra GPIO in this implementation. uo[4:0] retain host MISO and engine status;
uo[7:5] are reserved zero. All uio[7:0] pins are engine program pins. Host
USB/Ethernet command opcodes return BAD_COMMAND, rather than entering a mode.

The reset/selection mechanism is retained exactly: deselection disarms the
chip asynchronously; a selected clock edge with reset asserted is required
to arm it. Reset request asserts immediately; the existing two-clock release
pipeline delays activation. Outputs are gated by both active and reset request,
so STOP/HALT/fault and reset/deselection continue to release pins. The optional
FPGA_SYNC_RESET parameter is retained for interface compatibility, without
claiming board validation of the new profile.

Dedicated USB/RMII RTL files and pin-test include files remain unchanged as
references, but are excluded from the production source manifest. Their
qualified complete top is preserved at e907eeb and on codex/tx-fifo-timing.
The regression can compile that frozen top locally for an engine-mode pin
comparison. Existing dedicated-block software tests also remain as reference
checks; passing them does not imply these blocks are present in this product.
The product's full pin test no longer invokes USB/RMII traffic. Six dedicated
hardware shards are removed; all 25 engine/CRC16 shards remain. GDS push
explicitly excludes codex/engine-only so this study cannot accidentally start
a new physical build. Manual physical execution remains outside this task.

## Constraints

The comparison retains 8x4 and the 50 MHz/20 ns target. engine_io.sdc replaces
the production RMII-specific I/O and static-mode timing rules. It requires
one 20 ns clock, twelve active inputs (host SPI, eight protocol inputs, ena)
and 24 outputs. Explicit I/O budgets are max 2 ns/min 0 ns for those inputs
and outputs. They are engineering comparison assumptions, not measured board
or synchronous PHY guarantees. Reserved inputs have no functional timing
paths. Reset/fallback handling comes from the official base SDC.

PNR and signoff still source the official fallback first; both then load the
same engine contract. PNR retains the existing fanout target. No USB/RMII mode
net lookup, 40 ns mode-settling exception or RMII hold exception remains in
the active engine constraints. The old rmii_io.sdc stays as an unused reference.
CTS, repair settings, hold margins, actual clock period and signoff violation
limits were not relaxed. Five contract guard cases pass (valid, missing clock,
wrong period, missing input and missing output). OpenSTA also loads the actual
engine_io.sdc against the mapped candidate successfully, without mode nets.

## Measured synthesis comparison

Both actual tops are flattened/mapped with the same tools, library and timing
assumptions. Unlike the earlier strap tie-off probes, this uses the actual
new product top versus the frozen qualified full top. Sources for all common
modules are identical. A simple common-port wrapper only normalizes top names.

| Measurement | Qualified full top, remapped | Actual engine-only top |
| --- | ---: | ---: |
| Mapped area (um2) | 498854.3490 | 235849.8114 |
| Mapped cells | 26082 | 12513 |
| Register bits | 5770 | 2652 |
| Worst ideal-clock setup slack (ns) | -28.9330 | -4.8791 |

Area falls 263004.5376 um2 (52.7217%), freeing 3118 register bits in this
mapping. The area result agrees closely with the prior experimental tie-off
study, with small mapping differences from the changed top/wire naming.
Worst slack improves 24.0539 ns, but BOTH 20 ns targets fail in this unbuffered
single-corner estimate. The existing full-chip routed pass is not contradicted:
this method has no physical buffering, CTS or wire parasitics. No achieved
clock rate, hold closure, routed area or final smaller-tile fit is established.

Yosys 0.33, ABC 1.01 and OpenSTA 2.0.17 use the existing local typical 1.20 V,
25 C CMOS5L Liberty from IHP source 89d42ee6d2fd9b50b86a1aada6fee6673c3e6008,
SHA256 6f3008e464f55d3813b9d1caecda3ac9d64fcc4fe850e2d36f329b57fcfc45f5.
This is controlled comparison evidence; the newer official PDK/corner set
remains authoritative for eventual physical signoff. Memory mapping, DFF/ABC
mapping and resolution of unused RMII address holes are identical in both
variants. No generic cells remain. STA assumes ideal 20 ns clock, 2 ns I/O
delay, 0.1 ns input slew, 0.005 pF output load, and an external reset false path.
The production-engine SDC smoke check uses its explicit max/min budgets and
reports the same setup slack. Constant reserved outputs and first reset-pipeline
D explain unconstrained endpoints; standalone SDC smoke also reports the
intentionally ignored input pins/reset without delays. No STA errors accepted.

## Verification and reproducibility

The candidate passes 3,767,611 primary plus 346,354 host-burst model/RTL edges:
4,113,965 total, including disabled-core reference and mismatch negative control.
Vector reuse required matching model/generator hashes. The same programs and
model remain unchanged.

The complete retained-protocol Questa pin suite passes, with model-backed
pulse/UART/SPI/I2C/JTAG/PS2/SWD behavior and independent CRC16 reply oracles:
383 legacy and 1055 autonomous reply bytes, including 32 continuous maximum-
length packets. In the same run, every main-engine output/enable/status sample
matches the frozen full top in engine mode across 3,995,056 cycles, while the
candidate's ignored high UI inputs toggle every cycle. The reference receives
zero mode straps. Reserved-input checks also exercise three reset strap
patterns and twelve live changes, reset release, asynchronous deselection and
unsupported mode commands. The first trial correctly failed an obsolete mode-
selection expectation in the old test; updating that expectation to the new
ignored-input contract and rerunning produced the accepted pass.

All 137 software tests pass, including preserved USB/RMII software references.
The five-file production profile compiles independently with cached official
Icarus 13. Verilator 5.026 ASIC-top lint reports no warnings/errors with the
usual filename convention excluded; latch/multiple-driver errors stay enabled.
Workflow lint, five constraint guards, infrastructure and diff checks pass.
No mapped GL or physical/board result is inferred from these local tests.

ENGINE_ONLY_RESULTS.json records exact tool commands/exits, captured source
identities, measured targets and artifact hashes. Runs began on 5111d6a with
working-tree edits; captured inputs were checked against the committed design.
Full ignored logs are in runs/questa-engine-lvmpau4i,
runs/autonomous-tx-rtl-3sdjag9j and runs/engine-only-synth-bef20kdq.

```powershell
python -B scripts/questa_engine.py --bin C:/intelFPGA/23.1std/questa_fse/win64 --compare-reference
python -B -m experiments.autonomous_tx.run_rtl
python -B scripts/workflow.py test-model
tclsh verification/test_engine_constraints.tcl
python -B scripts/workflow.py check
```

Use experiments.autonomous_tx.run_engine_only_synth with explicit --yosys,
--abc, --sta, --techmap, --liberty and optional --git paths to reproduce mapping.
The ignored runs/synthesis.sh records the local WSL environment. No downloaded
library, mapped netlist or waveform is committed. References remain accessible
through the baseline commit rather than being independently modified copies.

The reduced area provides a concrete basis for further reusable mechanisms.
Before physical execution, review the new I/O assumptions and reset/CDC scope,
then choose whether to keep the comparison clock/tile size or investigate a
separate measured operating point. No GDS/KV260 run, remote push, merge or PR
was created. AI assistance built the engine profile, adapted/reference-checked
tests, measured mapping/STA and documented the result.
