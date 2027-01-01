# Transaction retries on the existing ISA

[Documentation](../README.md) · [Verification results](../COMPETITION.md)

> **Takeaway:** The software model suppressed an adjacent duplicate after a lost acknowledgment.
> The guarantee depends on an ordered session and ends when the engine restarts.

If an acknowledgment is lost, the sender cannot tell whether the write
reached the peripheral. Sending the same request again can repeat the
write. This program remembers the last accepted request while the
engine keeps running.

The
[64-word program](../../programs/crc16_transaction.asm) suppresses adjacent
retries while the engine remains running. It cannot establish exactly-once
delivery across resets, sequence reuse or arbitrary delays. Keep the
[56-word forwarder](../../programs/crc16_forward_drain.asm) for the two-request window. Neither
existing image nor the deployed wire format changes automatically.

## Wire and sender contract

- One sender, one outstanding immutable request. Start with sequence 01.
  Alternate 01 and 02 only after the matching ACK. Hex request bytes
  are A5, sequence, length 01 through 10 hex, data, CRC high, CRC low.
  CRC-16 uses polynomial 1021 hex, initial FFFF, MSB first, no final XOR,
  over sequence, length and payload. No extra pins.
- The three-byte ACK contains 51 for sequence 01 or 52 for 02, then the
  incoming CRC high and low. Compare **all three** against the pending
  request. This replaces the full echo. The CRC identifies the request
  probabilistically. It is neither authentication nor a unique ID.
- A validated new request launches one mode-0 SPI frame per byte and
  waits for each completion before ACK. The receiver discards MISO.
  Completion proves local transfer, not acceptance by the peripheral.
  A valid repeat returns the ACK without launching SPI. Malformed requests
  and a valid initial 02 produce no ACK. No NAK or explicit session ID.
- [Sender](../../experiments/transactions/link.py) waits 1500 clocks after
  request end, with at most three attempts total. On expiry or bad ACK,
  resend the identical frame. On exhaustion keep the pending record and
  report outcome unknown. Do not advance or silently replace its data.
  Lost ACKs can mean the operation already happened.
- The receiver uses LOOP as a state register (2 fresh, 1 last A, 3 last B).
  DJNZ dispatches after validation. CALL/RET shares the parser and SPI
  loop without nesting. A failed parse returns an empty buffer, preserving
  the remembered sequence. All 16 data slots remain available. No program
  words remain. STOP or restart loses the remembered state.

## Cycle-model evidence

50 MHz nominal, UART 8N1 at 16 clocks per bit (3.125 Mbit/s), RX timeout
288 clocks, SPI half-period H=3 (8.33 MHz), queue timeout disabled.
The sender deadline is separate from the engine's interbyte timeout.
Only senders following stop-and-wait were tested. One clock of observation
after final stop is included in the successful exchange cost.

| Request data | 56-word full echo clocks | 64-word first exchange | Retry with no SPI |
|---|---:|---:|---:|
| 1 byte, sequence 01 | 1920 | 1500 | 1445 |
| 16 bytes, sequence 01 | 6720 | 4695 | 3845 |
| 16 bytes, sequence 02 | 6720 | 4696 | 3845 |

Across both sequences and all lengths, 272 useful bytes took 99136 clocks
(137.19 kB/s) versus 138240 clocks (98.38 kB/s) for equivalent-length
stop-and-wait echo samples. The improvement comes from shortening the
reply. The full echo comparison uses command 01 for both samples per
length. A repeated 16-byte frame launched 32 bytes on that control and
16 on the transaction program.

- All 32 length/sequence combinations and their immediate duplicates
  passed. The separate 128-transaction stream injected 32 request losses,
  32 damaged requests, 64 lost ACKs and 32 damaged ACKs. It completed in
  288 attempts, 945904 clocks and 1088 SPI bytes (57.51 kB/s). No repeated
  payloads or missing bytes. Drops are whole frames, corruption is
  deterministic. Corrupt ACKs are injected on the sender side.
- Rejected all 168 one-bit mutations of one 21-byte request, 21 bad
  stops, 20 truncated prefixes, four invalid header/start cases, and
  all 24 individual ACK bit mutations. A fresh valid request passed
  afterward. A damaged repeat preserved history. Three lost ACKs left
  one SPI execution and an unresolved sender. The sender rejected a
  previous ACK during the opposite sequence and a different fingerprint.
- Worst observed end-of-request through ACK stop for 16 bytes was 1335,
  1591, 1847 and 2615 clocks for H=3, 4, 5 and 8. The 30 us deadline has
  165 clocks (3.30 us) of nominal headroom only at H=3 among these points.
  Rebudget for slower SPI, wire delays, clock offsets and software latency.
  The slower profiles measured ACK time with an extended observation
  window. They did not run retries with an undersized deadline.

## Demonstrated failure modes

1. A different payload under the last sequence was suppressed but received
   an ACK for its own incoming CRC. Only the last sequence is cached.
   The sender must enforce immutable retries.
2. After A then B, injecting the old A again executed it. An old ACK can
   likewise match a reused sequence and identical data. Bound the channel
   lifetime and prevent delayed copies across sequence reuse.
3. STOP/START followed by replay of A executed it again. An interruption
   during a multibyte write could also leave partial peripheral effects.
   Resolve the outcome externally before resuming a non-idempotent command
   after interruption. No persistence or atomic peripheral commit is claimed.

## Reproduce

    python -m experiments.transactions.study

The study assembles and disassembles both images, runs the existing
QueuedEngine model and independently decodes UART transitions, CS, SCK,
MOSI and CRC. It asserts the counterexamples too. The Python 3.12 run passed and wrote results.json in the generated run directory.

<details><summary>SHA-256 provenance and archive hashes</summary>

Packed program SHA-256 (three bytes per word, big-endian)
96cf3c8746cbed6771072f72f10767808da747826a67258290bcbf7fd784559a.

</details>

See [RTL verification](TRANSACTION_RTL.md) and the
[gate-level replay and policy demo](TRANSACTION_GATE.md).
