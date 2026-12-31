## How it works

A host can turn the same eight pins into a sensor output, a remote
control signal or a serial bridge. The host uses a separate SPI port
to load up to 64 volatile 24-bit instructions. Reset clears the loaded program.

The engine runs one program at a time. Hardware handles the timing of
individual bits, so a UART reply can overlap a queued SPI transfer.
The program has 16 bytes of shared storage. Each host FIFO holds four bytes.

On the routed storage design the host loaded SENT (64 words), NEC (29),
UART/SPI (47), then the same SENT image with different sensor values.
The engine stayed selected throughout. Each change paused service for
STOP and reload. The ASIC timing target is 50 MHz (20 ns). Earlier
20 MHz examples use different cycle counts. USB and Ethernet blocks from
revision e907eeb are absent. There are no reset mode straps.

| Fixed signals | Function |
| --- | --- |
| clk, ena, rst_n | System clock, select, active-low reset |
| ui[0], ui[1], ui[2] | Host SCK, MOSI, active-low CS |
| ui[7:3] | Ignored |
| uo[0], uo[1], uo[2] | Host MISO, running, sticky fault |
| uo[3], uo[4] | RX FIFO has data, TX FIFO has space |
| uo[7:5] | Zero |
| uio[7:0] | Program pins P7 through P0, each with output enable |

P0 carries the digital SENT or NEC envelope in the switching demo.
The 47-word image uses P1 UART TX, P2 UART RX, P3 SPI SCK, P4 MOSI,
P5 MISO and P6 active-low CS. P0 and P7 are released in that phase.
The older standalone SPI examples instead use P0 CS, P1 MOSI, P2 MISO
and P3 SCK. Check the loaded image before wiring.

## How to test

The host sends one command per chip-select interval. Keep the protocol
pins isolated from other drivers while changing programs.

1. Assert ena, hold host CS high and SCK low, and clock rst_n low
   (six clocks in the demo). Release reset and allow synchronization.
   After deselection, clock reset low again while selected.
2. Use mode 0, MSB first. Allow at least eight system clocks per SCK
   half-cycle, between frames with CS high and from CS assertion to
   first rising edge. Keep CS low for command, byte count, payload and
   dummy bytes to receive status, reply length and reply. Require zero
   status. The host MISO always drives, including zero outside reads.
3. For the switching demo read capabilities (0C), expect flags FF,
   issue STOP (01), CLEAR (09), configure serial v2 (0D with payload
   00 0A 00 40) and confirm the version and flags. All commands here
   are hexadecimal. BEGIN_LOAD (02) takes the word count. WRITE_WORD
   (03) appends three bytes high first. Repeat for every word and
   COMMIT_LOAD (04). Check each response.
4. Configure the image's data and peripherals before START (06).
   For stored SENT use BEGIN (24), ordered four-byte blocks (20 through
   23 as needed, zero pad last), COMMIT (25) and PLAY (26) instead of
   START. Supply the byte count at BEGIN and again at PLAY with bit 7
   set for cyclic operation. The program checks the list CRC-16 before
   driving P0. A successful storage commit alone checks no checksum.
5. Observe the two SENT frames, NEC envelope, UART reply and overlapping
   SPI frame, then three more SENT frames. Wait for a safe boundary
   before STOP, which aborts pending work and releases the pins. Disable
   persistent TX and queue profiles before returning to SENT. HALT,
   faults, reset and deselection also release the protocol pins.

For the full transaction sequence see the [switching test](PROTOCOL_SWAP.md)
and [host storage contract](STORE_RTL.md). The [base ISA](ARCHITECTURE.md)
describes the original loader. The [competition guide](COMPETITION.md)
separates software checks, functional simulation and physical results.

## External hardware

Use a host and a logic analyzer with compatible voltage levels. Isolate
other drivers when pin roles change. Provide pull-ups for open-drain
buses and an appropriate interface for any external signaling standard.
The UART/SPI test uses digital peers and a P4 to P5 loopback. NEC needs
an external carrier and IR driver for optical use. SENT timing tests use
digital pulses. No external bus compliance or fabricated silicon result
is claimed.
