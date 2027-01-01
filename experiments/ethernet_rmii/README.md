# 10 Mb/s Ethernet RMII model

> Historical experiment. See the [current engine](../../docs/guides/engine.md) and [50 MHz instruction set](../../docs/ARCHITECTURE.md) for the implemented design.

The model represents a full-duplex MAC connected to a PHY that exposes
synchronous RX_DV separately from CRS_DV. Each tick represents a 50 MHz
reference clock. One dibit spans ten ticks at 10 Mb/s. TX sends the least
significant dibit of each byte first. See the PHY timing and pin contract
in [the architecture review](../../docs/legacy/USB_ETHERNET_REVIEW.md#ethernet-target)
and [the TI datasheet, sections 4.4 and 6.4.2](https://www.ti.com/lit/ds/symlink/dp83848i.pdf).

| Operation | Model contract |
| --- | --- |
| `queue_tx(frame)` | Commit a complete header and payload of 14 to 124 bytes. The MAC pads to 60 bytes, appends a four-byte FCS, and emits preamble and SFD separately. A second commit while the slot is occupied raises `BufferError`. |
| `tick(rx_dv=..., rxd=..., rx_er=...)` | Sample PHY receive inputs and return `TxPins(en, data)` for the same reference-clock tick. TX and RX can progress simultaneously. |
| `take_rx()` | Return a validated 60- to 124-byte frame with its padding and free the receive slot. Return `None` when no frame is available. |
| `reset()` | Release the TX slot, discard active and pending RX data, and clear counters. |

TX emits 480 idle ticks between frames. RX counts the first valid tick as
tick zero of a dibit and samples at tick five. RX_DV must span complete
dibits and drop before the next frame. The receiver accepts the SFD
following 7 to 31 consecutive preamble dibits. A full preamble and SFD
account for 32 dibits. RX reserves its 128-byte slot on the first valid
tick and publishes a frame only after the validity window closes and the
length and FCS pass. A frame that arrives while the slot is occupied is
dropped even if the host frees the slot mid-frame. Drop counters distinguish
occupied slots, PHY errors, malformed preamble, alignment, runt, oversize,
and FCS errors.

Run the independent PHY trace tests with

```text
python -m unittest verification.test_ethernet_rmii -v
```

The tests use Python's `zlib.crc32` as the FCS reference. They check the
full transmitted tick sequence, all ten RX start offsets, frame boundaries,
recovery after malformed frames, exact interframe gap, and overlapping
transmit and receive traffic. The model uses the synchronous RX_DV sequence
described above. PHY traces, board electrical behavior, an SPI packet
transport, and 50 MHz ASIC timing are future checks.

## Standalone RTL

[rmii_mac.v](../../src/rmii_mac.v) uses a single 50 MHz reference clock and active-low
reset with asynchronous assertion. The TX and RX packet slots are independent. Each RX dibit uses ten
reference-clock ticks and is sampled at phase five following RX_DV assertion.

| Interface | Contract |
| --- | --- |
| `tx_write`, `tx_data`, `tx_ready` | Stage one byte on a rising edge when ready. Stage 14–124 bytes, starting at the destination address. |
| `tx_commit`, `tx_busy`, `tx_done` | Commit on a separate rising edge. The slot stays busy through the final FCS dibit. The one-cycle done pulse frees the slot. The next frame still observes the full interframe gap. |
| `tx_abort`, `tx_commit_error` | Abort discards uncommitted bytes and takes priority over a simultaneous request. A short or busy commit pulses the error output. A committed frame runs to completion unless reset. |
| `rx_pending`, `rx_length`, `rx_release` | A validated frame is visible after RX_DV falls. The length excludes FCS and includes any padding. Release frees the slot. A release at the start of a new frame makes the slot available to it. |
| `rx_index`, `rx_data` | Registered byte read on each rising edge. Reads outside the owned frame return zero. |
| `rx_drop` | A one-cycle code when a rejected RX frame ends. Codes 1–7 identify an occupied slot, PHY error, invalid preamble, misalignment, runt, oversize, and bad FCS, respectively. Zero indicates no drop. |

The TX slot stores up to 124 header and payload bytes. The RX slot stores up
to 128 bytes including FCS, for a combined 2,016 packet-storage bits.
Reset invalidates the packet slots without clearing storage bytes.

From the repository root, generate the reference vectors and replay them
with Verilator and the C++ compiler.

```sh
mkdir -p runs/rmii-rtl-check
python experiments/ethernet_rmii/make_rtl_vectors.py runs/rmii-rtl-check/vectors.txt
verilator -Wall --cc --exe --build --top-module rmii_mac \
  --Mdir runs/rmii-rtl-check/obj \
  src/rmii_mac.v \
  "$PWD/experiments/ethernet_rmii/rmii_replay.cpp"
runs/rmii-rtl-check/obj/Vrmii_mac runs/rmii-rtl-check/vectors.txt
```

The replay checks TX pins, packet ownership, byte readback, and status every
clock. It covers all ten RX start offsets, minimum and maximum frame sizes,
overlapping TX and RX, the exact TX interframe gap, and all seven drop codes.

## Integrated ASIC mode

Drive both mode straps to defined levels while the selected ASIC is held
in reset. Change modes and clock frequencies with reset asserted. The host
SPI pinout remains the same in all three modes.

| USB strap `ui[3]` | RMII strap `ui[4]` | Mode | Clock |
| --- | --- | --- | --- |
| 0 | 0 | Programmable engine | 20 MHz for the checked-in examples |
| 1 | Either | USB low-speed HID | 24 MHz |
| 0 | 1 | Ethernet RMII | Shared 50 MHz PHY reference |

| ASIC pin | RMII mode |
| --- | --- |
| `uio[0:2]` | Outputs TXD0, TXD1, TX_EN in that order |
| `uio[3:6]` | Inputs RXD0, RXD1, RX_DV, RX_ER in that order |
| `uo[3]`, `uo[4]`, `uo[6]` | RX packet pending, TX slot ready, RMII mode active |
| `clk` | Common 50 MHz oscillator with the PHY |

Use a 10 Mb/s full-duplex PHY configuration with synchronous RX_DV.
The prototype reuses the existing bidirectional pins, so a board with
multiple peripherals must electrically isolate their competing drivers.
Configure the PHY through board straps or separate management software.
The MAC has no MDIO port.

### Packet commands over host SPI

Use the existing mode-0 command framing and one CS assertion per request.
The response starts with status and reply length, followed by the reply
bytes. A rejected command returns zero reply length and leaves the packet
state unchanged.

| Opcode | Request payload | Meaning |
| --- | --- | --- |
| `60` STATUS | Empty | Returns flags, last RX drop code, staged TX byte count, owned RX length, and RX read cursor. Flags bits 0–3 are TX ready, TX busy, TX completed, and RX pending. |
| `61` TX_WRITE | 1–4 bytes | Append in wire order. CS released before the request is complete discards the partial command. |
| `62` TX_COMMIT | Empty | Commit 14–124 staged bytes for transmission. A successful commit clears TX completed and the staging count. Completion reasserts the sticky flag. |
| `63` TX_ABORT | Empty | Discard staging while the TX slot is idle. |
| `64` RX_READ | Empty | Return the next byte and advance the cursor on command acceptance. |
| `65` RX_SEEK | One byte | Position the cursor at an index below the owned frame length. This also lets the host retry a read after a reply is lost. |
| `66` RX_RELEASE | Empty | Return the packet slot and reset the cursor. |

Status codes are 0 for success, 1 for unknown command, 2 for incorrect
request length, 3 for an unavailable slot or invalid state, and 5 for an
append beyond the 124-byte capacity. TX ready means an append may fit.
Check the staging count for the exact remaining capacity. The RX drop code
is retained across reads and releases until another drop or reset. A frame
arriving while the RX slot is occupied is discarded, so use spaced traffic
for this SPI-serviced prototype.

### Physical feasibility run

The integration branch targets a 20 ns period with all modes in the timing
netlist. The RMII ports override the fallback delays in both PNR and
sign-off SDC. The [DP83848I datasheet](https://www.ti.com/lit/ds/symlink/dp83848i.pdf)
specifies 2–14 ns PHY output delay, 4 ns PHY input setup, and 2 ns PHY input
hold. The branch uses 1.5/14.5 ns input delays and −2.5/4.5 ns output
delays (min/max). The extra 0.5 ns per bound assumes a common reference
with bounded relative clock and data flight times. Board timing must
verify that assumption.

Review routed area, congestion, setup and hold at every available corner,
and the individual PHY input and output paths. Also check the configured
fanout limit, precheck and gate-level pin regression. A 50 MHz synthesis
target does not establish the achieved clock rate.
