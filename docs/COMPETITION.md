# One layout, three programs, four runs

[Project](../README.md) · [Documentation](README.md) · [Layout gallery](guides/layout.md)

## What changed between runs

The Programmable Protocol Emulator lets a host change how eight pins
behave after fabrication by loading up to 64 instructions over SPI. On a
single simulated instance of the routed design, a sensor pulse generator
became a remote-control encoder, then a UART-to-SPI bridge, then the
original sensor with new data. The bridge rejected a damaged packet and
transmitted the validated payload over SPI while replying over UART.
The same sequence ran on one FPGA bitstream with internal peers. The
engine stopped between programs and stayed selected without a chip reset.

The distinction that matters is **what changed**. The first two switches
replace executable behavior. The last load restores exactly the first
instruction bytes with a different data list. No ASIC wiring changes
between phases. The result is digital evidence for post-fabrication
programmability. No fabricated device or external peripheral is claimed.

A second FPGA demonstration changed the wire rules themselves.
[Job 2444](evidence/KV260_F5.md) loaded three programs designed after layout
on one selected instance without another reset. Kite encoded four pulse
widths, Rill answered timed challenges and Tern reversed two shared data
lanes for selected tokens. A separate program swap changed how a repeated
request affected the peripheral. These tests used internal digital peers.

## Test a new behavior

Read the [wire contracts](../experiments/invented/SPEC.md) before
running the [invented protocols](evidence/INVENTED_PROTOCOLS.md). Compare the
[retry policies](evidence/TRANSACTION_GATE.md) with the same request stream.
From the repository root, run these offline with Python 3.12.

```sh
python -m experiments.invented.run --model
python -m experiments.transactions.demo --export
```

Expect 7,205 changes with eight detected mutations. A retry forwards
another 16 bytes under the 56-word policy. The 64-word policy suppresses
the adjacent duplicate within an ordered session. Restart can repeat a
write. The [instruction study](evidence/PROGRAM_COMBINATIONS.md) compared 64
generated programs in RTL and 24 of them on functional gates.

## Follow the pins

| Loaded program | Words | Expected observations | STOP to next launch at 50 MHz |
| --- | ---: | --- | ---: |
| SENT | 64 | P0 sends 123456 and ABCDEF, 40 edges | 33,840 clocks / 676.80 us |
| NEC | 29 | P0 sends 34 CB 96 69, 70 transitions including release | 57,296 / 1,145.92 us |
| UART/SPI | 47 | Bad CRC silent, then reply 5A 01 01 FB 96 E9 and SPI FB | 71,120 / 1,422.40 us |
| SENT restored | 64 | P0 sends 000000, FFFFFF and 801122, 60 edges | End |

Values are hexadecimal. The intervals include host checks, guard time,
configuration and data staging. They are measured interruptions for
this loader. STOP aborts work. Drain transfers first. See the
[pin map and load order](info.md) and [exact host vectors](../experiments/protocol_swap/replay.py).

- The 50 MHz test uses a 20 ns system clock. Host mode 0 SPI uses
  eight clocks per half-cycle (3.125 MHz). The bridge uses 435 clocks
  per UART bit (about 114,943 baud, 8N1), a 7,500-clock timeout and
  mode 0 SPI at 1,280 clocks per half-cycle (19.53125 kHz). All eight
  SPI rising edges overlap the UART reply. These are tested settings.
  The bridge case covers one payload byte and digital loopback.
- The [45/47-word policy test](evidence/REPROGRAM_REGRESSION.md) holds the input
  constant. Both programs reply on UART. Only the 47-word image also
  forwards the validated byte on SPI. This is a separate RTL test.
- The [64-word SENT program](evidence/KV260_FULL_CRC.md) checks a zero-seeded
  CRC-16/XMODEM residue on the uploaded list before driving P0, then
  generates SENT CRC4. The host checks list shape and packs one to four
  samples, duplicating a singleton. Across five functional gate suites
  1,184 negative trials kept outputs released. A deliberate four-bit
  collision passed. CRC detects errors with limits. It does not authenticate
  the sender or protect the instruction memory.
