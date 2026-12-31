# Programmable protocol emulator ASIC

Load a sensor waveform generator, an NEC remote-control envelope and a
UART-to-SPI bridge, then restore the first program with new data. One
routed design ran all four phases in functional simulation without a
chip reset. The host stopped the engine for each reload.

**[Demonstrations and measured results](docs/COMPETITION.md)**
| [Pinout and loader](docs/info.md) | [FPGA validation](docs/KV260_F5.md)

The Tiny Tapeout ASIC targets IHP CMOS5L, 8x4 tiles and 50 MHz. It has
64 x 24-bit instruction memory, [16 bytes of host storage](docs/STORE_RTL.md),
FOLD and queued transfers (SERIAL_CAPS flags FF). See the
[base architecture](docs/ARCHITECTURE.md) for the original instruction set.
The older 20 MHz examples below use clock-specific timing constants.

Try the [retry demo](docs/TRANSACTION_GATE.md) with
`python -m experiments.transactions.demo --export` or run the
[invented wire protocols](docs/INVENTED_PROTOCOLS.md) with
`python -m experiments.invented.run --model`. Both use software only.

## Reprogramming one instance

The [switching demo](docs/PROTOCOL_SWAP.md) loads SENT, NEC, UART/SPI
and SENT again using the host SPI interface. The engine stops between
programs and stays selected without a chip reset. The final SENT load
uses the original 64-word program with new data. The routed netlist
reproduced the RTL trace. [KV260 job 2443](docs/KV260_SWAP.md#job-2443-review)
checked the sequence on a single FPGA bitstream with internal peers.

Run `python -m docs.verify_entry` to verify the hardware inputs, assemble
the four loads and check the host vectors. Run `python scripts/workflow.py test-model` for the software checks.
The [CRC-16 SENT regression](docs/KV260_FULL_CRC.md) and switching demo
include separate local Questa instructions for RTL and functional gate
replay. Both use the netlist from [candidate 51892101097](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51892101097).
The [main GDS run 51979229600](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51979229600)
at 38cb31e produced the same routed Verilog and OASIS.
The earlier [45/47-word comparison](docs/REPROGRAM_REGRESSION.md)
isolates two UART/SPI policies on the same input. USB and Ethernet
remain historical references at e907eeb.

## Run the pin tests

From the repository root on Windows:

```powershell
python scripts/questa_engine.py --bin "C:\intelFPGA\23.1std\questa_fse\win64"
```

The runner assembles `programs/pulse.asm`, drives the physical SPI loading pins
in simulation and compares the sampled outputs and enables against the model at
every execution edge. It then loads [the UART program](programs/uart_tx.asm) over
SPI. The pin checker verifies a driven idle bit, start bit, eight data bits of
0x96 LSB first, one stop bit and release of P1. At 20 MHz each bit spans 174
clocks (8.70 us), giving 114943 baud, 0.22% below 115200. Use an external
pull-up to hold TX idle high once HALT releases P1. Each run saves its commands, tool versions, input hashes,
transcripts, CSV and result (as available) under `runs/questa-engine-*/`.
The official RTL and gate-level jobs use the same pin driver and comparison.

To stream UART bytes, load the 13-word [FIFO UART program](programs/uart_fifo_tx.asm)
and send START. While selected, `uo[4]` high means the four-byte TX FIFO has
space. For example, hold host CS low and transfer `07 01 A5 00 00` over
mode-0 SPI to enqueue 0xA5. The last two returned bytes are status and
response length. `00 00` means accepted and `05 00` means full. Retry
a full write once space is available. The program drives P1 high while
waiting, sends each byte as 8N1 and loops until STOP. To finish the last
frame, wait for its stop bit before sending STOP. The TX count covers
queued bytes and excludes the byte already in the shifter.

## Read a Serial Wire Debug port ID

Both images use P3 for SWCLK and P2 for bidirectional SWDIO. They support
one single-drop target with a one-clock turnaround and overrun detection
disabled. Use compatible I/O levels, a weak pull-up on SWDIO and a defined
low SWCLK when released. P3 must read back its driven level through the chip
input. The testbench models this connection.

| Target at START | Build the hex image from the repository root | Host call after START |
|---|---|---|
| Already in SWD mode | `python -m tools.assembler programs/swd_dpidr.asm -o runs/swd.hex` (50 words) | `read_dpidr(write_tx, read_rx)` |
| SWJ-DP in JTAG mode, supports direct JTAG-to-SWD selection | `python -m tools.swd > runs/swj.hex` (64 words) | `read_dpidr(write_tx, read_rx, select_swj=True)` |

In Windows PowerShell 5.1 use `python -m tools.swd | Set-Content -Encoding ascii runs/swj.hex`
for an ASCII hex file. Create the output directory first.

1. Issue CLEAR, load and commit the selected image through SPI, configure
   push-pull with CONFIG_OD 0, and issue START.
2. Call the matching helper from `tools.swd`. Supply callbacks that write
   one FIFO byte with SPI WRITE_TX and return one byte with READ_RX, waiting
   for TX_READY or RX_VALID respectively. Apply a transport timeout and check
   FAULT while polling. The helper returns a 32-bit integer after an OK ACK
   and even parity, or raises SWDError with the rejected response.
3. Wait for RUNNING to clear before starting another transfer. After a WAIT
   or a failed transfer, a fresh START repeats line reset and the request.
   If the SPI transport fails mid-transfer, STOP and CLEAR before retrying.

The SWJ image first clocks SWDIO high 56 times and sends the 16-bit selection
key `0xE79E` LSB first. The helper writes one key bit per FIFO byte. SWCLK
can pause low between bits while the host services the FIFO. Both images
then send 56 high reset clocks, two low-data idle clocks, and request
byte `A5` LSB first. It releases SWDIO for one turnaround clock. During
reception, each FIFO byte `01` clocks one bit and queues its value (0 or 1).
SWCLK waits low while the host services the FIFOs. The helper reads the three
ACK bits, then 32 data bits and one parity bit on OK. WAIT and FAULT end
after ACK. For an invalid ACK, the host clocks out a possible data phase
with SWDIO released before reporting the error. A final FIFO byte `00`
selects turnaround, eight low-data idle clocks and HALT. Pin timing assumes
a 20 MHz engine clock. [Arm ADIv5 specification, chapters B4 and B5](https://documentation-service.arm.com/static/622222b2e6f58973271ebc21)

### Read the ID from a PC through USB

The host tool loads the program over SPI, sends START, services the FIFOs,
and prints `DPIDR=0x........` after parity and HALT checks. It assumes an
FT232H adapter with compatible I/O levels and a working PyFtdi USB driver.
Select the ASIC on the board, supply its 20 MHz engine clock, and clock reset
low then release it with host CS high. Give the tool exclusive use of the
stopped engine and its program memory.

| FT232H | Emulator |
|---|---|
| AD0 | ui[0], host SCK |
| AD1 | ui[1], host MOSI |
| AD2 | uo[0], host MISO |
| AD3 | ui[2], host CS_N (idle high) |
| GND | Common ground with emulator and target |

Connect P3 to target SWCLK and P2 to target SWDIO. For a single-drop target
starting in JTAG mode, run these commands in the feature checkout:

```sh
python -m pip install pyftdi
python -m tools.swd_host --swj --wait-retries 2
```

Omit `--swj` for a target already in SWD mode. The example allows three
total attempts. Each WAIT completes turnaround and idle before the next
START. After an initial SWJ selection, retries use the 50-word direct SWD
image and repeat line reset and the ID request. The default retry count is
zero. FAULT, malformed ACK, parity and transport errors end the read.
`--timeout` bounds each engine polling wait in seconds. USB transfers also
depend on the driver's own timeout. The adapter uses synchronous GPIO to
clock one SPI frame per CS assertion and hold CS around the clock pulses.
[PyFtdi host setup](https://eblot.github.io/pyftdi/installation.html)

## Receive PS/2 keyboard scan codes

Load [the 28-word PS/2 receiver](programs/ps2_rx.asm) over the mode-0 host SPI
port. P2 is keyboard clock and P3 is keyboard data. The program leaves both
pins released throughout. For a physical keyboard, use pull-ups and an interface
compatible with both the keyboard and the chip I/O voltage.

1. While the bus is idle high and the engine stopped, issue CLEAR, BEGIN_LOAD
   with length 28, all WRITE_WORD commands, COMMIT_LOAD, then START.
2. The keyboard supplies each clock. At the falling edges the engine checks a
   low start bit, shifts eight data bits LSB first, checks odd parity, and
   checks a high stop bit. Only a complete valid byte enters the RX FIFO.
3. While RX_VALID is high, send `08 00 00 00 00` under one CS assertion.
   The final three reply bytes are status, payload length and scan code. A
   press/release sequence can return `1C F0 1C` across three reads.
4. Drain the four-byte FIFO in time for each new frame. Fault codes are 0x81
   for bad framing, 0x82 for bad parity, 0x03 for a missing in-frame clock
   level (4,000 clocks, 200 us at 20 MHz), and 0x05 for RX overflow. Drain
   previously accepted bytes before CLEAR. After the keyboard returns to idle,
   issue CLEAR and START to receive again.

The program listens indefinitely between frames. This milestone covers
keyboard-to-host traffic. The simulated keyboard supplies the eleven-bit
frame independently of the receiver program. See the PS/2 section of the
[Digilent reference manual](https://digilent.com/reference/_media/reference/programmable-logic/nexys-2/nexys2_rm.pdf).

## Send a PS/2 keyboard Echo

With the engine clock at 20 MHz, run `python -m tools.ps2` to print the 60
24-bit words in load order. The image sends one Echo command and then runs
the scan-code receiver above. P2 is clock and P3 is data. Both lines need
pull-ups to a compatible interface voltage.

1. With the keyboard idle and the engine stopped, send CLEAR, BEGIN_LOAD with
   length 60, each WRITE_WORD, then COMMIT_LOAD. Set CONFIG_OD to `0x0C` (SPI
   request bytes `05 01 0C`) before START.
2. START inhibits clock for at least 110 us, asserts data low and releases
   clock. The keyboard clocks in `EE` LSB first, odd parity and stop. It then
   pulls data low in the electrical ACK clock slot.
3. Poll RX_VALID and FAULT. Read the first valid reply with READ_RX
   (`08 00 00 00 00`) and compare the returned byte with `EE`. Report any
   other byte as an unexpected response. Subsequent valid scan codes also
   enter the FIFO. Use STOP when finished.
4. Allow for the keyboard to start clocking (about 16 ms maximum in this
   image), then for the command and reply. A high electrical ACK bit faults
   with `83`. A missing first clock or stalled in-frame transition faults
   with `03`. After ACK the receiver can wait indefinitely for a new frame.
   Use a host deadline, for example 40 ms from START, and issue STOP if the
   reply is still missing. With the bus back at idle, CLEAR and START retry
   the same loaded command.

The shared pin regression exercises Echo on resolved open-drain lines.
The command framing and clock ownership follow the Freescale keyboard
reference design. [Reference manual, section 1.5.4](https://www.nxp.com/docs/en/reference-manual/DRM014.pdf)

## Receive UART bytes

Load [uart_rx.asm](programs/uart_rx.asm), hold P2 high at idle, then issue START.
Drive 115200-baud 8N1 into P2 with a 20 MHz project clock. When `uo[3]`
(RX_VALID) rises, transfer `08 00 00 00 00` under one SPI CS assertion.
The last three returned bytes are `00 01 xx`, where `xx` is the oldest
received byte. A four-byte FIFO buffers arrivals while the host is busy.
A short start pulse is ignored. A low stop bit faults with code `80` hex.
A fifth byte received while the queue is full faults with code `05`.
Earlier bytes remain readable after either fault. Drain them, issue CLEAR,
return P2 to idle high and issue START to resume.

## Talk to an SPI peripheral

Connect P0 to CS_N, P1 to MOSI, P2 to MISO and P3 to SCK. Use a pull-up on
CS_N if the peripheral must stay deselected when the engine releases its pins.
The host loading interface on `ui[2:0]` always uses mode 0. Select the
peripheral mode by loading the corresponding program.

| Program | SCK idle | Peripheral samples MOSI on |
| --- | --- | --- |
| [spi_mode0.asm](programs/spi_mode0.asm) | Low | Rising edge |
| [spi_mode1.asm](programs/spi_mode1.asm) | Low | Falling edge |
| [spi_mode2.asm](programs/spi_mode2.asm) | High | Falling edge |
| [spi_mode3.asm](programs/spi_mode3.asm) | High | Rising edge |

1. With the engine stopped, issue CLEAR to discard previous FIFO contents and
   CONFIG_OD with mask zero for push-pull outputs. Assemble the chosen image,
   then send BEGIN_LOAD, its WRITE_WORD commands and COMMIT_LOAD.
2. Enqueue a byte with WRITE_TX and send START. Each queued byte produces
   eight MSB-first clocks under one CS assertion. At a 20 MHz project clock,
   SCK runs at 1 MHz, with 500 ns from CS assertion to the first edge and
   500 ns from the final edge to CS release.
3. When RX_VALID rises, use READ_RX to get the corresponding peripheral byte.
   Enqueue more bytes while TX_READY is high. An empty TX queue leaves CS high
   and SCK idle. A full RX queue can hold up delivery of the most recent reply.
   CS returns high before that wait, and reading a byte allows the program to resume.
4. Read the last expected reply before sending STOP for a clean finish.
   STOP during a transfer aborts it and releases the pins.

These examples frame each byte separately. A peripheral that needs command,
address and data under one CS assertion needs a program that holds P0 low across
those bytes.

## Talk to an I2C target

Connect P2 to SCL and P3 to SDA, each with an external pull-up to a compatible
I/O supply. Leave P7 unconnected so its pad reads back the level it drives. The program
drives a host control bit on P7 and branches on its synchronized value. This
lets a target hold SDA low across an ACK while stretching SCL. The target sees
only SCL and SDA. This example uses one controller with a 20 MHz project clock.

For example, write register index 0x5A to target 0x53 and read two bytes back
under a repeated START. From the repository root run

```sh
python -m tools.i2c --rate 400 --address 0x53 --write 5a --read 2 -o i2c.hex
```

1. With the engine stopped, send CLEAR and CONFIG_OD with mask `0x0C`. Load
   the hex words with BEGIN_LOAD and WRITE_WORD, then COMMIT_LOAD. The write
   image uses 46 words. Direct and combined reads use the same 64-word image.
   Use `--rate 100` for the slower timing.
2. Queue up to four of the printed bytes using WRITE_TX and issue START.
   This example produces `A6 80 5A C0 A7 00 00 80`. Only `A6 5A` and
   the repeated address `A7` are transmitted as data bytes on I2C. The
   remaining bytes tell the program when to continue, restart, ACK, or NACK.
3. Feed the remaining bytes whenever TX_READY is set. Service RX_VALID with
   READ_RX while waiting, especially for reads longer than four bytes. The
   engine holds SCL low while it waits for either FIFO. Check FAULT while
   servicing both queues because a target NACK can end the transfer early.
4. The program sends the last-byte NACK on reads and generates STOP
   automatically. Wait for RUNNING to clear and drain any remaining replies.
   A target NACK generates STOP and fault `0x81`. A pin WAIT that expires
   releases all outputs and reports `0x03`. Each WAIT permits 1,000 sampling
   clocks (50 us), including synchronization. Clear stale FIFO bytes and
   faults with CLEAR before starting a new transaction on an idle bus.

Omit `--read` for a write, omit `--write` for a direct read, and omit both
for an address-only write probe. After loading an image, software can change
the address, payload, and length on each transaction using
`tools.i2c.transaction`. The image selects the speed and whether the
transaction ends in a read. Host SPI bandwidth, FIFO waits and clock stretching
can reduce transaction throughput. Arbitration, target mode and 10-bit
addressing are outside this program's scope.

## Scan a JTAG target

Connect P0 to TMS, P1 to TDI, P2 to the target's TDO and P3 to TCK.
The host loads the 14-word controller image through the existing SPI port.
The examples below generate the image and host FIFO bytes.

```sh
python -m tools.assembler programs/jtag.asm -o runs/jtag.hex
python -m tools.jtag reset
python -m tools.jtag ir 4 0x2
python -m tools.jtag dr 13 0x1791
```

With the engine stopped, send CLEAR, CONFIG_OD with mask zero, then BEGIN_LOAD,
WRITE_WORD for each word, COMMIT_LOAD and START. For each byte printed by the
three JTAG commands, send WRITE_TX. Bit 0 drives TMS and bit 1 drives TDI.
Each byte produces exactly one rising TCK edge and one READ_RX reply containing
TDO in bit 0. Service TX_READY and RX_VALID together when streaming. The
four-byte FIFOs can stall the engine with TCK low. Drain every reply, including
the six reset-sequence replies, to keep scan data aligned.

The reset sequence puts an unknown TAP into Run-Test/Idle. Each IR or DR scan
starts and ends in Idle and shifts least-significant bit first, with TMS high
on the final data bit. Pass the entire group of replies for one scan to
`tools.jtag.decode_scan(register, width, replies)`. Only the shift cycles
carry register data. The example instruction and widths belong to the test
target. Use the attached target's instruction encodings and scan lengths.
After the last reply, send STOP to release the three driven pins. For a board
that needs TCK to stay low through STOP or deselection, provide a pull-down
sized for the target's input circuit.

At a 20 MHz engine clock TCK stays high for 500 ns and low for at least
600 ns between queued cycles. Host SPI transfers and FIFO servicing extend
the low period. This implementation prioritizes arbitrary scan lengths and
explicit TAP control. TRST is optional and the program uses TMS for reset.

## Run the software baseline

Python 3.10+ is sufficient; no third-party packages or EDA tools are required:

```text
python scripts/workflow.py test-model
python scripts/workflow.py demo
```

The demo assembles [programs/pulse.asm](programs/pulse.asm), runs it in the Python
model, and writes `runs/pulse.hex`, `runs/pulse.csv` and `runs/pulse.vcd`. P0 is
high from cycle 3 to cycle 23: 20 cycles, or 1 us at the assumed 20 MHz clock.
HALT releases it at cycle 28. See [model/README.md](model/README.md) for API/scope
and [tools/README.md](tools/README.md) for assembly syntax and image formats.
These files describe the Python model.

## Start here

1. Run `python scripts/workflow.py check` and `python scripts/workflow.py doctor`.
2. The official Tiny Tapeout template is already imported; its exact commit is recorded in `config/template-lock.json`. Do not rerun the importer over existing files.
3. Read `test/README.md` and `info.yaml` for RTL simulation and the engine source list.
4. The template adder at c9e002c is historical. The main storage layout is from run 51979229600.
5. See the [environment setup](docs/SETUP.md) for tool requirements.

The official Tiny Tapeout flow is authoritative for submission. Cadence provides custom-block design and characterization; Questa provides additional verification; Vivado is optional FPGA validation. No Cadence-only tapeout flow is substituted for Tiny Tapeout.

## Commands

```text
python scripts/workflow.py check
python scripts/workflow.py doctor
python scripts/check_fold_inputs.py --storage
python scripts/workflow.py test-model
python scripts/workflow.py demo
```

`check` validates this starter workspace only. It does not simulate RTL or run DRC, LVS, timing, or precheck. `doctor` reports executable discovery, not working licenses or PDK qualification.

## Layout

| Path | Purpose |
| --- | --- |
| src/, test/, info.yaml | Engine RTL, pin-level simulation and Tiny Tapeout configuration |
| model/ | Cycle-level Python ISA model; host SPI wire timing is not modeled |
| tools/ | Assembler for the SPI-loadable instruction images |
| programs/ | Timed pulse, UART TX/RX and SPI controller examples |
| verification/ | Assembler and cycle-model tests |
| macros/ | Portable custom-macro deliverables and interface contracts |
| scripts/ | Reproducible setup and checks |
| config/ | Committed version references; local settings are ignored |
| docs/ | Architecture, setup, handoffs and decisions |
| runs/, cadence-work/ | Ignored run output and authoritative local Cadence workspace |

Keep PDKs, credentials and proprietary assets out of Git. Follow the template's license for imported materials; choose and document a compatible license for original project work before public submission.

## Earlier packet experiment

The [35-word implementation](docs/PACKET_RTL.md) documents the original
XOR/compare and timed receive extension. Its [physical study](docs/PACKET_PHYSICAL.md)
predates the integrated storage design.
