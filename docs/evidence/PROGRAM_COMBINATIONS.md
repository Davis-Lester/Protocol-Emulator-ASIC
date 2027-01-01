# Randomized legal instruction combinations

[Documentation](../README.md) · [Verification results](../COMPETITION.md)

> **Takeaway:** All 64 generated programs matched in RTL and all 24 selected programs matched on gates.
> This exercises interactions between instructions beyond the fixed demos.

## Result

No observable discrepancy in this bounded campaign on the integrated storage
design. One continuous instance per run loaded different images over real
mode-0 SPI. Pins, direction, completion and interruption timing matched the
cycle model. This adds evidence for composing reusable instructions beyond
the original fixed protocol images.

| Measure | RTL | Functional gates |
|---|---:|---:|
| Distinct encoded images | 64 | 24 of those 64 |
| Words per image | 23-64 | 26-64 |
| Launches including interrupted attempts | 88 | 39 |
| Host commands checked | 4,055 | 2,003 |
| Simulation clocks including loader | 3,713,088 | 1,943,817 |
| Sum of launch-to-exit intervals in clocks | 247,098 | 223,205 |
| Model retirements | 8,709 | 2,865 |
| Distinct retired mnemonics | 35 | 35 |
| Distinct ordered adjacent mnemonic pairs | 195 | 153 |
| Compared running/OE/driven-value records | 2,226 | 1,077 |
| Complete queued SPI frames decoded | 92 | 47 |
| Interruptions with CS active | 4 | 4 |
| Mismatches | 0 | 0 |

All 39 gate launches matched their RTL counterparts including the complete
encoded case and compressed pin record. No failing legal seed or ambiguous
case required minimization. The three expected comparator failures per run
flipped a driven P0 level, P0 enable and running bit separately. The audit
also decodes select, clock edges, bit order and MOSI from the observed
pins against a separate byte computation over the producer instructions.

## Scope and bounds

Prior random traffic in experiments/full_duplex_isa/rtl_vectors.py and
verification/test_full_duplex_isa.py varied bytes and service, and the
full_crc campaign varied corruptions. The TX cancellation equivalence
bench varied control inputs. Here program composition itself changes.

The [generator](../../experiments/combinations/generate.py) uses Python
Random(0xDACE0000 + ID), IDs 0 through 63 inclusive. ID modulo four
selects GPIO, FOLD/subroutine, cyclic storage or queued SPI with storage.
Each family has 16 images. A bounded grammar shuffles tails and selects
operands, branch conditions, pin masks, loop limits and producer operations.
The closure checks cover loops up to 255, a jump to word 63, maximum
65,535-cycle DELAY and FOLD extra delay, FOLD zero, calls, serial bit
shifts, pin release/reacquisition, CRC operations and cyclic GET_TX over
1/3/4/5/8/15/16 bytes. ID 24 runs 131,095 clocks. ID 29 runs 65,596.
Queue cases cover all four modes in both bit orders, half-periods 3/4/7/13,
empty completion timeout and acknowledgement, producer bursts up to ten,
completion waits, pop and drain. The gate subset retains all these queue
modes, both long cases, all four terminal-word jumps and each abort type.

The first 24 images each run once with an interruption and again after
a full reload through the pins. RTL covers eight STOPs, eight resets and
eight deselections. Gates cover five each. STOP is issued in time for
the scheduled acceptance edge. Reset/deselection require asynchronous
pin release, then reset and rearm. A fresh reload must run through HALT.
Truncated SPI frames count separately. Abort does not undo peripheral effects.

The [bench](../../experiments/combinations/bench.sv) uses only top-level
ports. It checks every SPI response and launch edge, detects unknowns
and faults, checks release and records changes in running, output enable
and masked pin values each clock. Disabled data bits are ignored.
The existing CyclicPlayback/Minimal/QueuedEngine model starts from
equivalent configuration. The loader is checked in HDL. Retirement and
pair counts come from the model within each launch, excluding stalls
and boundaries. They do not measure internal gate toggle coverage.
Steady peer inputs include a seed-selected P2 and high MISO. No varying
MISO, arbitrary asynchronous edges, electrical checks, unbounded random
code, illegal-opcode campaign or proof of all internal states is implied.
Each execution has a 160,000-clock model bound and each simulation a
12-million-clock watchdog. No SDF or new physical timing claim.

## Reproduction and records

The original run used Python 3.12.7 and Questa Intel Starter 2023.3 at a 20 ns clock period. For replay use Python with assertions enabled and [Icarus](../TECH_STACK.md#simulate-the-rtl) on PATH. RTL uses no PDK.

<details><summary>SHA-256 provenance and archive hashes</summary>

Hardware baseline cd0ee558502e92863050afbb81aa2e70c6501ccb. Gate simulation uses the
[main storage archive](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51979229600)
from 38cb31e6b459d493d30bfd337c1a469901118155, attempt 1, LibreLane
3.1.0, ihp-sg13cmos5l e73adb4045731ddec21634146d536380057f6a26.
All 11 guarded inputs match. SHA-256 identities follow.

    ZIP aeda5f79090600c3f36d02f354f014d5bd4af40852a0a48a9b0037ebfecec0c8
    Verilog d8eeb1d9c6d35fd0526058e84ee1f5c96575cbfa689964bfc5e0d799924ba23c
    RTL trace c94b8cc7518567c1ee6c7ae6b85e5a7280abfc6f4326185d4d20890c6bcd754e
    Gate trace 7f709f43c7aa12d61badfb1d01a361707ec19f3562fb829515653aa67f7bb254

</details>

Run from the worktree root. Supply the existing ZIP and the directory
containing sg13cmos5l_udp.v and sg13cmos5l_stdcell.v. Use the printed
run directories for RTL and GL. Keep the explicit gate ID list to
reproduce this particular subset. For a single seed use --ids ID
on the simulation command. Include earlier IDs in order to reproduce
prior loader state when needed.

~~~text
python scripts/check_fold_inputs.py --storage
python -m experiments.combinations.run
python -m experiments.combinations.run --archive "ZIP" --models "MODELS" --ids 0 1 2 3 4 5 6 7 8 9 10 11 15 19 23 24 27 29 30 31 60 61 62 63
python -m experiments.combinations.audit RTL GL
~~~

Both simulation directories contain
report.json with source, tool, hashes, invocation and subprocess exits,
cases.json with seeds, assembly and words, stats.json with retirement
histograms and cut schedule, cases.vec, expected.txt, trace.txt and
complete logs. All final commands exited zero. No RTL warnings. Gate
elaboration gave only 32 known port diagnostics for the unused X outputs
of clkload0 through clkload15. The [F5 experiment](KV260_F5.md) exercised the generated programs with internal FPGA peers.
