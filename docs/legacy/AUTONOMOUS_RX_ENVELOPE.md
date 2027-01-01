# Autonomous RX operating-envelope experiment

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Local Codex owns local/autonomous-rx-envelope from a5ab0d8. This experiment
uses the production core from the autonomous RTL candidate and its
existing 16-word UART reply program at a nominal 20 MHz clock.

The native C++ driver provides external RX levels to P2 and samples P1
through an independent center-sampling UART decoder. The sampling clock
and UART bit time are explicit in the test. The driver advances the
external input on a quarter-cycle grid, including transitions between
rising clock edges. Input synchronization remains in the production core.

For eight-bit data integrity tests, the loaded image replaces its BRRX
instruction with a JMP to the existing MOV_RX_TX. This produces an
unconditional echo using the same hardware. Patterns include A5, 00, FF,
55, AA and deterministic pseudo-random bytes. A separate long case uses
the original conditional reply image. The host is inactive throughout
each stream after accepting START.

## Cases and acceptance

The suite includes 62 cases offering 43,521 frames before recovery trials.

| Group | Stimulus |
| --- | --- |
| Sustained | Five 2,000-frame nominal streams with different initial phases |
| Offset | Eleven input bit periods, four quarter-cycle phases, 256 frames each |
| Saturation | Eight gaps from zero to 25 clocks between 2,000-frame streams |
| Bursty | 2,000 frames with deterministic variable gaps and faster input bits |
| False start | Short low pulse before 256 valid frames |
| Bad stop | One malformed frame |
| Overload | 2,000 frames at a much shorter input period |
| Conditional replies | 2,000 requests using the original A5/EE program |

Every sustained, false-start and conditional case must produce the
expected number of correct replies without faults. Other timing and gap
cases measure limits and may fail. A bad stop must produce framing fault
0x81. Every case must support STOP/CLEAR cleanup. Each limit case is
followed by a 16-frame clean echo after STOP/CLEAR and program reload,
with no reset between the failure and recovery.

The CSV records reply mismatches, FIFO maximum occupancy, input requests
overlapping replies, terminal faults and sticky flags. Maximum latency
is measured from request start to reply start. Reply throughput is
calculated from the first and last completed reply sample, using
80 million quarter-clock steps per nominal second. The offered rate
uses each case's input frame interval and configured gap.

## Reproduction and interpretation

The completed run is runs/autonomous-envelope-asf322dy. Verilator 5.026
and GCC 14.2 completed all 62 cases. Fifty cases passed their full
data check and twelve exposed an intended error or workload limit.
All twelve follow-up recovery streams passed after STOP/CLEAR and
reload without resetting the core.

| Measurement | Observed result |
| --- | --- |
| Nominal long streams | All 10,000 frames echoed correctly across five phase cases |
| Nominal sustained reply rate with 25-clock gaps | 11,331.44 frames/s |
| Tightest tested gap passing 2,000 echo frames | Three clocks, 11,474.47 frames/s |
| Back-to-back requests | Overflow fault 0x82, 1,160 complete replies |
| One-clock gaps | Overflow fault 0x82, 1,741 complete replies |
| Gapped input baud offsets passing all four phases | Nine sampled points from −3.867% to +4.192% |
| +6.422% input baud | 111 incorrect replies per 256-frame trial, no core fault |
| −5.691% input baud | Framing fault 0x81 |
| Bursty faster sender | All 2,000 echoes correct |
| Short false start followed by valid traffic | All 256 echoes correct |
| Original conditional A5/EE program | All 2,000 requests correct with 25-clock gaps |

The three-clock result applies to the unconditional echo image. The
conditional image has a data-dependent branch path and was tested here
with 25-clock gaps. The three-clock test offers one frame every 1,743
clocks. At a nominal 20 MHz that is 87.15 µs per reply. Finite buffering
absorbs short bursts but cannot sustain an input rate above the program's
long-run reply rate.

The clock-offset trials have 200 idle clocks between requests to separate
sampling tolerance from service capacity. Offset is the incoming baud
relative to 20 MHz / 174. Faster input baud corresponds to shorter input
bit intervals. The sampled passing points do not establish every value
between them, every phase, or a hardware tolerance specification. FIFO
occupancy reached two in both failed nominal saturation cases.

At +6.422% the final flags were clear even though the independent checker
found wrong bytes. The receiver's start/stop validation cannot detect
every data corruption. A packet workload needing that protection must
supply a checksum, parity or another integrity mechanism.

Run python -m experiments.serial_rx.run_envelope in the existing Windows
native Verilator tool environment. The runner saves source hashes,
commands, tool versions, complete logs, program image, CSV and parsed
results under runs/autonomous-envelope-*.

This is behavioral RTL simulation. It does not simulate analog
metastability or pad effects. The nominal 20 MHz conversion assumes the
applied clock has that frequency. Input timing tolerance and long-run
service capacity are assessed separately using gapped and saturated
traffic. Finite passing samples establish the tested workload and
phase points. Routed timing, FPGA hardware and external electrical
interoperability remain separate evidence.
