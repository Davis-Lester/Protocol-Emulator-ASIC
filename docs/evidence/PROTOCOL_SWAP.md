# Three programs on a single engine

[Documentation](../README.md) · [Verification results](../COMPETITION.md)

> **Takeaway:** RTL and functional gates produced the same 240 records through four program launches.
> The bridge clocked all eight SPI bits during the UART reply.

The first and last runs use identical instructions. Only the sensor
readings change. Between them the host loads two different programs
without resetting the chip. The vertical markers in the bridge trace
show where SPI sampled data during the UART reply.

![Saved gate trace showing sensor frames, the remote envelope and overlapping serial transfers](../images/diagrams/protocol-swap.svg)

[Read the results](../COMPETITION.md#follow-the-pins) · [FPGA validation](KV260_SWAP.md)

## Reproduce the RTL experiment

Run `python -m experiments.protocol_swap.replay` from the repository root
with Python assertions enabled and [Icarus](../TECH_STACK.md#simulate-the-rtl) on PATH. No PDK is used.
The [driver](../../experiments/protocol_swap/replay.py) assembles the images,
checks the 11 physical input hashes, and generates the host transactions.
The [bench](../../experiments/protocol_swap/swap_tb.sv) instantiates the ASIC
top once with its default parameters. Only the first six clocks use reset.
The clock period is 20 ns. Selection stays high. No hierarchical writes,
second DUT, firmware patch or simulator restart occurs.

The host clocks mode-0 SPI at eight system clocks per half-period. It
checks capability FF, stops and clears the engine, configures serial v2,
and uses BEGIN_LOAD, WRITE_WORD and COMMIT_LOAD. The bench checks every
reply and compares each loaded memory word with the assembled image at
START or PLAY. Each workload runs autonomously between the start
acknowledgement and the next STOP transaction. UART ingress is peer
stimulus on P2. SPI data is looped from P4 to P5.

| Phase | Words | Observed operation |
|---|---:|---|
| SENT | 64 | CRC-16 protected list 123456, ABCDEF, 40 edges on P0 |
| NEC | 29 | Address 34 and command 96 with complements CB and 69, 70 transitions on P0 including release |
| UART/SPI | 47 | Bad CRC ignored, valid A5 01 01 FB 96 E9 returned 5A 01 01 FB 96 E9 and transferred FB |
| SENT again | 64 | Identical first program with 000000, FFFFFF, 801122, 60 edges on P0 |

Values are hexadecimal. The first and last phases stop in the high gap
after a full list. NEC reaches HALT before STOP. The UART phase uses
435 clocks per bit, a 7,500-clock receive timeout and 1,280 clocks per SPI
half-period. The malformed packet precedes the valid packet by a 10,000-clock
idle gap. All eight rising SPI edges coincide with UART transmission.
The bench checks the popped loopback byte and waits through a 60,000-clock
observation window after the valid input, requiring empty queues before
STOP. STOP aborts execution. The host explicitly disables persistent TX
and queued-transfer profiles before returning to SENT.

| Transition | STOP to next accepted launch | At nominal 50 MHz |
|---|---:|---:|
| SENT to NEC | 33,840 clocks | 676.80 us |
| NEC to UART/SPI | 57,296 clocks | 1,145.92 us |
| UART/SPI to SENT | 71,120 clocks | 1,422.40 us |

These intervals include STOP acknowledgement, a 64-clock quiet guard,
the loader's own STOP and checks, configuration, image loading and any
data staging. Outputs remain released while stopped. These are measured
bench intervals, not minimum switch times. No uninterrupted service is
claimed.

The [scoreboard](../../experiments/protocol_swap/score.py) compares pin
changes and output enables at clock resolution with per-program software
models. The RTL alone carries state across all four phases. The model
starts each execution from its configured state. SENT also checks CRC4
and pulse widths. NEC checks complement bytes, leader and symbol timing.
The packet oracle checks full UART levels, SPI select, clocks, MOSI,
completion and overlap. Six mutated traces exercise the checks for a
shifted SENT edge, changed NEC width, premature packet output, wrong
UART bit, missing SPI edge and stale output enable.

Inspect report.json in the printed runs directory for commands, hashes,
timestamps and pass status. The trace contains only changes on driven
pins, plus acceptance, acknowledgement, packet input and completion
markers. The fixture exercises an NEC envelope without an IR carrier,
a SENT digital waveform and one-byte packet forwarding.

## Functional gate-level replay

The [gate driver](../../experiments/protocol_swap/gl.py) uses the archived
[storage submission from run 51892101097](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51892101097)
and the same pinned CMOS5L models as the [CRC-16 gate check](KV260_FULL_CRC.md#functional-gate-replay-of-the-crc-16-sent-image).
It verifies the ZIP and netlist hashes and compiles only the routed Verilog,
the two functional cell files and the adapted bench. No SDF is applied.

Set $zip to the verified tt_submission.zip, $models to the directory with
sg13cmos5l_udp.v and sg13cmos5l_stdcell.v, and $rtl to the passing
protocol-swap RTL run directory. Run from the repository root in PowerShell.

~~~powershell
python scripts/check_fold_inputs.py --storage
python -m experiments.protocol_swap.gl $zip $models $rtl
~~~

The gate bench observes the host entering REPLY and checks the registered
status after the acceptance edge. It retains every pin-level SPI reply
check and inspects all 204 loaded words through the mapped memory bits.
The forwarding image has one XFER_POP at PC 43. Its retirement is observed
at the transition to PC 44 with the byte in the mapped RX shift register.
The drain check requires zero pending and completed entries, empty FIFOs
and idle transmitters. These probes are specific to the pinned netlist.

Require a passing report.json and an exact match to the saved RTL trace
before accepting the model comparison. The scoreboard then repeats the
protocol checks and six trace mutations. The physical timing evidence
remains the original routed STA. No board timing is inferred.
