# Transaction RTL verification

[Documentation](../README.md) · [Verification results](../COMPETITION.md)

> **Takeaway:** The transaction RTL matched the model in 637 windows, including interrupted transfers.
> The tests show when a retry is safe and when a restart can repeat a write.

**Use only in an ordered, uninterrupted stop-and-wait session.** The
[64-word program](../../programs/crc16_transaction.asm) suppressed adjacent
retransmissions and regenerated ACKs. It cannot prevent duplicate SPI
effects if the engine restarts. Keep one immutable outstanding request
and the [model study's sender contract](TRANSACTIONS.md). Never treat
an absent ACK as proof that a peripheral did nothing.

## What passed

The unchanged default top at 50 MHz loaded all 64 words via mode-0 host
SPI. Timed RX and autonomous TX used B=16 (3.125 Mbit/s), RX timeout 288
clocks, and engine-owned SPI used H=3 (8.33 MHz). Host commands and their
responses were exercised in RTL. The model starts from equivalent API
configuration, then receives identical cycle inputs. No PDK or timing
annotation. MISO varied independently. The program discards SPI readbacks.

- Main run matched all 637 windows, including 38963 sampled output and
  enable changes, end loop state and window duration. All 32 length and
  sequence combinations (1-16 bytes, sequences 01 and 02) returned the
  correct three-byte ACK after SPI completed. Each immediate repeat
  returned the same ACK with zero new SPI frames.
- The scripted 128 transactions completed in 288 attempts and 945904
  engine clocks with exactly 1088 ordered SPI bytes. Channel actions
  comprised 64 lost ACKs, 32 damaged ACKs, 32 lost requests and 32
  damaged requests. Loss and corruption of replies are applied at the
  sender. The bench replays a predetermined schedule. The audit checks
  each attempted request and advance decision with the sender using
  the actual decoded ACK. No claim of live host retransmission.
- All 168 single-bit changes to one maximum request, 20 truncated
  prefixes, 21 bad stops and four invalid header/start cases were
  silent on both interfaces. These tests used 1500 clocks after each
  stimulus. Three identical attempts after simulated ACK loss produced
  one SPI payload. A corrupt repeat left the prior sequence intact.
- The expected limitations also reproduced. Different data under the
  last sequence was acknowledged without transfer. An old A after B
  executed again, as did A after restart. Four negative scoreboard
  controls rejected wrong ACK, duplicate, conflict and stale expectations.

## Interruptions during transfer

Separate host STOP, reset and deselection sweeps produced the same pin
prefixes at seven cuts each. A cut is the first disabled clock counted
from one at the initial UART start. STOP was sent through the real SPI
decoder, with acceptance verified at the selected edge. Reset and
deselection were asserted between edges and also checked for asynchronous
output release. The model checks at clock granularity. Counts below are
complete, normally deselected SPI frames and extra rising edges within
the interrupted frame. A device might act before normal deselection.

| Cut | Complete frames | Extra rising edges | ACK activity |
|---:|---:|---:|---|
| 3364 | 0 | 0 | none |
| 3377 | 0 | 2 | none |
| 3400 | 0 | 6 | none |
| 3770 | 7 | 5 | none |
| 4185 | 15 | 4 | none |
| 4212 | 16 | 0 | none |
| 4300 | 16 | 0 | first 85 clocks only |

Every cut released the pins and cleared active transfers. After STOP the
bench cleared, configured and started the retained program. Reset and
deselection used reset, reload, configure and start. All 21 replays sent
all 16 bytes and an ACK. Each subsequent repeat was suppressed. At cut
4212 the peripheral therefore saw 32 whole frames across two executions,
even though the first execution never started its ACK. Use peripheral
readback or an idempotent operation before considering any cross-session
retry. Neither atomic execution nor persistence was demonstrated.

## Adjacent malformed inputs

A second 40-window run compared malformed prefixes followed by the same
valid 16-byte request at four gaps, then sent a further copy after the
normal deadline. All windows matched the model. The table shows which
first retries completed. Each final copy either recovered the request
or reproduced only its ACK. Total SPI payload was exactly 16 bytes per pair.

| Fault | 0 clocks | 160 | 288 | 320 |
|---|---|---|---|---|
| High or low CRC corruption | yes | yes | yes | yes |
| Bad stop at byte index 7 | yes | yes | yes | yes |
| Only sync, sequence and length | no | no | no | yes |
| Missing final CRC byte | no | no | yes | yes |

The RX instruction timeout starts when the parser waits for another byte.
A gap equal to its setting did not always suffice. Keep the 1500-clock
sender deadline after request end at this profile. The 320-clock result
is a tested point for these inputs, not a general minimum or ACK deadline.

## Reproduce

The original run used 54033b4 and Questa Intel Starter 2023.3. For replay use Python 3.12 and [Icarus](../TECH_STACK.md#simulate-the-rtl) on PATH. Run from the worktree root. Substitute the
directory printed by the first command in the next two commands.

    python -m experiments.transactions.rtl
    python -m experiments.transactions.replay runs/<transaction-rtl-directory>
    python -m experiments.transactions.score_rtl runs/<transaction-rtl-directory>
    python -m experiments.transactions.gap

The gap command includes replay and audit. The output directories contain
report.json (tool version, commands, exit codes and input hashes), sim.log,
events.txt and model.txt. The main results.json records the cuts.
All commands exited zero. The harness uses simulation files only.

<details><summary>SHA-256 provenance and archive hashes</summary>

- Main suite, 3887342 clocks. Event SHA-256 (LF)
  1b6f4800303a5fdcf0c5a175f0eb94fa7a60a3a09c6b1a3b0c067c3c8f9d45b8
- Gap suite, 509790 clocks. Event SHA-256 (LF)
  ec14a8390545394ca59e0201a3024f5b2c3b277bb7d79e7b53d46b47653a29e8

</details>

See the [archived gate comparison](TRANSACTION_GATE.md) for program
identity, the no-reset policy swap and replay instructions.
