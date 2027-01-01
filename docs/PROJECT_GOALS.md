# What makes this chip programmable?

The goal is to talk to a device whose wire protocol was unknown when the ASIC was laid out. A host should be able to change timing, framing, direction and error handling through the loading port after fabrication.

A useful test keeps the hardware and the input fixed. The [45-word program](evidence/REPROGRAM_REGRESSION.md) replies on UART. Two extra instructions also forward the validated byte over SPI. A stronger test starts with a new wire specification. [Three invented protocols](evidence/INVENTED_PROTOCOLS.md) did that after layout.

## How to judge a change

Prefer a program that fits the existing hardware. Measure its instruction count, pin use, latency, sustained traffic, host work and behavior when a peer stalls. Test invalid input and recovery against an independent peer. A useful hardware addition should address a measured limit across multiple programs and justify its area and timing cost.

The physical constraints are eight programmable pins, a 20 ns clock and 8 × 4 Tiny Tapeout tiles on IHP CMOS5L. See the [engine limits](guides/engine.md), [layout tradeoffs](guides/layout.md) and [verified results](COMPETITION.md).
