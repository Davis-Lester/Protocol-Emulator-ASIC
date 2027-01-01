# Optional SPI storage on qualified FOLD

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Local Codex study on study/store-rtl at 4fd1a6dfb5b8aa5407b4154195c191b27daf127e
based on main 920f5d6e44e47705ceefca3bd82093b9e991c64c (FOLD 32a7db9).
This implements the stopped-upload proposal from 220ad3d and the padded
wire format from d355d6e. The study initially disabled storage by default. The integrated ASIC top enables it. No changes
were made to qualified branches, board builds, constraints or release hashes.

**Original study decision.** Advance the serialized implementation with cyclic GET_TX to
one separately prepared opt-in physical trial after reviewing main. A host
can replace a data list independently of program instructions. The same
store supplies raw byte sequences, counted reads, and changing sensor
values with CRC generation. There is no protocol selector. This is useful
for autonomous replay, with no increase in capacity beyond 16 bytes.
There is no support for simultaneously editing a playing list.

## Integration

The ASIC top at 142a12e enables serialized writes, cyclic GET_TX, queue
and FOLD. SERIAL_CAPS returns FF. The reusable core retains its opt-in
parameter. See the [release handoff](../HANDOFF.md) for the matched GDS,
gate-level and KV260 checks. Use python scripts/check_fold_inputs.py
--storage for this build. The unflagged guard targets the fallback.

## Interface

Select ENABLE_HOST_STORAGE=1 on the ASIC top. SERIAL_CAPS flag 7 requires
the byte and FOLD dependency chain (mask CF including the new bit). The
FOLD-only fallback returns 7F and rejects 20..27 hex. Select ISA v2, install a
valid program, keep autonomous TX disabled and the TX FIFO empty. Use the
[host codec](../../experiments/store_wire/host.py) on an exclusive SPI session.
All command numbers below are hex. Send opcode, length, payload, then
clock status, length and any reply bytes. Commands are admitted at the
last request bit. Probe again after reset or changing device.

| Command | Contract |
|---|---|
| 24 BEGIN | One byte N from 1 to 16. Replace any reservation while stopped. |
| 20..23 BLOCK | Four bytes in ascending order, offsets 0/4/8/12. Right pad with zeros. Ignore unused lanes. |
| 25 COMMIT | Empty payload. Require all N bytes exactly once in sequence. |
| 26 PLAY | One byte N matching the committed length, OR 80 for cyclic. Restart at PC and cursor zero. |
| 27 STATE | Empty payload. Return owner, declared N, filled. Owners 0..4 mean empty, uploading, ready, buffer run, stream run. |

Partial requests have no effect. After losing an ACK, inspect STATE before
continuing. Duplicate blocks and premature commits fail. Replacing a list
has no rollback. The upload has no payload integrity code or readback.
STOP cancels a partial transfer. STOP and HALT preserve committed data
for replay. CLEAR, program reload, serial reconfiguration, faults, reset
and deselection invalidate the list. Deselection requires reset to rearm.
Reserved storage excludes START, host TX writes and configuring autonomous
TX. Buffer mode uses ordinary counted reads. Cyclic GET_TX retires in one
clock and wraps at N. COUNT_RX is independent of that cursor. Incompatible
operations trap 95 hex and buffer overread traps 90. No ISA words changed.

The selected serializer writes lane zero on the acceptance clock and
reuses the fill count for lanes one through three. **Core integration
contract** — protocol_spi retains bytes 1..3 on payload[31:8] during the
next three clocks. A direct core driver must provide that same behavior
and must not issue another request during the tail. The master leaves
at least eight system clocks between CS/SCK transitions. Under the tested
continuous traffic, the first response shift occurs eight or more clocks
after acceptance. There is no busy poll. The comparison parallel
implementation is generated in scratch only and uses the same padded frames.

## Pin measurements

Questa 2023.3 at a nominal 20 ns. All host requests enter through physical
top-level SPI inputs. Compare every MISO response and the synchronized
admission edge. Use an independent bitwise CRC4 and pulse-duration checker,
WS2812B bit periods/high widths and an arbitrary raw MSB-first byte sequence.
The data oracle uses external pins. Internal probes measure acceptance,
write timing, error codes and abort state. The two enabled variants run
identical frames. The disabled control uses the same legacy workloads.

| SCK half-period in clocks | Nominal rate | 16 bytes through PLAY | Parallel / serial clocks from last write to COMMIT |
|---:|---:|---:|---:|
| 25 | 1 MHz | 375 us | 1650 / 1647 |
| 10 | 2.5 MHz | 150 us | 660 / 657 |
| 8 | 3.125 MHz | 120 us | 528 / 525 |

Wire times include two guard half-periods per transaction. Serial writes
take up to three more clocks (60 ns) within that budget. SPI rates are
simulation settings. No signal integrity or physical margins are inferred.

| Workload | FOLD host staging | Optional storage |
|---|---|---|
| 15-byte WS2812B | 34 words, 35 wire bytes including START, three running refills | 23 words, 46 wire bytes including PLAY, no refills |
| Ten SENT frames, five values twice | 59 words, 74 wire bytes, nine running refills | Unchanged 59 words, 46 wire bytes, no refills |
| Arbitrary repeated byte sequence | Legacy GET_TX requires host supply | One 11-word program for lengths 1..16, 10 clocks per byte including loop |

