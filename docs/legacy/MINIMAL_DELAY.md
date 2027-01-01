# One conditional shift and delay for SENT and NEC

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

The 59-word SENT program leaves five slots free. It computes the CRC4 of
all six data nibbles on the engine and needs only P0. This is a private
software-model proposal. Keep queue-v1.0-rc1 frozen at
f836a7217ee1b686746a577735406d408b306f35.

## Matched reference runs

| Profile | Words | Pins | Retired | Total clocks at 50 MHz |
|---|---:|---:|---:|---:|
| SENT RC1 | 63 | 4 | 1585 | 139947 |
| SENT previous proposal | 63 | 1 | 899 | 139947 |
| SENT minimal | 59 | 1 | 1167 | 139947 |
| NEC RC1 | 33 | 2 | 312 | 3453127 |
| NEC previous proposal | 29 | 1 | 248 | 3453127 |
| NEC minimal | 29 | 1 | 248 | 3453127 |

Times include all setup and idle clocks through HALT or waiting for the
next sample. Four successive SENT samples (123456, FFFFFF, 000000, ABCDEF
hex) take 2798.94 us. The NEC envelope takes 69062.54 us. Pin counts
exclude host SPI. Both new images run with input pads held high.
[Earlier study](DATA_TIMING.md) includes smaller software controls on RC1.

## One encoding

FOLD d uses 0x94dddd, the earlier MSB FOLD subset. Only that prefix is
added to the RC1 decoder. On issue take b = TX[7], shift TX left with
zero fill, and shift RX left inserting b at bit zero. Both are eight-bit
registers. Occupy 1 + b*d clocks, d unsigned 0..65535. Retire once on the
last clock. No pin, polarity, direction, CRC-specific logic or additional
register is selected. A cancel clears the wait. This clobbers RX even for
NEC and the engine blocks during the delay. RC1 rejects this encoding.

[Full SENT](../../experiments/minimal_delay/sent.asm) uses COUNT_RX for three
bytes and the existing loop for two nibbles per byte. Each weighted delay
(1200, 600, 300, 150) calls one shared four-clock CRC reduction including
RET. For RX > 16 the code pads one clock before XOR 0x1D. Exactly 16
takes the equality branch to the XOR. Smaller values skip it. All paths
are balanced. After four zero bits, MOV_RX_TX copies the remainder and
four zero-delay folds align it for output. The second-nibble delay also
serves as the end of the status symbol. Code sharing saves space at the
cost of extra retirements relative to the previous proposal.

[NEC](../../experiments/minimal_delay/nec.asm) keeps the 56249-clock extra
delay. The host reverses the bit order of each of the four FIFO bytes
before loading, preserving byte order and transfer volume. No host work
during transmission. The external carrier remains outside this model.
On RC1 alone, a 37-word alternative can use one pin with inversion and
readback, with slightly different edge times.

## Verification and limits

From this worktree with Python assertions enabled, run

~~~text
python -m experiments.minimal_delay.verify --exact
python -m unittest verification.test_minimal_delay
python scripts/workflow.py test-model
python scripts/workflow.py check
~~~

The first command checks both representative candidates tick by tick
against the accelerated runner. The sweep skips stable delay interiors,
compares every P0 transition and total clocks with RC1 and independently
decodes the waveforms. It verifies all SENT FIFO read times including the
13-clock shift corrected since the prior proposal. The four-byte FIFO
receives an atomic three-byte write at sync + 20000 for the next sample.
No host SPI transport, concurrent RX service or electrical behavior is
modeled. Tests deliberately corrupt the polynomial and a delay and omit
NEC reversal. The repository check covers infrastructure only.

[Recorded results](results/MINIMAL_DELAY_RESULTS.json) include image hashes,
representative reads and counts. All 1028 SENT frames (each byte varied
in each position plus 260 mixed cases) and 256 NEC frames matched. All
16 CRC values appeared. The closest second FIFO read preceded its refill
by 1753 clocks (35.06 us). All 201 model tests passed. These finite tests
do not exhaust 24-bit sensor values. Keep only this one encoding under
consideration if single-pin local-CRC transmission warrants a hardware
cost study. Area and physical timing remain unknown.
