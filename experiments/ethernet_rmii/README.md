# 10 Mb/s Ethernet RMII model

The model represents a full-duplex MAC connected to a PHY that exposes
synchronous RX_DV separately from CRS_DV. Each tick represents a 50 MHz
reference clock. One dibit spans ten ticks at 10 Mb/s. TX sends the least
significant dibit of each byte first. See the PHY timing and pin contract
in [the architecture review](../../docs/USB_ETHERNET_REVIEW.md#ethernet-target)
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

`rmii_mac.v` uses a single 50 MHz reference clock and synchronous, active-low
reset. The TX and RX packet slots are independent. Each RX dibit uses ten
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
  experiments/ethernet_rmii/rmii_mac.v \
  "$PWD/experiments/ethernet_rmii/rmii_replay.cpp"
runs/rmii-rtl-check/obj/Vrmii_mac runs/rmii-rtl-check/vectors.txt
```

The replay checks TX pins, packet ownership, byte readback, and status every
clock. It covers all ten RX start offsets, minimum and maximum frame sizes,
overlapping TX and RX, the exact TX interframe gap, and all seven drop codes.