Wire counts exclude program installation and test-only status/negative
probes. The tested v2 installation costs 37 + 7W bytes. For WS2812B that
gives 310 versus 244 bytes cold. Long lists cost more to upload once than
staging one WS payload, but STOP plus PLAY costs only nine bytes. Both
WS outputs repeat every 22561 clocks (2216 lists/s at 50 MHz). First low
edge is at clock 3056 after START versus 0 after PLAY at half-period 8.
The SENT first falling edge is at 2850 for both. The five readings
123456, FFFFFF, 000000, ABCDEF, 801122 repeat every 167250 clocks
(1495 frames/s). The host enforces three bytes per sample. A wrong length
can be valid generic data and is not inherently a valid SENT list.

## Matched logic mapping

CMOS5L typical library SHA-256
6f3008e464f55d3813b9d1caecda3ac9d64fcc4fe850e2d36f329b57fcfc45f5.
Yosys 0.33, ABC 1.01 and OpenSTA 2.0.17. Identical FOLD plus queue,
20 ns ideal clock and engine_io.sdc. No wires, CTS, hold or extraction.
Six missing input delays and four unconstrained endpoints as in the
[FOLD baseline](FOLD_RTL.md). All worst paths start at reset_pipe[1].
Functional slack excludes launches from the reset synchronizer.

| Top | Area µm² | Cells | Flops | Worst ns | Functional ns | TNS ns |
|---|---:|---:|---:|---:|---:|---:|
| Pristine main | 279021 | 15354 | 2995 | -11.891 | -5.329 | -6248 |
| New source disabled | 278962 | 15462 | 2995 | -11.904 | -4.083 | -5775 |
| Padded parallel | 282747 | 16059 | 3008 | -12.341 | -5.756 | -7130 |
| Serial, counted only | 281558 | 15935 | 3008 | -12.483 | -5.035 | -6171 |
| Serial, including cyclic | 282712 | 15841 | 3008 | -12.470 | -3.562 | -5660 |

The full serializer adds 1.323% and 13 flops versus pristine main.
The parallel difference of 35 µm² is too small to decide area. A prior
equivalent spelling of the lane mux changed the gap to 1101 µm². Prefer
the serial candidate for its measured functional slack and single-bank
write if paired with this SPI receiver. Parallel remains simpler for a
standalone core. Both have identical external throughput. Worst reset
slack deteriorates by 0.579 ns for serial, so physical repair is a risk.

Cyclic selection costs an estimated 1153 µm² (0.41% of main) over the
serial buffer-only control, no new flops. Serial storage-to-TX slack
+18.708 ns, cursor-to-TX +16.131 ns, size-to-cursor +11.307 ns and
cursor feedback +15.626 ns. The counted-only image has no direct
storage-to-TX path. PC-to-cursor is -0.541 ns and PC-to-TX -0.216 ns.
The worst functional path ends at queue age[0]. Placement can change
these rankings. These numbers do not establish 50 MHz closure.

## Verification and reproduction

[Machine-readable results](results/STORE_RTL_RESULTS.json) bind the image and
mapped netlist hashes. Each enabled arm passed 1019 top-level SPI requests
over 3124702 clocks, 28 output windows and 6901 transitions. Tests include
all 47 incomplete cut points of a four-byte request, lost ACK, duplicate
block and commit, STOP, HALT, clear, program reload, serial reconfiguration,
ownership conflicts, trap recovery, padding, replacement and replay,
all 16 raw wrap lengths and all five SENT sample counts. Six reset and
deselection cuts canceled 12 serial byte writes relative to parallel.
Both arms produced identical outputs. Wrong-byte and one-clock edge
mutations were rejected in every scored window. The default-off control
matched all 681 transitions in both legacy workloads and refused all eight
commands. The broader default regression passed 201 software tests,
the full RTL pin suite, the 45/47-word STOP/reload replay and 259 FOLD
images over 7661410 compared clocks. These are simulations.

From the repository root with Questa on PATH, run one simulator at a time.

~~~text
python -m experiments.store_rtl.run
python scripts/questa_engine.py
python scripts/questa_reprogram.py
python -m experiments.fold_rtl.run
python scripts/workflow.py test-model
python scripts/workflow.py check
~~~

For the matched mapping use Linux/WSL with the same tool root and library
as the FOLD study. Retain the base commit in Git history. The first script
prints the new output directory to pass to the second.

~~~sh
python3 experiments/store_rtl/map.py "$TOOLS" "$LIB" "$(git rev-parse HEAD)"
python3 experiments/store_rtl/paths.py "$MAP_DIR"
~~~

Local evidence under ignored runs/ is store-pins-oy6cfu2v, store-map-2fapp60_,
suite.log, questa-engine-2ipsi3vu, questa-reprogram-shhx2yz4 and
fold-rtl-uqk3dwrg. The original mapping record identifies the starting
commit and input hashes before the source commit. Those exact input hashes
and the three simulated/mapped core texts were checked against 4fd1a6d.
An earlier comparison checked vector row numbers across different probes
and assumed identical write counts even on aborted transfers. Final checks
compare actual traces across arms and enforce the exact cancellation delta.

**Historical study boundary.** The original FOLD input guard remains pinned to the
qualified sources. This study is not staged for a push. For a future trial
prepare a separate top with this parameter enabled, check capability FF
and real SPI transactions in GL, and pin a new input manifest. Keep the
FOLD fallback. Require extracted 20 ns setup and hold, electrical, antenna,
DRC/LVS and precheck passes plus existing GL coverage before integration.
No external CI, GDS or KV260 was launched for this study.