- Earlier programs include standalone SPI controller modes 0-3, UART,
  7-bit I2C controller, JTAG, SWD and PS/2. Their own pin maps, clock
  budgets and test records apply. Recalculate the [earlier timing profiles](legacy/examples.md#run-the-pin-tests)
  before using them at 50 MHz.
  I2C needs pull-ups and lacks multi-controller arbitration. NEC is an
  envelope without an optical carrier. USB and Ethernet are historical
  reference designs and cannot be selected on this top.

## Reproduce without an EDA installation

Use Python 3.12 from the repository root with assertions enabled.

~~~text
python scripts/check_fold_inputs.py --storage
python -m scripts.verify_entry
python scripts/workflow.py test-model
~~~

Expect 11 guarded inputs, image lengths 64/29/47/64, 204 loaded words,
267 host commands and 211 software tests including five transaction
tests added to the 206-test baseline. The [checker](../scripts/verify_entry.py) assembles the actual
programs and verifies the exact command stream. No simulated pins are
inferred from this step. For saved traces, replace PACK with the directory containing the
rtl and gate trace folders from the offline demonstration.

~~~text
python -m scripts.verify_entry --trace PACK/rtl --trace PACK/gate
~~~

This checks both saved Windows traces byte for byte, replays the models
and rejects six mutations per trace. For either original submission, append --archive followed by its quoted
path to check the ZIP, embedded commit and run, physical inputs and
routed Verilog. The original gate runner specifically requires the
candidate ZIP from 51892101097. The traces are recorded evidence. For fresh simulations
follow the [functional gate replay](evidence/PROTOCOL_SWAP.md) with the original archive
and matching functional CMOS5L models. No SDF was applied. Timing comes
from the original routed static timing analysis.

## Evidence by revision

| Record | Scope |
| --- | --- |
| [Candidate used for gate replay 51892101097](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51892101097) | 142a12e05a88319ba3536bac69b55c3e46dbbf98, attempt 1, artifact 17893989347. IHP CMOS5L, 8x4, 20 ns, setup +2.321 ns, hold +0.169 ns, utilization 43.196%, 25 GL shards and 10 prechecks passed. |
| [Storage main GDS 51979229600](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51979229600) | 38cb31e6b459d493d30bfd337c1a469901118155, attempt 1. Same 11 physical inputs and reported margins. All 25 functional shards and 10 prechecks passed on this run too. |
| [Later program replay](evidence/PROTOCOL_SWAP.md#functional-gate-level-replay) | Software and verification head cd0ee558502e92863050afbb81aa2e70c6501ccb carries the tests with identical guarded physical inputs. Its evidence reuses the routed design. One RTL and one gate simulation each ran 3,980,576 clocks. Both produced the same 240 records including 225 driven-pin changes. Gate warnings concern unused outputs of 16 clock loads. |
| [FPGA job 2443](evidence/KV260_SWAP.md#job-2443-review) | One bitstream at 20.003 MHz, 14,304 samples and 228 events, four comparator mutations caught. Internal peers ran at scaled wall-clock rates. This is separate from ASIC timing. |
| [FPGA job 2444](evidence/KV260_F5.md) | F5 at 20.005 MHz. 28 batches matched 53,168 expected changes. The three invented protocols and 56/64/56 retry policy used separate no-reset sequences. The fixture reset between batches. |

Both attempt-1 archives contain byte-identical routed Verilog, OASIS
and LEF. Raw ZIP and GDS bytes differ. The GDS streams match after
zeroing only the 60 BGNLIB and BGNSTR timestamp records. The nominal
SPEF differs only in its DATE line. Both runs used LibreLane 3.1.0 and
ihp-sg13cmos5l e73adb4045731ddec21634146d536380057f6a26.
The program replay used the candidate netlist. Main independently
produced the same netlist. Neither physical run itself executed the
later four-phase replay.

SHA-256, raw archive and member bytes, original Windows trace with CRLF

    main ZIP           aeda5f79090600c3f36d02f354f014d5bd4af40852a0a48a9b0037ebfecec0c8
    common OASIS       1e96b01045a0523eb14655e010494aeb3d993483008790b6d7cb1b3c114796b4
    candidate ZIP      7fd2c9e95b8526bf3caa635f4f69a7def1ce05d9fa3f8c25ac378edbe4961ea0
    routed Verilog     d8eeb1d9c6d35fd0526058e84ee1f5c96575cbfa689964bfc5e0d799924ba23c
    trace.txt          93094d6028e38ebd80db1a0433bca337626e31a82b20a0d353ba6c8624a80548

### Earlier frozen layout, independent evidence

The [I2C baseline](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/45094314290)
at 94f9c75 and [PS/2 Echo](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/46066892579)
at 759216b used byte-identical routed Verilog and OASIS. The 60-word
Echo program added keyboard behavior on the [frozen engine](../config/frozen-engine.json)
at a44dfb0. The [gate-level results](legacy/README.md#the-first-layout-reuse-test)
cover parity, acknowledgements, timeouts and recovery. This comparison
spans two builds at 50 ns. It establishes layout reuse independently
of the newer 20 ns storage design. Physical keyboard testing remains open.

## AI-assisted workflow and attribution

I used Codex and ChatGPT 6.3 Astra to explore architecture choices, draft RTL, testbenches and assembly programs, and refine the diagrams and documentation. ChatGPT 6.3 Astra generated the [layout views](guides/layout.md) from routed design data. The lighting and layer separation are illustrative.

I checked the design against evidence at several levels. Each check answers a different question.

- **Program behavior.** Differential tests compared RTL pin activity with the software model and independent wire decoders. Negative controls changed expected bytes, timing or pin ownership to check that the scoreboards caught errors.
- **Routed hardware.** The [official Tiny Tapeout GDS run](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51979229600) passed all 25 functional gate-level shards and 10 prechecks. The routed timing reports support the 50 MHz claim. Functional simulation checks behavior separately.
- **FPGA execution.** I ran [job 2442](evidence/KV260_FULL_CRC.md) to check corrupted uploads, [2443](evidence/KV260_SWAP.md) to switch programs without reset and [2444](evidence/KV260_F5.md) to exercise new protocols and retry policies. These tests used internal digital peers on a KV260. They do not establish external electrical compatibility or performance on fabricated silicon.

See the [project license](../LICENSE).
