# Isolated FOLD GDS candidate

Base da62d602b1627b8f889a32b1a75578b86591ff59. Local Codex owns branch
preparation and verification. Davis controls publication and CI launch.
Keep the qualified RC1 release separate. Do not merge these branch defaults
as a release decision.

Push fold-gds to Davis-Lester/Protocol-Emulator-ASIC. The ordinary gds.yaml
push path uses TinyTapeout/tt-gds-action@ttihp27a for ihp-sg13cmos5l.
The queued-gds workflow excludes this branch. Its guarded RC1 placement
edits and expected artifact hashes are specific to a different netlist.
Expect a fresh route with no inherited physical qualification. Viewer
deployment is skipped. No board or FPGA work is required.

The public ASIC top selects queue and FOLD, all earlier engine features
and asynchronous ASIC reset. Core defaults remain opt-in. The queue
pointer uses the same 32-bit zero extension as the mapped study. No
clock, pin, tile, physical config or SDC changes. Prior [mapping](FOLD_RTL.md)
showed mixed timing. The first route may miss 20 ns.

## Checks before push

- python scripts/check_fold_inputs.py matches eleven LF-normalized input
  hashes. Both feature-disable mutations were rejected on temporary copies.
- Yosys 0.33 read the six info.yaml files in order with read_verilog -sv,
  hierarchy -check -top tt_um_davis_lester_protocol_emulator, proc,
  check -assert and write_json. No overrides. Both parameters were one
  on top and core, FPGA_SYNC_RESET zero, queued instance present. Zero
  problems and only memory-lowering warnings. See runs/elab.ys and elab.log.
- python scripts/questa_engine.py --shard 7 and the full run without
  arguments passed on behavioral RTL. The added 11-word pin test loads
  over SPI, checks a set bit and clear bit with delay 7, branches on
  accumulated RX=2, measures both pulse widths and checks output release.
  SERIAL_CAPS must return 0x7f. Logs are under runs/questa-engine-hpeeu50a
  and runs/questa-engine-4fksvurf.
- python scripts/questa_reprogram.py passed the 45/47-word same-instance
  STOP/reload replay in runs/questa-reprogram-emq5b0yv. Questa 2023.3.
- python scripts/workflow.py test-model passed 201 tests. The separate
  workflow.py check passed infrastructure checks. Workflow YAML parsed,
  the push selects one physical workflow and the GL matrix has 25 shards.

## Review after CI

Require fresh extracted setup and hold at every corner, zero antenna,
fanout, electrical, DRC and LVS violations, official precheck and all
25 functional GL shards. Check shard 7 for FOLD PIN CHECK PASSED and
the separate queued STOP/reload replay. GL uses tt_submission from the
same workflow run and the normal commit/PDK identity guard. Review the
actual resolved PDK and tools. The short FOLD pin check complements
the model-driven SENT and NEC RTL comparison. It does not exercise
the entire two programs at gate level. Preserve logs and artifacts
before any decision on RC1. No GDS or GL result is claimed here.
