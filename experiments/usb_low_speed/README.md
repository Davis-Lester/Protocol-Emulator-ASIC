# Standalone low-speed USB device RTL

The prototype runs at 24 MHz and handles the digital side of direct-link
1.5 Mb/s USB with an external transceiver. The receiver checks SYNC, PID
complements, stuffing, EOP, and CRC5 or CRC16. The transmitter streams DATA
and handshake packets with NRZI, stuffing, and CRC16 for DATA. The controller
schedules replies 64 clocks after the receiver recognizes EOP.

| Interface | Contract |
|---|---|
| `clk`, `rst_n` | 24 MHz clock and active-low synchronous reset. |
| `line_in`, `line_out`, `drive` | Decoded transceiver states J=0, K=1, SE0=2, SE1=3. Drive the bus only when `drive` is high. The input passes through two registers. |
| `address`, `bus_reset` | The controller supplies the seven-bit address and clears it on the reset pulse. The USB block clears its slots and toggles on reset. |
| `setup_valid`, `setup_take`, `setup_payload` | Read the latest eight-byte EP0 SETUP and consume it on a rising edge with `setup_take`. A new SETUP replaces the previous control state. |
| `out_valid`, `out_take`, `out_length`, `out_payload` | Read up to eight bytes of EP0 OUT and consume them on a rising edge with `out_take`. Only the low `out_length` bytes are defined. |
| `in_ready`, `in_commit`, `in_endpoint`, `in_length`, `in_payload` | Commit one zero-to-eight-byte packet for EP0 or EP1 on a rising edge with `in_ready && in_commit`. A matching ACK releases the slot. |

Byte zero occupies bits 7:0 in each payload. A new OUT is NAKed while its
slot is full. A duplicate is ACKed without changing the slot. An IN with
an empty slot is NAKed. A valid SETUP starts EP0 IN and OUT with DATA1.
Reset requires 72 sampled clocks of SE0. Packet EOP accepts 16–40 sampled
SE0 clocks followed by J.

This branch reconstructs the experiment from model revision `35a7d88`.
The original bundle and commit `ad70d55` were unavailable. The Tiny Tapeout
top level and ASIC file list exclude this experiment. Enumeration and
descriptor policy, transceiver and pad timing, area, and physical timing
require further validation.

## RTL replay

From the repository root with Python and Verilator with a C++ toolchain:

```sh
mkdir -p runs/usb-rtl-recovery
python experiments/usb_low_speed/make_vectors.py runs/usb-rtl-recovery/vectors.txt
rtl=experiments/usb_low_speed
out=runs/usb-rtl-recovery
verilator --lint-only -Wall --top-module usb_ls_device \
  "$rtl/usb_ls_device.v" "$rtl/usb_ls_rx.v" "$rtl/usb_ls_tx.v"
verilator --cc --exe --build -CFLAGS -DVL_TIME_CONTEXT \
  --top-module usb_ls_device --Mdir "$out/obj" \
  "$rtl/usb_ls_device.v" "$rtl/usb_ls_rx.v" "$rtl/usb_ls_tx.v" "$PWD/$rtl/replay.cpp"
"$out/obj/Vusb_ls_device" "$out/vectors.txt"
python -m unittest discover -s verification
```

The Python fixture independently serializes expected USB packets, including
CRC and stuffing. The C++ replay compares the RTL drive enable and driven
symbol on each clock and checks the controller-visible IN, SETUP, and OUT
slots. Cases cover phase offsets and drift, malformed packets, duplicate OUT,
backpressure, IN retry and ACK, SETUP replacement, reset and keep-alive.

## HID enumeration model

`model/usb_hid_control.py` implements one vendor-defined HID interface with
one eight-byte interrupt IN report and a 10 ms polling interval. Supply
the device's VID and PID when creating `HidControl`. The test uses fixture
IDs. The device describes an input-only report and advertises no strings.
The controller serves descriptors and USB Chapter 9 status, device address,
configuration, interface and endpoint halt requests. It also serves HID
GET_REPORT, GET_IDLE and SET_IDLE. A new SETUP clears an EP0 protocol stall.

Run the simulated host from the checkout root:

```sh
python -m unittest -v verification.test_usb_hid_control
python -m unittest discover -s verification
```

Call `HidControl.service()` after each 24 MHz packet-model tick. Deliver
`bus_reset()` before service on a cycle that detects a bus reset. Publish
an eight-byte input report with `set_report()`. The controller publishes
the latest report when configured and whenever it changes. An outstanding
packet stays queued for retransmission until the host ACKs it. An unchanged
report is repeated only when a nonzero HID idle interval expires.

The host test sends serialized transactions through the packet model,
compares the response symbols and advances its address after the status
ACK. A physical adapter will need the packet model's EP0 STALL and
status-OUT controls, plus EP1 enable, halt and toggle reset. The HDL
prototype already exposes the address, receive slots, IN-ready signal
and bus reset. FPGA transceiver and real-host enumeration remain open.

Protocol references are [USB 2.0 Chapters 8 and 9](https://www.usb.org/document-library/usb-20-specification)
and [HID 1.11 Chapter 7](https://www.usb.org/sites/default/files/hid1_11.pdf).
