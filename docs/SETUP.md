# Run a program locally

[Documentation](README.md) · [Tech stack and RTL demos](TECH_STACK.md) · [Instruction set](ARCHITECTURE.md)

Use Python 3.12 with assertions enabled. Run these commands from the repository root. The first example needs only the standard library.

```sh
python -m tools.assembler programs/pulse.asm -o runs/pulse.hex
python -m model.engine runs/pulse.hex --clock-hz 50000000 --trace runs/pulse-50.csv --vcd runs/pulse-50.vcd
```

The demo assembles [pulse.asm](../programs/pulse.asm) and creates `runs/`. The second command writes a separate trace with the ASIC clock. P0 is bit zero of `uio_out`. Check `uio_oe` too. A zero there means the driver has released the pin. Clock 3 to clock 23 is 400 ns at 50 MHz. Pass `--clock-hz 50000000` explicitly because the model defaults to an earlier clock profile.

## Try a larger example

```sh
python -m scripts.verify_entry
python -m experiments.invented.run --model
python -m experiments.transactions.demo
```

The first command checks the four program loads and 267 host commands. The second runs three custom wire formats against independent peers. The third shows why losing an acknowledgement can cause an extra write. Each entry point supplies the peripheral configuration its programs need.

## Check a checkout

```sh
python scripts/workflow.py check
python scripts/check_fold_inputs.py --storage
python scripts/workflow.py test-model
```

These check repository structure, compare the guarded hardware files to the storage build and run the software tests respectively. None starts a layout or board job. For simulation prerequisites see the [verification guide](../verification/README.md). For archived traces and the exact netlist see [reproducing the results](COMPETITION.md#reproduce-without-an-eda-installation).
