# Data-dependent transmit timing on frozen RC1

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Keep RC1 frozen. Conditional delay is useful for eliminating scratch pins on
dynamic SENT and NEC. Only compact SENT gains substantial program space.
The WS2812B and DALI gains come from different output functions. These
measurements do not justify putting the whole family in hardware.

## Measured comparison

Each pair shows original RC1 then proposed. Pins count the union of enabled
emulator outputs including scratch, excluding host SPI. All proposed images
drive only P0. Times cover the complete representative run from START through
HALT or the first empty next-frame wait, including setup and idle intervals.
All proposed P0 transitions and total clocks match RC1 exactly at 50 MHz.

| Workload | Words / 64 | Pins | Retired instructions | Clocks | Time (us) |
|---|---:|---:|---:|---:|---:|
| SENT four 24-bit samples, engine CRC4 | 63 -> 63 | 4 -> 1 | 1585 -> 899 | 139947 | 2798.94 |
| SENT two 12-bit samples, host CRC4 | 50 -> 38 | 2 -> 1 | 233 -> 153 | 65250 | 1305.00 |
| NEC one envelope | 33 -> 29 | 2 -> 1 | 312 -> 248 | 3453127 | 69062.54 |
| WS2812B-2020 one GRB pixel | 23 -> 21 | 1 -> 1 | 181 -> 157 | 31514 | 630.28 |
| DALI forward frame | 26 -> 20 | 1 -> 1 | 146 -> 98 | 791663 | 15833.26 |

Fewer retirements do not free execution slots during a blocking delay.
This comparison measures output behavior, not internal cycle equivalence.

* SENT uses a 150-clock tick. Four MSB-first operations add 1200, 600,
  300 and 150 clocks for set bits. Full SENT unrolls balanced CRC steps and
  removes phase flags and pad feedback. One word remains free. Samples
  123456, FFFFFF, 000000, ABCDEF (hex) share one loaded image. Next samples
  arrive as atomic three-byte writes 20000 clocks after each preceding sync.
  Reads two and three move 13 clocks later. Minimum second-read margin before
  those writes falls from 1753 to 1740 clocks. Two reads free enough space for a three-byte burst in the four-byte FIFO. Actual host SPI transport
  remains unmodeled. Compact preloads four bytes for 123 and ABC with the
  upper channel fixed at zero.
* NEC adds 56249 clocks on a one. A shared delay already gives RC1 31 words
  and two pins with identical edges. A 37-word RC1 alternative inverts the
  four host bytes and reads P0 during transmission. It uses one pin and
  passes the original +/-5-clock symbol tolerance, ending 13 clocks earlier
  on the reference frame. The proposal avoids that preprocessing and
  readback. The envelope still requires an external carrier.
* WS2812B uses fixed 30-clock DRIVE, maintaining 16/46 high clocks in a
  63-clock cell. DALI uses one-clock KEEP then inverted DRIVE with existing
  delays for long half-bits. Its gain is polarity and bit retention. Both
  DALI arms use inverted FIFO data. RC1 alone reaches 24 words with the
  same edges and one pin. Both profiles model logical signaling only.

## Experimental encoding

The private encoder patches single-word placeholders after RC1 label
resolution. Opcode 9 retains ordinary TXBIT in mode [19:16] zero.
RC1 rejects the new encodings. Modes 5 through 7 remain reserved.

* Modes 1/2 SHIFT and 3/4 FOLD select LSB/MSB respectively. Consume a
  zero-filled TX shift on issue. FOLD also appends that bit to RX by
  shifting RX left. No output changes. Duration is one clock plus the
  unsigned low 16 bits if the selected bit is one.
* Optional modes 8..15 use flags 1 MSB, 2 consume (DRIVE vs KEEP),
  4 invert. Output to pin [2:0] on issue for a fixed instruction duration
  of 1 + [15:3] clocks. The latch persists and OE is unchanged. Existing
  queue and autonomous TX ownership conflicts fault.
* PC advances at completion. STOP, disable and reset cancel the wait and
  release pins. There is no rollback. The model reuses delay state.
  Decode, conditional count selection, TX-to-RX routing and optional pin
  polarity selection would need implementation and cost measurement.
  No area, clock closure, electrical or conformance claim is made.

## Reproduce

Frozen queue-v1.0-rc1 f836a7217ee1b686746a577735406d408b306f35,
seven-profile baseline cc50188 and dynamic SENT af3147b. Run from this
study checkout with Python assertions enabled.

~~~text
python -m experiments.data_timing.verify
python -m experiments.data_timing.exact
python -m unittest verification.test_data_timing
python scripts/workflow.py test-model
python scripts/workflow.py check
~~~

[Results](results/DATA_TIMING_RESULTS.json) include image SHA-256 over big-endian
24-bit words, OE masks, reads and representative timings. The verifier
checks baseline identity and independent waveform oracles, then compares
1156 paired frames including repeats (356 full, 32 compact, 256 each for
the others). It skips stable delay interiors only. Exact execution matched
all 13 representative traces over 16660906 clocks including software controls.
Proposed inputs are held high to exclude pad feedback. Negative tests break
RC1 readback, check illegal encodings and exercise abort and pin ownership.
These finite sweeps do not cover all payload combinations or concurrent
traffic. The infrastructure check only verifies repository structure.

If pin pressure becomes a release constraint, evaluate SHIFT/FOLD alone
against a requirement for single-pin dynamic SENT with local CRC. Defer
the optional output modes until another workload needs them.
