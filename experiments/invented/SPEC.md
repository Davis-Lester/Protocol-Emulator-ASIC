# Three invented digital wire contracts

Frozen before assembly. These are challenge designs, with no claim of
worldwide novelty. Test the existing 50 MHz engine. All lengths below
are system clocks (20 ns), counted edge to edge. Hex bytes are unsigned.
Python 3.12 Random(0xDACE2803), successive sample(range(lo,hi),n) calls
(12,23,3), (25,41,3), (0,256,5), (72,99,3), (0,8,8) gave
16/19/17, 25/30/35, EB/52/D4/9B/BC, 98/80/81, 7/1/5/3/6/4/0/2.
The seed chooses timings, constants and pin roles. The frame rules and
error policy are human-readable choices for this challenge.

Only the named output pins may be driven. Other pins remain released.
The sender may be configured before start. No host intervention inside a
workload. A STOP after the last response is allowed. All idle levels low.
Peers begin at least 320 clocks after launch. A transmits autonomously.

## A. Kite, one-way pulse alphabet

Drive P7. Send an ordered list of bytes. Each byte makes nine positive
pulses. Four base-four digits, most significant first, encode the data.
Digit d has width 25 + 16*d. The fifth pulse is a delimiter of width
98 + 16*bit7(data). The final four digits encode data XOR EB. Low gaps
within the frame are 12 through 48. Between frames low lasts at least
80. Begin the first pulse within 128 clocks of launch. After the last
pulse return low for at least 12 clocks, then release. Receiver rejects
wrong digit widths, missing symbols, incorrect delimiter and bad check.
No reverse channel. Test all 256 values across batches with one program.

## B. Rill, timed challenge with a reply

Peer presents three bits MSB first on P5. P1 is the strobe. Data is
stable throughout each high pulse. High lasts 19 or 30, intervening low
lasts 19 or 30. The engine drives only P3, normally low. After the third
falling edge, reply with three positive pulses, MSB first for the value
challenge XOR the upper three bits of 52 hex. Width 30 for zero, 49 for
one. Separate pulses with 12 through 30 low clocks. The first pulse
starts 5 through 35 clocks after the last falling edge. Leave at least
100 low clocks before the next transaction after a reply.

If a strobe stays high for at least 80 clocks, or the next rising edge
is missing for at least 80 low clocks inside a request, discard the
partial challenge without replying. After any overlong high, wait for
low. The next complete challenge after 100 low clocks must work without
reset or host action. Intermediate lengths outside the specified cases
are undefined. Test all eight values and both timeout types.

## C. Tern, two-lane turn-around

Peer owns clock P6 and initially drives P4 and P0. Each request has
four rising edges. On each high phase present the next pair of bits,
higher bit on P4, lower on P0, starting with bits 7 and 6. Clock high
lasts 17, low between pairs lasts 35. Peer releases both lanes on the
fourth falling edge, then leaves clock low for at least 160 clocks.
Lines are pulled low while released.

Only tokens D4, 9B and BC merit acknowledgment. After 17 through 35
clocks of high impedance from the fourth fall, simultaneously take both
lanes and drive the assigned pair (P4,P0) for 17 clocks, then the
bitwise complement for 35 clocks, then release both simultaneously.
D4 maps to 01, 9B to 10 and BC to 11. No drive at any other time.
Any other byte must remain unanswered, with the next request accepted
normally. Test all 256 bytes including one-bit mutations. No recovery
contract for partial clocks. Verify peer/DUT ownership separately from
the resolved data levels.
