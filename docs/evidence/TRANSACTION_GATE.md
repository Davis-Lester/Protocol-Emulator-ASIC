# Change retry behavior by loading a program

[Documentation](../README.md) · [Verification results](../COMPETITION.md)

> **Takeaway:** The routed design matched the model when the host switched retry policies.
> The 64-word image suppressed a repeated write that the 56-word image forwarded.

## One-minute demo

From the repository root with Python 3.12, run
`python -m experiments.transactions.demo --export`. This offline model demo
prints nine rows and saves packed images and an example host exchange in
a new runs/policy-example-* directory. It initializes each policy separately.
The RTL and gate tests below perform the switches on one continuously
clocked instance per simulation.

1. Send the same bad CRC, valid write and identical retry under each policy.
   The valid packet is A5 01 10, data 00 through 0F, then FA A6. Only the
   last bit changes in the bad packet. All bad packets must be silent.
2. Watch the SPI byte count on retry. The shorter ACK still identifies
   the pending request. A sender that missed it can retry the same bytes.
3. Reload the first program and observe the original behavior return.

| Program | UART reply for both valid attempts | First SPI bytes | Retry SPI bytes |
|---|---|---:|---:|
| 56-word forwarder | 5A 01 10, data 00 through 0F, FA A6 | 16 | 16 |
| 64-word transaction | 51 FA A6 | 16 | 0 |
| 56-word restored | Full echo again | 16 | 16 |

The hardware and pin assignments stayed fixed. After quiescence the host
issued STOP, reloaded instructions, restored the same configuration and
started again. No chip reset or execution-time host assistance. There is
a service gap during loading. Host SPI uses ui_in bits 0, 1 and 2 in clock, data,
active-low select order and uo_out[0] for return data. Emulator UART RX/TX
use uio 2/1. SPI clock, MOSI, MISO and active-low select use uio 3/4/5/6.

## What the measurements support

At 50 MHz nominal, UART 16 clocks/bit and SPI 3 clocks/half-cycle, the
[cycle model](TRANSACTIONS.md) measured **137.19 kB/s** versus **98.38 kB/s**
of useful payload over balanced 1-16 byte stop-and-wait traffic. The
shorter reply saves time. Both programs use the same transfer hardware.
The transaction image fills all 64 words.

| Matched model, RTL and gate simulation | Windows | Simulation clocks including setup |
|---|---:|---:|
| Request handling, channel faults and interruptions | 637 | 3,887,342 |
| Malformed input followed by another request | 40 | 509,790 |
| Policy reload and restore | 9 | 270,302 |

The [pin checks](TRANSACTION_RTL.md) covered 168 single-bit request errors,
21 bad stops, 20 truncations and 21 interruption points across STOP,
reset and deselection. The sender completed 128 transactions in 288
attempts with 1,088 ordered SPI bytes in 945,904 clocks (57.51 kB/s).
ACK loss and damage were scripted at the sender, with the retry schedule
checked against the observed replies offline. The model starts from
equivalent configuration. RTL and gate simulations also test host loading.
The independent decoder checks UART boundaries, SPI edges, bytes and ACKs.
The scorer exercises wrong expectations for sequence, repeats, conflicting
data and stale requests. Pairing the main gate record with the gap RTL
record failed the case check as intended.

**Limits.** Use one immutable outstanding request and ordered delivery.
An immediate repeated sequence with changed data can receive a misleading
ACK. Old frames after sequence reuse can be accepted again. At cut 4,212
all 16 SPI bytes had completed before the ACK. A restart and replay
produced 32 total. Interruptions can also leave partial writes. Resolve
unknown outcomes externally. SPI completion gives no peripheral
acceptance guarantee. Use the tested 1,500-clock post-request deadline
only at this profile. A 288-clock idle gap could still lose the next
request after truncation. 320 passed the sampled cases.

## Provenance and replay

<details><summary>SHA-256 provenance and archive hashes</summary>

Base cd0ee558502e92863050afbb81aa2e70c6501ccb. The 11 normalized inputs
in [the storage manifest](../../scripts/store_inputs.json) match the
[archived submission](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51892101097)
from 142a12e05a88319ba3536bac69b55c3e46dbbf98. SHA-256 identities follow.

    store_inputs.json (LF) 7e923eaa9b9b6164ddb777f5872eafa8de89ae6dc8b798a160dc17230ecae284
    tt_submission.zip     7fd2c9e95b8526bf3caa635f4f69a7def1ce05d9fa3f8c25ac378edbe4961ea0
    mapped Verilog        d8eeb1d9c6d35fd0526058e84ee1f5c96575cbfa689964bfc5e0d799924ba23c
    56 words, packed      1f4fdb5c95bc0976df63343dc450c21851173f0fe9736a51530132702ea44ca2
    64 words, packed      96cf3c8746cbed6771072f72f10767808da747826a67258290bcbf7fd784559a

</details>

Run with assertions enabled. First follow the [RTL commands](TRANSACTION_RTL.md)
and run the swap command below. For gate replay, use the existing ZIP and
directory containing the pinned CMOS5L UDP and standard-cell Verilog
models. The [runner](../../experiments/transactions/gl.py) checks inputs and
LF-normalized vector and event hashes. Substitute actual paths and run
the last command once for each corresponding pair (main, gap, swap).

    python -m experiments.transactions.swap
    python -m experiments.transactions.gl "<zip>" "<models>" main
    python -m experiments.transactions.gl "<zip>" "<models>" gap
    python -m experiments.transactions.gl "<zip>" "<models>" swap
    python -m experiments.transactions.evidence <suite> <rtl-dir> <gate-dir>

Questa Intel Starter 2023.3 ran functional CMOS5L gates without SDF.
All three gate simulations had 32 optimizer warnings, two per clock
dummy load with unused output X. The verifier checks all 16 instance
names and rejects unexpected diagnostics. No new physical qualification
or board result is claimed.

Pass the matching RTL and gate output directories to the evidence command.
It checks the mapped benches and original report hashes, rescores the
traces and writes a receipt for each suite. See [job 2444](KV260_F5.md)
for the subset replayed with internal FPGA peers.
