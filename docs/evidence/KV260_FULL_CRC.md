# Full CRC-16 SENT regression and attended KV260 demonstration

[Documentation](../README.md) · [Verification results](../COMPETITION.md)

> **Takeaway:** Job 2442 rejected both damaged uploads before driving a pin and replayed valid SENT frames.
> The 64-word image checks the host data and generates each frame’s CRC.

The public ASIC
top is unchanged. The board build selects synchronous FPGA reset, storage,
queue and FOLD. Keep the F3 firmware and executable together. The older F2
storage fixture cannot check the two admission failures.

## Permanent regression

From the repository root, without Python optimization, run in order

~~~text
python scripts/workflow.py test-model
python -m experiments.full_crc.rtl
python -m experiments.full_crc.audit RTL_RUN
python -m fpga.full_crc.prepare
~~~

Replace the audit path with the printed RTL run directory. The three
model tests run automatically under test-model. The five RTL suites use
Icarus locally. The last command uses the Windows UCRT64 Verilator setup
and writes a tested source bundle and checksum under a new runs directory.
The cyclic model starts at PLAY. The RTL regression checks actual SPI
transactions. Neither depends on another checkout.

Use wire(values) from experiments.full_crc.study, load and PLAY cyclically.
One to four samples, singleton duplicated, zero-seeded CRC-16/XMODEM
residue across the full list. The two skipped check bytes are at offsets
-5 and -1. Validate shape on the host. The image relies on empty RET
and the nonwrapping PC past word 63. Changing the tail can break rejection.

## Local evidence

204 model tests passed. Questa 2023.3, nominal 20 ns, no PDK. The five
suites and audit passed over 13,772,490 clocks and 13,649 SPI requests.
All 1,184 negative trials kept outputs released, including all 288
one-bit errors, 384 sampled pairs, 510 isolated residue-byte errors and
two smoke cases. Verified 69 frames, every CRC4 value, 22 interrupts and
four deliberately altered trace controls. A deliberate four-bit CRC
collision passed as expected. See RTL_RUN/report.json
and runs/audit.log for commands, hashes, exit codes and scoreboard totals.

The board driver and capture fixture passed Verilator 5.026 simulation
in runs/full-crc-fpga-g9d1w1mf. The build emitted compiler warnings in
Verilator headers and generated code.
This is internal P0 monitoring at about 20 MHz. The 50 MHz SENT clock
counts are retained, so external SENT rate compliance is outside scope.

## Job 2442 review

Job 2442 ran the F3 fixture with capability FF. The returned files matched the source archive and submitted hashes. The results from
the capability line through PASS matched exactly. At 19.986 MHz, high
residue fault 0x93 at PC 13 took 109 ticks. Low residue fault 0x02 at
PC 64 took 108. Both reported zero edges and zero drive. After recovery
and again after STOP, the driver checked 80 edges over four frames with
correct CRC4 and first timestamp 2955. No reupload was needed for replay.

Vivado 2025.2.1 build 6403652, xck26-sfvc784-2LV-c, packet profile,
build exit 0. Both timing summaries and build log agreed. Setup slack
+38.621 ns and hold +0.013 ns across 7,115 endpoints, zero total negative
slack, pulse-width slack +2.000 ns. No unconstrained internal endpoints
or clockless registers. MMCM_X0Y3 and 49.990 ns clock ancestry passed.
All 6,285 routable nets routed, zero routing errors, DRC or methodology
findings. No critical warnings or errors found. Ordinary warnings included
generated IP connectivity, multiple clocks, GPIO overrides, reset activity
in power estimates and Tcl hook packaging. The physical hook ran and is
in the verified source bundle. Retain the bundle for reproduction.
Recheck the narrow 13 ps AXI GPIO hold path on any rebuild.

The complete fixture used 3,795 CLB LUTs (3.24%) and 2,664 registers
(1.14%), zero BRAM, URAM or DSP. The increase over job 2441 of 52 LUTs
and one register includes a different capture fixture.

<details><summary>SHA-256 provenance and archive hashes</summary>

RTL baseline 38cb31e6b459d493d30bfd337c1a469901118155.

[Program](../../experiments/full_crc/sent.asm) SHA-256 over 64 big-endian
24-bit words is 277e2cde583fbfd672d7591174e99f946bd5dfc437ac0d5fc8d2d24a62569922.

All 88 collection hashes passed. The submitted manifest matches the build
manifest, both archived binaries match those hashes and the firmware
matches the routed wrapper BIN. All 23 source entries plus the manifest
reproduced from fixture commit ef5b5aa9c30c8d7e77a8ebe1f237747b27deff94.
The six staged RTL files match 38cb31e, with queued_transfer renamed .sv.
The returned image matches the 64-word digest above. This verifies source
and artifact identity without a separate Vivado rebuild.

~~~text
c33cae4bbb6246bd3d5f1cb831af0e0125538ff6ce4b946c9bb6268217de405b  protocol_demo
96d7403bf1f0b6479b59dd62b342f75fb52f94923d0eba1d04c80e06f479c47c  protocol_demo.bin
2897f1bdebe972f6d380fdfa7f9b9491f6af25393595f654f8acdcb931c6c56d  kv260-job-2442-build.tar.gz
27cc67367c554f5992b669f530af4b202b17dc94474ec2f7a72c6ab215ccb0ef  full-crc-job.log
~~~

</details>

## Functional gate replay of the CRC-16 SENT image

This local check uses [GDS run 51892101097](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51892101097),
artifact 17893989347 from 142a12e. The 11 ASIC inputs are identical to
merged main a117d3c. Only the routed Verilog from the tt_submission
subdirectory is compiled alongside the CMOS5L functional models and the
bench. No ASIC RTL files from the ZIP are compiled.

To reproduce, use Python with assertions enabled and [Icarus 13](../TECH_STACK.md#simulate-the-rtl) on PATH.
Use the exact archived ZIP and a directory containing sg13cmos5l_udp.v
and sg13cmos5l_stdcell.v (hashes pinned in [the driver](../../experiments/full_crc/gl.py)).
Keep the cell models and archive outside version control. Set $rtl to the
directory printed by the full RTL run. Supply $zip and $models as paths.

~~~powershell
python scripts/check_fold_inputs.py --storage
python -m experiments.full_crc.rtl
python -m experiments.full_crc.audit $rtl
python -m experiments.full_crc.gl $zip $models $rtl
~~~

The last command regenerates all five suites, requires identical vectors
and compares the ordered event logs to RTL. It scores the gate trace with
the software model and SENT waveform checker. It also checks every SPI
reply, storage write, fault, PC and output release in the bench. The
mapped monitor observes entry into REPLY (all three retained phase bits
low) and reads the registered response after the acceptance edge.
It samples the payload before the shift. The original SPI acceptance
cycle assertion is retained. These internal names and encodings are
specific to this netlist. Do not reuse them on a different layout.

Use report.json in the printed GL directory for exact source and model
identities, command arguments, exit codes and group results. Require
passed=true and all five groups. This is functional simulation at 20 ns
without SDF. Physical timing remains covered by the original routed STA.
