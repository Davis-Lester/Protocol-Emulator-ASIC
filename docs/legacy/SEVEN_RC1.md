# Seven workloads after the RC1 freeze

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

The base is queue-v1.0-rc1 at f836a7217ee1b686746a577735406d408b306f35.
All seven bounded profiles fit existing v2 instructions. The strongest
bidirectional evidence is 1-Wire. The biggest application constraint is
supplying changing frame data, particularly sample-dependent SENT timing.
The later [FOLD implementation](FOLD_RTL.md) addressed the pulse timing constraint.

## Measured one-shot results

50 MHz, 20 ns per cycle. Counts start at the first tick after START and
include setup, programmed idle and HALT. No host traffic while executing.
Each image requires 3 bytes/word to install, excluding host framing.
The FIFO column counts additional bytes preloaded before START. The
host reads one result afterwards in the 1-Wire case.

| Profile | Words / 64 | FIFO | Cycles | Total us | Wire measurement |
|---|---:|---:|---:|---:|---|
| 1-Wire controller | 31 | 2 | 109513 | 2190.26 | 500 us reset, 6 or 60 us write lows |
| WS2812B-2020 | 23 | 3 | 31514 | 630.28 | 24 GRB bits, 1.26 us cells, 320/920 ns high |
| SENT fast channel | 42 | 0 | 27004 | 540.08 | 3 us tick, 56-tick sync, six data nibbles |
| LIN publisher | 26 | 4 | 169281 | 3385.62 | 2604 clocks/bit, 19201.2 baud, 14-bit break |
| NEC envelope | 33 | 4 | 3453127 | 69062.54 | 9 ms leader, 562.5 us marks |
| PS/2 device | 24 | 2 | 46538 | 930.76 | 11 falling edges, 40 us low, about 12.49 kHz |
| DALI forward | 26 | 2 | 791663 | 15833.26 | 416.66 us nominal half-bit, 16 payload bits |

[Programs and runner](../../experiments/seven/study.py) and
[encoded hashes, retirements and inputs](results/SEVEN_RC1_RESULTS.json).
All times are digital model values. The table does not measure sustained
throughput, clock tolerance, electrical compliance or physical margins.

## Contracts and limitations

- [1-Wire](../../experiments/seven/onewire.asm) uses open-drain P0 with a
  pull-up. A simulated device asserts presence after 30 us for 120 us.
  The controller checks presence near 70 us, sends CC B4 LSB-first,
  then samples the power bit near 14 us. Both outcomes and absent-device
  trap 41 hex passed. The peer is scripted from master drive edges.
  No ROM search, parasite power delivery or multi-drop arbitration.
  [DS18B20 data sheet](https://www.analog.com/media/en/technical-documentation/data-sheets/DS18B20.pdf).
- [WS2812B](../../experiments/seven/ws2812.asm) uses one GRB pixel on P0.
  TXBIT changes the line partway through a symbol. The byte boundary
  preserves cadence. Reset low exceeds 280 us on both ends. Provide
  idle bias after HALT releases the pad. No long strip test.
  [Worldsemi 2020 timing](https://www.mouser.com/pdfDocs/WS2812B-2020_V10_EN_181106150240761.pdf).
- [SENT](../../experiments/seven/study.py) emits sync, status zero, six
  nibbles, augmented CRC4 and a trailing low pulse on P0. Seed 5,
  polynomial 0x1D, status excluded. Independent serial remainder check.
  Host-generated literal delays mean a new sample currently needs a
  new image (126 bytes for a full load). No continuous pause or slow
  channel. [NXP AN4856](https://www.nxp.com/docs/en/application-note/AN4856.pdf).
- [LIN](../../experiments/seven/lin.asm) emits a logical single-node frame
  on P0 with sync 55 hex, PID 92 hex, two data bytes and enhanced
  checksum. The host supplies parity-protected ID and checksum. This
  uses all four preload slots. No responder turnaround or transceiver.
  [LIN 2.2A](https://www.lin-cia.org/fileadmin/microsites/lin-cia.org/resources/documents/LIN_2.2A.pdf).
- [NEC](../../experiments/seven/nec.asm) uses P0 active-high envelope and
  P1 scratch output with synchronized readback to select space length.
  Host provides both complements. Require idle bias after HALT. External
  carrier modulation is required. No optical or repeat-frame test.
  [Renesas NEC application note](https://www.renesas.com/en/document/apn/cm-418-nec-protocol-implementation-using-slg47011).
- [PS/2](../../experiments/seven/ps2.asm) adds the keyboard transmit role.
  P2 clock and P3 data are open drain. Host supplies the odd-parity bit.
  The pre-existing [receiver](../../programs/ps2_rx.asm) accepted 5A hex
  and trapped with code 82 hex after parity inversion. No mid-frame
  inhibition, retransmission or host commands.
  [Digilent PS/2](https://digilent.com/reference/_media/pmod%3Apmod%3ApmodPS2_rm.pdf).
- [DALI](../../experiments/seven/dali.asm) sends logical Manchester on P0
  with synchronized readback. Host inverts both bytes before loading.
  The baseline sends FE 80 hex. Edge error against the 20833-clock
  half-cell grid is at most six clocks under the test. No bus interface,
  collision handling or backward frame.
  [Microchip DALI](https://onlinedocs.microchip.com/oxy/GUID-0CDBB4BA-5972-4F58-98B2-3F0408F3E10B-en-US-1/GUID-910C4B97-3A38-4F04-A78A-DF74EE1A3612.html).

## Verification and decision

Run from the study checkout with Python 3.12 and assertions enabled.

    python -m experiments.seven.study
    python -m experiments.seven.verify --full
    python -m unittest verification.test_seven_rc1
    python scripts/workflow.py test-model

The first command saves all seven transition traces in ignored runs/.
The second repeats the seven full runs and compares with the accelerated
versions. The initial assessment ran the first command and compared
its JSON to accelerated runs separately. The [wire checks](../../experiments/seven/oracle.py)
use observed transitions, expected data and timing contracts. They also
reject a removed transition for each profile. HALT releases outputs.
The trace records undriven pins as high, with P0 release after the
WS2812 latch and NEC idle excluded from the frame.

The seven primary traces cover 4,628,640 individual model ticks.
For extra TX-only cases the runner advances through constant DELAY
interiors with no enabled background engines and executes the final
three ticks for synchronization. Open-drain tests always step every tick.
1,290 extra cases cover 256 input patterns each for WS2812, LIN, DALI,
NEC and SENT, eight PS/2 patterns and two additional 1-Wire outcomes.
The cases exercise bounded profiles, not exhaustive payload combinations.
Corrupt LIN checksum and NEC complement inputs are transmitted faithfully
and rejected by the wire checks. Host-side checks remain necessary.

Boundary tests reject a fifth TX preload, DELAY 65536, LOOP 256 and
a 65-word program. Long NEC gaps need loops or split delays. There is
no direct variable-duration delay from a FIFO nibble, or conditional
branch directly on the outgoing bit. These programs use literal
timing or pad readback. Existing CRC16 operations do not directly supply
SENT CRC4 or LIN carry addition. These are implementation costs, not
proof of ISA impossibility. The next high-value software test is
two distinct SENT samples under one unchanged image with no host
intervention between samples. Measure cadence, storage and CRC work
before considering a programmable duration instruction.
