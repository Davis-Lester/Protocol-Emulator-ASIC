# Protocol Emulator ASIC
**Davis Lester**

![Angled view of the routed protocol emulator, with iridescent wiring over a dark substrate](docs/images/renders/iridescent.png)

What if a sensor changes its wire protocol after the chip that talks to it has already been designed?

This is a small processor for controlling **eight digital pins**. A host loads a program over SPI. The program decides which pins to drive, when to sample them and how to respond. Replacing the program can turn a sensor emulator into a remote-control encoder or a UART-to-SPI bridge.

To see how far that idea goes, we wrote three new wire protocols **after the layout was complete**. All three ran on the same gate-level design and on one FPGA bitstream.

[Try it](#try-it-in-software) · [Architecture](#inside-the-engine) · [Protocol switching](#one-chip-four-runs) · [New protocols](#three-protocols-invented-after-layout) · [Layout](#physical-design) · [Results](#what-passed) · [Documentation](docs/README.md)

| Technology | Layout | Clock target | Program memory | Data storage |
| --- | --- | --- | --- | --- |
| IHP CMOS5L | 8 × 4 Tiny Tapeout tiles | 50 MHz | 64 × 24 bits | 16 bytes |

The opening image is a render of the [routed layout](docs/guides/layout.md). The lighting and thickness are illustrative. The project has reached GDS and FPGA validation. There are no measurements from fabricated silicon.

## Try it in software

From the repository root, use Python 3.12 with assertions enabled. The following examples run without a simulator, a chip or third-party packages.

```sh
python scripts/workflow.py demo
python -m docs.verify_entry
python -m experiments.transactions.demo
```

The first command generates a pulse. The second assembles four program loads and checks the 267 host commands used in the switching experiment. The third asks a practical question. **If a reply gets lost and the sender tries again, should a peripheral receive the same write twice?**

The 56-word program forwards another 16 bytes. The 64-word program recognizes an immediate retry and replies without forwarding it again. Restarting the engine clears that history. [See the retry example and its limits.](docs/TRANSACTION_GATE.md)

## Inside the engine

There are two ways to talk to the chip. The host has a dedicated SPI port for loading instructions and data. The program gets eight separate pins to communicate with the outside world. That separation lets the program act as an SPI controller while the host remains connected.

![The host loads a 64-word program and data. The engine controls direct I/O, serial timing and SPI transfers on P0 through P7.](docs/images/diagrams/engine.svg)

The engine runs one instruction stream. It can drive pins directly, wait for an input or hand a byte to a hardware transmitter. While that transmitter shifts bits onto a wire, the program can prepare the next byte or check an incoming packet.

[Explore the architecture](docs/guides/engine.md) · [Pin assignments and host commands](docs/info.md) · [RTL](src/)

### How long is a pulse?

This is the complete [first example](programs/pulse.asm). The first operand selects P0. The second sets its value or output enable.

```asm
OUT   0x01, 0x00    ; Set the output latch low
OE    0x01, 0x01    ; Start driving P0
OUT   0x01, 0x01    ; Rising edge
DELAY 19
OUT   0x01, 0x00    ; Falling edge
DELAY 4
HALT                ; Release the pin
```

![P0 goes high at cycle 3, falls at cycle 23 and returns to high impedance at cycle 28](docs/images/diagrams/pulse.svg)

Why 19? The falling-edge instruction takes one clock too. P0 stays high for 20 clocks, or **400 ns at 50 MHz**. The original software demo assumes 20 MHz, so its pulse lasts 1 µs. Z means the chip has stopped driving the pin.

[Change the example](docs/guides/engine.md#change-the-pulse) · [Assembler reference](tools/README.md) · [Wiring examples](docs/guides/examples.md)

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

Could the chip handle rules it was never specifically designed for? We wrote down three wire contracts before writing their assembly programs.

| Program | The rule | Test result |
| --- | --- | --- |
| [Kite](experiments/invented/kite.asm) · 28 words | Encode two bits in the width of each pulse. | All 256 byte values transmitted |
| [Rill](experiments/invented/rill.asm) · 43 words | Read a three-bit challenge and answer with three timed pulses. | 296 replies and 40 malformed requests ignored |
| [Tern](experiments/invented/tern.asm) · 32 words | Listen on two shared wires, then take control only for an accepted token. | 256 acknowledgments and 253 silent rejections |

![Kite sends 1B hexadecimal using four progressively wider pulses, a delimiter and four check symbols](docs/images/diagrams/kite.svg)

Try `python -m experiments.invented.run --model`. The checker tests the three programs and rejects eight intentionally damaged cases. The [wire rules](experiments/invented/SPEC.md) and [results](docs/INVENTED_PROTOCOLS.md) explain exactly what was tested.

## Physical design

![Locations of selected registers from the routed netlist, including the large instruction memory bank](docs/images/renders/03-annotated-logic-placement.png)

The cyan dots mark the 1,536 bits of instruction memory. Each bit occupies a flip-flop. The smaller groups hold data, transfer queues and host state. The dots identify selected registers, so their boundaries do not measure the area of a complete block.

[Explore the metal layers and zoom into a memory cell](docs/guides/layout.md)

## What passed

| Question | Evidence |
| --- | --- |
| Does the physical design meet 20 ns? | [Main GDS run](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51979229600) achieved +2.321 ns setup and +0.169 ns hold slack. All 25 functional gate jobs and 10 prechecks passed. |
| Do the models predict the pins? | [64 generated programs](docs/PROGRAM_COMBINATIONS.md) matched RTL. A 24-program subset also matched functional gates. |
| Does it work on an FPGA? | [Job 2443](docs/KV260_SWAP.md) switched protocols on one bitstream. [Job 2444](docs/KV260_F5.md) passed 28 batches with internal peers and rejected 56 altered observations. |

Functional gate simulation checks logic. Routed static timing analysis checks timing. The FPGA exercises the design at about 20 MHz with internal peers. External electrical compatibility and operation on fabricated silicon remain untested.

**Where it runs out of room.** One program must fit in 64 words. Data storage holds 16 bytes. Queues can fill, a slow peer can stall progress, and STOP can interrupt a transfer. [See how the engine handles backpressure and recovery.](docs/guides/engine.md#when-a-queue-fills)

[Documentation map](docs/README.md) · [Reproduce the results](docs/COMPETITION.md) · [Test suite](verification/README.md) · [License](LICENSE)
