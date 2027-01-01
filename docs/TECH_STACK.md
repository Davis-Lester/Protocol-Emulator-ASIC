# Tools behind the Protocol Emulator ASIC

[Documentation](README.md) · [First program](SETUP.md) · [Measured results](COMPETITION.md)

**Start with Python 3.12.** The assembler, cycle model and reference peers run without a hardware simulator. Add **Icarus Verilog** to simulate the chip itself. The layout and FPGA tools are only needed to rebuild those implementations.

## What runs where

| Stage | Tools | What they produce |
| --- | --- | --- |
| Program design | [Python assembler](../tools/assembler.py), protocol assembly, [FOLD encoder](../experiments/minimal_delay/model.py) | 24-bit instructions and host data for a 64-word engine. |
| Software verification | Python standard library, `unittest`, cycle models and wire decoders | Expected pin transitions, timing, CRCs and recovery behavior. |
| RTL simulation | Verilog RTL, SystemVerilog benches, Icarus `iverilog` and `vvp` | Execution of real SPI loads and timed pin traffic. Python compares the observations with the model. |
| Shared pin tests | GNU Make, Icarus, cocotb and pytest | The [standard test bench](../test/README.md) and machine-readable test results. |
| Waveform inspection | GTKWave or Surfer | Interactive inspection of VCD or FST files. The automated comparisons work without a viewer. |
| FPGA fixture simulation | Verilator and C/C++ build tools | Local checks of the [FPGA monitor and stimulus](../fpga/validation/README.md) before a board run. |
| Historical cross-checks | Questa Intel Starter 2023.3 | Original simulation records for several experiments. The current demonstration commands below default to Icarus. |

## Run the demonstrations

Run from the repository root in a Git checkout with assertions enabled. `python -O` disables checks. The scripts write their results under `runs/`.

### Python only

```sh
python -m scripts.verify_entry
python -m experiments.invented.run --model
python -m experiments.transactions.demo
python scripts/workflow.py test-model
```

The first command checks the hardware inputs, program hashes and host transactions. It does not execute RTL. The [setup guide](SETUP.md) also shows how to inspect one pulse at 50 MHz.

### Simulate the RTL

Put `iverilog` and `vvp` on PATH. Use the [Tiny Tapeout Icarus 13 package](../.github/workflows/gl-shards.yaml) for the closest match to the gate workflow. These commands compile the RTL directly and need no PDK, FPGA or proprietary simulator.

| Run from the repository root | What to check |
| --- | --- |
| `python -m experiments.full_crc.rtl smoke` | Two corrupt uploads produce no output. A correct upload recovers and generates SENT frames. |
| `python -m experiments.invented.run` | Kite, Rill and Tern match their independent peers. Eight deliberately wrong expectations are rejected. |
| `python -m experiments.protocol_swap.replay` | One instance runs SENT, NEC, a UART/SPI bridge and SENT again. |
| `python -m experiments.transactions.swap` | The same retry sends another 16 bytes with one policy and zero extra bytes with the other. |
| `python -m experiments.transactions.gap` | Forty adjacent packet windows test recovery. |
| `python -m experiments.combinations.run` | 64 generated programs exercise instruction combinations. |
| `python -B scripts/questa_reprogram.py --icarus` | The older 45/47-word STOP and reload test. The filename is historical. The flag selects Icarus. |

For the longer suites, follow the [SENT audit](evidence/KV260_FULL_CRC.md#permanent-regression) and [transaction replay and scoring](evidence/TRANSACTION_RTL.md#reproduce). Keep the run directory printed by the driver. A simulator exit code alone cannot establish that the output matched the expected trace.

The [shared simulator driver](../experiments/simulator.py) records the selected tool and uses each experiment’s command logger. Set `PE_SIM=questa` for an optional comparison with the original simulator. This setting applies to the demonstration modules above. The older standalone runner uses its own flag. Some historical research scripts still call Questa directly.

### Run the cocotb pin bench

With GNU Make and Icarus available, install the pinned [test dependencies](../test/requirements.txt) in a Python virtual environment. This is the separate [RTL CI path](../.github/workflows/test.yaml).

```sh
python -m pip install -r test/requirements.txt
cd test
make clean
make
python -m cocotb_tools.check_results results.xml
```

## From RTL to a routed ASIC

The [official Tiny Tapeout workflow](../.github/workflows/gds.yaml) builds the 8 × 4 IHP SG13CMOS5L design. [The layout guide](guides/layout.md) connects the measurements to the physical implementation.

| Tool or input | Role |
| --- | --- |
| Git and GitHub Actions | Identify the source, run the workflows and retain build artifacts. |
| Tiny Tapeout support tools, LibreLane and the IHP PDK | Supply the macro boundary, process rules, standard cells and implementation steps. |
| Yosys and ABC | Synthesize the logic and map it into the cell library. |
| OpenROAD and OpenSTA | Place cells, build the clock network, route wires and check setup and hold with extracted parasitics. |
| Magic, KLayout and Tiny Tapeout precheck | Generate or inspect physical views and check layout rules, connectivity and submission requirements. |
| Icarus and the matching CMOS5L Verilog models | Exercise the functional gate netlist in [25 shards](../.github/workflows/gl-shards.yaml). This does not measure path delay. |

**Replaying gates requires additional inputs.** Use the exact archive and cell models named in the [experiment record](evidence/README.md). The drivers check their hashes. The original candidate and main share the mapped Verilog but have different archive hashes. Icarus 12 can leave delayed cell signals undriven. Use the pinned Icarus 13 build for these models.

The separate [custom inverter experiment](guides/custom-macros.md) used Xschem, Magic, SPICE, KLayout and timing-only Liberty views. Its physical checkpoint belongs to an earlier design.

## From RTL to an FPGA

The [KV260 fixtures](../fpga/kv260/README.md) use AMD Vivado, Tcl and XDC constraints to build programmable logic for the Kria device. A cross-compiled AArch64 C program controls the fixture over AXI GPIO through Linux UIO. The ECE scheduler programs the board. The internal peers generate and capture digital traffic.

The FPGA has its own clock and timing reports. [Jobs 2442–2444](evidence/README.md#fpga-tests) demonstrate execution on that hardware. The ASIC’s 50 MHz timing claim comes from the routed ASIC reports.
