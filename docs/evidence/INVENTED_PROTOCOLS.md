# Three invented protocols on one unchanged layout

[Documentation](../README.md) · [Verification results](../COMPETITION.md)

> **Takeaway:** Kite, Rill and Tern passed the model, RTL and routed gate tests.
> One layout handled three wire contracts defined after routing.

Kite sends a byte using pulse widths. Rill waits for a challenge and
must answer on time. Tern has to let another device finish driving two
wires before it can respond. Each program exercises a different way to
control the same pins.

![Kite example for data byte 1B and check byte F0](../images/diagrams/kite.svg)

In this example the byte 1B splits into four pairs of bits, 00, 01,
10 and 11. The program sends them as pulses lasting 25, 41, 57 and
73 clocks. A longer delimiter separates the data from the check
byte. XOR with EB gives F0, so the four check symbols are 3, 3, 0, 0.
The drawing uses a permitted fixed gap to illustrate the encoding.

**All three contracts passed** in the cycle model, ASIC RTL and functional
simulation of the archived routed design. The [wire contracts](../../experiments/invented/SPEC.md)
were fixed before assembly. No wire rule
was revised.

These protocols were invented for this test. Timing, pin and data constants
come from the recorded seed. The rules were designed with knowledge of the
architecture. This was neither independent external specification nor a
search for worldwide novelty.

| Program | Words of 64 | Measured launch-to-exit clocks | Observed behavior |
|---|---:|---:|---|
| [Kite](../../experiments/invented/kite.asm) | 28 | 182,800 over 16 launches | 256 values, 2,304 pulses on P7 |
| [Rill](../../experiments/invented/rill.asm) | 43 | 150,631 | 296 replies and 40 malformed requests ignored |
| [Tern](../../experiments/invented/tern.asm) | 32 | 170,088 | 509 exchanges, 256 acknowledgments, 253 silent rejects |

**Kite** uses two FOLDs with different weights per quaternary symbol.
The engine derives both the variable delimiter and the XOR check from
the data. One image played sixteen 16-byte lists. Measured pulse widths
were 25/41/57/73 clocks and delimiter widths 98/114 clocks. Low gaps
were 14-20 clocks inside frames and 101 between adjacent frames in a
batch. The first pulse began at clock 5. Release followed the last pulse
by 17 clocks. This is a transmitter. The independent software receiver
rejects bad symbols, missing pulses, delimiter errors and incorrect checks.
The XOR check is a framing exercise with limited error detection.

**Rill** uses bounded polling of strobe P1, samples P5 and drives P3.
All eight challenges passed all 32 combinations of legal high and low
durations. Each challenge was also retried as a fresh valid request after
each of five errors. The peer held each of the three possible strobes high
for 80 clocks or omitted the second or third rise, allowing 100 idle
clocks for recovery. No host service or reset was needed. Replies started
12-13 clocks (240-260 ns) after the final falling edge. The response had
three pulses of 30 or 49 clocks, according to the transformed bits.

**Tern** samples two lanes per clock and reverses their direction only
for three token values. The peer submitted each byte once and appended
a known valid token after every invalid one. All 253 unrecognized bytes
were silent. The valid responses started 21-23 clocks (420-460 ns)
after the fourth falling edge, with both pins released during turnaround.
The program drove the selected pair for 17 clocks and its complement
for 35. The test checks output enable and peer ownership independently
of driven values. It does not model analog effects. Partial clocks have
no specified recovery and were not exercised.

## What was compared

One selected instance per simulation, reset only at initial power-up.
Host mode 0 SPI loaded Kite once, replaced its lists while stopped, then
loaded Rill and Tern in sequence. All 288 host commands and replies were
checked. No host configuration during execution. STOP ends each listening
phase. Exit-to-next-launch gaps were 45,775 clocks (915.50 us) for Kite
to Rill and 34,560 (691.20 us) for Rill to Tern. These include loading
and setup. The first gap starts at HALT. The second starts at STOP.
The supplied waveform uses eight clocks per host half-cycle.

RTL and gate simulations each ran 742,605 clocks at nominal 20 ns,
including setup. Both matched all 7,205 changes of running, output enable
and driven levels. The models start from configured state on each launch.
The [peer and decoder](../../experiments/invented/peer.py) import no ISA
code. Eight negative controls rejected a missing pulse, wrong digit,
wrong delimiter, check corruption, wrong challenge, extra reply, wrong
pin ownership and premature drive. The [bench](../../experiments/invented/bench.sv)
observes top-level ports only. No internal DUT writes or custom RTL.

The exercise proves support for these digital cases within the measured
limits. One program runs at a time. The intervals between programs are
real service gaps. This is finite synchronous stimulus, without jitter
qualification, external electronics, fabrication or board results.

## Reproduction

Use Python 3.12 with assertions enabled. The first two commands require
no EDA tools. For HDL use [Icarus](../TECH_STACK.md#simulate-the-rtl) on PATH. For gates
supply the [main GDS run 51979229600](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51979229600)
attempt-1 tt_submission.zip and a directory with the pinned functional
sg13cmos5l_udp.v and sg13cmos5l_stdcell.v. Substitute the three printed
directories in order on the audit command.

~~~text
python scripts/check_fold_inputs.py --storage
python -m experiments.invented.run --model
python -m experiments.invented.run
python -m experiments.invented.run --archive "ZIP" --models "MODELS"
python -m experiments.invented.audit MODEL_DIR RTL_DIR GATE_DIR
~~~

<details><summary>SHA-256 provenance and archive hashes</summary>

The wire contracts’ SHA-256 over LF text is
6e4d77f52563098ea30a1bb072ed9c4c7c6be39e597ebec44d6bd9df42f6e7f5.

The hardware baseline is cd0ee558502e92863050afbb81aa2e70c6501ccb.

All 11 inputs matched the archived main build at
38cb31e6b459d493d30bfd337c1a469901118155. The library revision was
ihp-sg13cmos5l e73adb4045731ddec21634146d536380057f6a26. No SDF.
SHA-256 identities follow, with program words packed MSB first.

    ZIP      aeda5f79090600c3f36d02f354f014d5bd4af40852a0a48a9b0037ebfecec0c8
    Verilog  d8eeb1d9c6d35fd0526058e84ee1f5c96575cbfa689964bfc5e0d799924ba23c
    Kite     e2ea4a7e02ecceae2141f35bdf013037bca4257fd2ab33f290b39cbe31eaadfa
    Rill     f069685bf455bc2123c430fbebebb42100932ebc2a971f9085e25f5e85cb3322
    Tern     1f9defa1cda28e2e86488fa43addf5c08c355f89933551f2d884639115008c89
    Trace LF d116f9d8a66595f0d1de650aa67d7bf747e00a9b1a00635b53564cef78a9f5a9

</details>

Each output directory contains report.json for command lines, exit codes,
versions, hashes and results. stats.json records every list and duration.
The saved vectors, hex images, pin and phase records agree across the
applicable runs. All commands passed. RTL had zero warnings. Gate
optimization reported only the known 32 unused output diagnostics for
16 clock loads. See [job 2444](KV260_F5.md) for the separate FPGA experiment.
