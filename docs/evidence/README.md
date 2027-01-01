# What the tests establish

[Documentation](../README.md) · [Build identities and measured margins](../COMPETITION.md#evidence-by-revision)

> **Takeaway:** The model, RTL and routed gate replay agreed on the four-phase protocol switch.
> Separate FPGA jobs confirmed that a host can change behavior by reloading instructions.

A model tests the intended behavior. RTL simulation exercises the implemented logic. Functional gate simulation repeats the test on the routed netlist. Timing reports answer whether the layout meets 20 ns. An FPGA runs the digital logic on a separate device with its own clock.

| Experiment | What to look for |
| --- | --- |
| [45 versus 47 words](REPROGRAM_REGRESSION.md) | Same input and uninterrupted clock. Only one image starts SPI. |
| [Four program loads](PROTOCOL_SWAP.md) | Pin transitions, CRCs and STOP intervals in RTL and gate simulation. |
| [Kite, Rill and Tern](INVENTED_PROTOCOLS.md) | Independently specified pulse, response and shared-wire rules. |
| [Instruction combinations](PROGRAM_COMBINATIONS.md) | 64 generated images in RTL and a 24-image gate subset. |
| [Reliable transactions](TRANSACTIONS.md) | Sender rules, duplicate detection and limits of retry history. |
| [Transaction RTL](TRANSACTION_RTL.md) and [gate replay](TRANSACTION_GATE.md) | What happens if the peer misses an ACK or SPI stops mid-transfer. |

## FPGA tests

These demonstrations used internal peers at about 20 MHz. They check real FPGA execution without relying on an external sensor or a fabricated ASIC.

| Job | Demonstration |
| --- | --- |
| [2442](KV260_FULL_CRC.md) | Reject corrupted sensor lists before driving a pin, then replay valid data. |
| [2443](KV260_SWAP.md) | Switch protocols on one bitstream without resetting the engine. |
| [2444](KV260_F5.md) | Exercise the invented protocols, retry policies and generated programs in 28 batches. |
