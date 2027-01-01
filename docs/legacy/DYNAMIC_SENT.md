# Dynamic SENT fast-channel transmission on frozen RC1

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Software model only, descended from cc50188 on the unchanged RC1
f836a7217ee1b686746a577735406d408b306f35. Same six-nibble profile and
[wire decoder](../../experiments/seven/oracle.py) as the seven-workload
study. Two alternative images. Each train uses one load and one START,
without reset or program modification. There are no timed or queued
peripherals running alongside the CPU in this test.

| Program | Words / 64 | Per reading | CRC4 | Output pins |
|---|---:|---|---|---|
| Earlier literal delays | 42 | new image for changed data | host | P0 |
| [Compact](../../experiments/dynamic_sent/compact.asm) | 50 | two FIFO bytes | host | P0, P1 |
| [Full](../../experiments/dynamic_sent/full.asm) | 63 | three FIFO bytes | RC1 program | P0 through P3 |

P0 carries SENT. The remaining outputs are scratch signals. Reserve them
and permit synchronized readback of driven levels. P1 shifts payload bits.
Full mode uses P2 for nibble phase and P3 to identify the checksum.
These pins can toggle and reveal data. An open or externally overridden
feedback path can silently change the result. Holding feedback high failed
the oracle. Real pad readback and pin availability require validation.

## Measurements

At 50 MHz one SENT tick is 150 clocks (3 us). Falling edges delimit a
56-tick sync, zero status, six MSB-first data nibbles and CRC. Each nibble
lasts 12 plus its value in ticks. Every low lasts five ticks. A trailing
fall delimits CRC. With the next sample ready the next sync follows
24 ticks later. The nominal frame period in clocks is 150 times
(176 + sum of the data nibbles + CRC). First sync starts at clock 2850,
57 us after the first execution tick. With no more data the CPU waits
high in GET_TX. A delayed update extends the gap, so this is not a
fixed-period service guarantee.

- Compact sends 000123 and 000ABC hex from FIFO bytes 12 3C AB CD hex.
  CRC nibbles C and D were computed by the host. The first 12 data bits
  are always zero. Four bytes before START suffice for both readings.
  Nominal periods were 582 and 666 us. The same pair in full mode produced
  identical P0 edges. A further 16 complementary pairs passed.
- Full sends 123456, FFFFFF, 000000 and ABCDEF hex with CRC 2, A, 5 and
  7. Periods were 597, 828, 543 and 774 us. The software shifts P1 into
  RX, reduces modulo 0x1D with seed 5, excludes status, appends four
  zero bits and aligns the result for output. Both paths around the
  reduction cost the same number of cycles. A separate bitwise oracle
  checks the decoded wire data. No host CRC is supplied to the engine.
- A 356-frame full train covered every nibble value in each position,
  four named cases and 256 deterministic patterns. Periods observed were
  534 to 828 us. Total nominal periods including the last pause were
  11,661,300 clocks or 233.226 ms, about 1,526 readings/s. This is a
  bounded digital rate with scheduled writes. The final pause is counted
  by formula since no following sync is emitted.

## Host contract and failure limits

One atomic three-byte WRITE_TX_BURST per full sample, big endian. The
four-byte FIFO cannot store two full samples. In the long train one
preload and 355 writes supplied 1,068 payload bytes. The model places
each subsequent burst 20,000 clocks (400 us) after the preceding sync.
Times were calculated before START using the expected periods, without
reading DUT state. The host timing calculation uses the expected CRC
to predict the schedule, even though the image independently computes
the outgoing CRC. A live host could instead observe sync. The model
uses the FIFO admission API and omits SPI transport and OS latency.

The tightest observed margin after the second dequeue was 1,753 clocks
(35.06 us). The minimum margin before the next first-byte read was
6,696 clocks (133.92 us). Separate tests on FFFFFF rejected an early
burst, accepted writes just inside both ends of the window, and showed
a 100-clock late burst adds 2 us. An incomplete sample can start a frame
and then fault with TX_TIMEOUT. Never split a sample into independently
timed bytes. The program does not validate a host-supplied compact CRC.

## ISA assessment and reproduction

Existing instructions suffice. Each bit selects a balanced base delay
plus an optional 8, 4, 2 or 1 ticks. The ISA lacks a direct conditional
on the outgoing shift bit and a data-dependent delay. Scratch pins
and code space are the measured costs. The fixed CRC16 operation was
not used. The first unrolled implementation exceeded 64 words. A loop
and shared frame setup reduced it to 63. Keep RC1. The next useful
experiment would exercise actual SPI burst timing and driven-pin
feedback on the frozen design before adding hardware.

    python -m experiments.dynamic_sent.verify
    python -m unittest verification.test_dynamic_sent
    python scripts/workflow.py test-model

[Measurements and encoded hashes](results/DYNAMIC_SENT_RESULTS.json).
The first command compares complete per-clock execution against the
accelerated model on both primary sequences. The longer sweeps skip
only constant DELAY interiors, retaining FIFO writes, the last three
settling clocks and actual retirement. Tests reject a one-clock edge
shift, wrong order, altered CRC and disconnected feedback. No RTL,
GDS, board, continuous conformance or electrical claims.
