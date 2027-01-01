# Conditional shift and delay RTL

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Local isolated study from 5ef5010. RTL commit 4f60170, queue enabled in
both measurements. [Image contract](MINIMAL_DELAY.md) and
[measured hashes and results](results/FOLD_RTL_RESULTS.json).

ENABLE_FOLD defaults to zero on both the ASIC top and protocol_core.
SERIAL_CAPS feature bit 6 advertises availability with packed serial.
Select ISA v2 via CONFIG_SERIAL before loading. Only prefix 0x94 becomes
legal. The extra count is unsigned 16-bit. On issue the former TX MSB
enters RX bit zero, both registers shift left and TX bit zero clears.
A one adds the immediate to the issue clock. The existing countdown
holds the PC, without reissuing. A zero bit or zero immediate retires
at once. No output latch or OE changes. The low bits cannot alias
owned pins. STOP and reset cancel the delay. RX is overwritten.
The experimental encoder remains private to the study.

## Verification

Questa Intel Starter 2023.3 compiled the unmodified source syntax.
The bench drives core host requests for configuration, loading, bursts,
START and STOP. It checks PC, TX, RX, delay, outputs, enables, running
and fault every execution clock. Stable model countdown interiors are
run-length encoded. RTL clocks are never skipped. Reference transitions
are checked against RC1 and the existing independent wire/CRC oracles.

* 59 words, 20 consecutive changing SENT frames, 400 transitions over
  688347 clocks. Three-byte refills at sync + 20000. Engine CRC4.
* 29 words, two NEC envelopes, each 70 transitions over 3453127 clocks.
  Host reverses each byte. No carrier generation.
* 256 directed byte cases including 0 and 65535 extra clocks. In total
  259 image loads and 7661410 compared clocks. Additional controls check
  disabled, legacy and reserved rejection, capability, cancellation,
  restart, async reset, and queue/TX ownership versus TXBIT conflicts.
* 201 model tests passed. The repository structure check also passed.
  Neither host SPI wire transport nor a full legacy RTL equivalence proof
  is covered by this focused core simulation.

## Matched typical mapping at 20 ns

| Measure | Off | On | Change |
|---|---:|---:|---:|
| Standard cell area (um2) | 278471.2014 | 279021.1536 | +549.9522 (+0.1975%) |
| Cells | 15337 | 15354 | +17 |
| Flip-flops | 2995 | 2995 | 0 |
| Generic longest path (levels) | 111 | 111 | 0 |
| Worst slack (ns) | -11.925478 | -11.890960 | +0.034518 |
| Total negative slack (ns) | -6176.677734 | -6248.030273 | -71.352539 |
| Worst register setup (ns) | -5.523498 | -5.672242 | -0.148744 |
| Register setup excluding reset-pipe starts (ns) | -5.523498 | -5.329159 | +0.194339 |

The worst overall path starts at reset_pipe[1] and ends at uio_oe[1]
off or [0] on. Reset Q alone accounts for about 20.11 ns before fanout
repair. Enabled worst register setup starts there too, ending at byte
storage. The last row filters only the report to isolate the ordinary
data paths from PC[0] to RX shift [3] off and [4] on. No constraints
were changed. Both builds miss the ideal budget. The small area delta
supports further evaluation if single-pin SENT matters. Timing evidence
is mixed. Retain qualified RC1 until physical timing is demonstrated.

Yosys 0.33, ABC 1.01, OpenSTA 2.0.17, IHP CMOS5L typical 1.20 V 25 C
comparison library (IHP 89d42ee6). ASIC top, default feature settings
except queue on and FOLD toggled. Only the synthesis copies expand
the unsigned 3-bit queue pointer cast to 32-bit zero extension for
Yosys compatibility. All cells mapped. Memory lowering and skipped
unsupported scan-cell expressions did not leave generic cells.
Identical applied SDC after stripping comments. Ideal clock, engine_io.sdc
0/2 ns min/max budgets, 0.1 ns input slew, 0.005 pF output load,
false path from rst_n. The six missing input delays are rst_n and unused
ui_in[7:3]. Four unconstrained endpoints are three constant upper output
bits and reset_pipe[0] constant D. No placement, CTS, wires, hold analysis
or signoff. These numbers cannot establish routed frequency.

## Reproduction

From the worktree run the first three commands locally. Use Linux/WSL
for the last command with the pinned tool root and library supplied.

~~~text
python -m experiments.fold_rtl.run
python scripts/workflow.py test-model
python scripts/workflow.py check
python3 experiments/fold_rtl/synth.py "$TOOLS" "$LIB" "$(git rev-parse HEAD)"
~~~

Ignored runs/fold-rtl-oztta6i1 and runs/fold-map-ixbojml4 contain raw
simulation and mapping logs. Use runs/fold-sta-z6sayv0e for reviewed
STA and counts. The initial parser missed the library's dfrbpq naming.
The corrected runner checked both netlist hashes, counted mapped flops
and repeated STA with the extra path report. Each result.json records
commands and exits. PASS for mapping means successful measurement only.
