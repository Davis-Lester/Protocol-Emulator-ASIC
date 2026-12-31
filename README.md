![Protocol Emulator ASIC by Davis Lester — iridescent view of the routed layout](docs/images/renders/banner.png)

What if a sensor changes its wire protocol after the chip that talks to it has already been designed?

This is a small processor for controlling **eight digital pins**. A host loads a program over SPI. The program decides which pins to drive, when to sample them and how to respond. Replacing the program can turn a sensor emulator into a remote-control encoder or a UART-to-SPI bridge.

To see how far that idea goes, I wrote three entirely new wire protocols **after the layout was complete**. All three ran successfully on the same gate-level design and on one FPGA bitstream.

[Architecture](#inside-the-engine) · [Protocol switching](#one-chip-four-runs) · [New protocols](#three-protocols-invented-after-layout) · [Layout](#physical-design) · [Results](#what-passed) · [Limits](#limits) · [Try it](#try-it-in-software) · [Documentation](docs/README.md)

| Technology | Layout | Clock target | Program memory | Data storage |
| --- | --- | --- | --- | --- |
| IHP CMOS5L | 8 × 4 Tiny Tapeout tiles | 50 MHz | 64 × 24 bits | 16 bytes |

The opening image is a render of the [routed layout](docs/guides/layout.md). The lighting and thickness are illustrative. The project has reached GDS and FPGA validation. There are no measurements from fabricated silicon.

## Inside the engine

There are two ways to talk to the chip, the first way is using a dedicated SPI port for loading instructions and data. The second way is using eight separate dedicated pins to communicate with the outside world. That separation lets the program act as an SPI controller while the host remains connected.

![The host loads a 64-word program and data. The engine controls direct I/O, serial timing and SPI transfers on P0 through P7.](docs/images/diagrams/engine.svg)

The engine runs one instruction stream. It can drive pins directly, wait for an input or hand a byte to a hardware transmitter. While that transmitter shifts bits onto a wire, the program can prepare the next byte or check an incoming packet.

[Explore the architecture](docs/guides/engine.md) · [Pin assignments and host commands](docs/info.md) · [RTL](src/)

## One chip, four runs

In this experiment the host loaded three programs into a single instance of the routed design, then restored the first program with new data. The clock kept running throughout. Each switch paused service while the host stopped and reloaded the engine.

| Run | Program | What appeared on the pins | Pause before next run |
| --- | --- | --- | ---: |
| 1 | SENT · 64 words | Two sensor readings on P0 | 676.80 µs |
| 2 | NEC · 29 words | A remote-control envelope on P0 | 1,145.92 µs |
| 3 | UART/SPI · 47 words | A serial reply and an SPI transfer at the same time | 1,422.40 µs |
| 4 | SENT · 64 words | Three different readings using the original program | End |

The pauses include host checks and configuration at the simulated 50 MHz clock. The host never reset the chip between loads. The NEC output is a digital envelope and needs an external carrier and driver to operate an infrared LED.

### Two conversations at once

The bridge receives a packet over UART. A bad checksum leaves both outputs quiet. With a valid packet, the program forwards the payload byte `FB` to an SPI peripheral and replies to the sender over UART.

![P2 supplies a packet. The program validates its CRC, then queues a six-byte serial reply and a one-byte SPI exchange on separate pins.](docs/images/diagrams/bridge.svg)

All eight SPI sampling edges occurred during the UART reply. The diagram shows the data flow. The [recorded waveforms](docs/images/diagrams/protocol-swap.svg) show the timing.

[Switching experiment](docs/PROTOCOL_SWAP.md) · [FPGA replay](docs/KV260_SWAP.md) · [Measured delays and archive hashes](docs/COMPETITION.md)

## Three protocols invented after layout

Could the chip handle rules it was never specifically designed for? I created 3 protocols that do not exist and tested this theory.

| New program | How it works | Test result |
| --- | --- | --- |
| [Kite](experiments/invented/kite.asm) · 28 words | Encode two bits in the width of each pulse. | All 256 byte values transmitted |
| [Rill](experiments/invented/rill.asm) · 43 words | Read a three-bit challenge and answer with three timed pulses. | 296 replies and 40 malformed requests ignored |
| [Tern](experiments/invented/tern.asm) · 32 words | Listen on two shared wires, then take control only for an accepted token. | 256 acknowledgments and 253 silent rejections |

![Kite sends 1B hexadecimal using four progressively wider pulses, a delimiter and four check symbols](docs/images/diagrams/kite.svg)

The checker tests the three programs and rejects eight intentionally damaged cases. The [wire rules](experiments/invented/SPEC.md) and [results](docs/INVENTED_PROTOCOLS.md) explain exactly what was tested.

## Physical design

### Four layers of wiring

The chip uses four metal layers to connect its cells and distribute power. This view pulls the layers apart so you can follow the dense local wiring near the bottom and the long, evenly spaced power lines at the top.

![Exploded view of metal layers M1 through M4 in the routed design](docs/images/renders/02-exploded-metal-stack.png)

### Where the program lives

![Locations of selected registers from the routed netlist, including the large instruction memory bank](docs/images/renders/03-annotated-logic-placement.png)

The cyan dots mark the 1,536 bits of instruction memory. Each bit occupies a flip-flop. The smaller groups hold data, transfer queues and host state. The dots identify selected registers, so their boundaries do not measure the area of a complete block.

### Inside one bit of memory

Zoom in on one of those cyan dots. Both panels show the same 26 × 16 µm region around a flip-flop. On the left you can see the transistor gates and contacts. The right panel adds the metal wiring that connects the cell to the rest of the chip.

![The same instruction memory region at transistor level and with metal routing visible](docs/images/renders/04-transistor-and-routing-detail.png)

[Explore the full layout and individual metal layers](docs/guides/layout.md)

## What passed

| Question | Evidence |
| --- | --- |
| Does the physical design meet 20 ns? | [Main GDS run](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51979229600) achieved +2.321 ns setup and +0.169 ns hold slack. All 25 functional gate jobs and 10 prechecks passed. |
| Do the models predict the pins? | [64 generated programs](docs/PROGRAM_COMBINATIONS.md) matched RTL. A 24-program subset also matched functional gates. |
| Does it work on an FPGA? | [Job 2443](docs/KV260_SWAP.md) switched protocols on one bitstream. [Job 2444](docs/KV260_F5.md) passed 28 batches with internal peers and rejected 56 altered observations. |

Functional gate simulation checks logic. Routed static timing analysis checks timing. The FPGA exercises the design at about 20 MHz with internal peers. External electrical compatibility and operation on fabricated silicon remain untested.

## Limits

One program must fit in 64 words. Data storage holds 16 bytes. Queues can fill, a slow peer can stall progress, and STOP can interrupt a transfer. [See how the engine handles backpressure and recovery.](docs/guides/engine.md#when-a-queue-fills)

## Try it in software

Run these examples from the repository root with Python 3.12 and assertions enabled. They need no simulator, hardware or third-party packages.

```sh
python -m docs.verify_entry
python -m experiments.invented.run --model
python -m experiments.transactions.demo
```

- **Protocol switching** assembles the four program loads and checks all 267 host commands.
- **The invented-protocol test** checks Kite, Rill and Tern against their wire rules. Expect 7,205 pin and state changes and eight rejected test mutations.
- **The lost-reply demo** shows what happens when a sender repeats a write. The 56-word program forwards another 16 bytes. The 64-word program recognizes the immediate retry and replies without repeating the write. Restarting the engine clears that history. [See the retry experiment.](docs/TRANSACTION_GATE.md)

[First assembly example](docs/guides/engine.md#change-the-pulse) · [Assembler reference](tools/README.md) · [Wiring examples](docs/guides/examples.md)

[Documentation map](docs/README.md) · [Reproduce the results](docs/COMPETITION.md) · [Test suite](verification/README.md) · [License](LICENSE)
