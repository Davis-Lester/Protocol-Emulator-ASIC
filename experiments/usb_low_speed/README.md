# Standalone low-speed USB device RTL

> Historical experiment. See the [current engine](../../docs/guides/engine.md) and [50 MHz instruction set](../../docs/ARCHITECTURE.md) for the implemented design.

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
  src/usb_ls_device.v src/usb_ls_rx.v src/usb_ls_tx.v
verilator --cc --exe --build -CFLAGS -DVL_TIME_CONTEXT \
  --top-module usb_ls_device --Mdir "$out/obj" \
  src/usb_ls_device.v src/usb_ls_rx.v src/usb_ls_tx.v "$PWD/$rtl/replay.cpp"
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

The host test sends serialized transactions through the packet engine,
compares the response symbols and advances its address after the status ACK.
The Verilator harness runs the same host against the RTL and executes
`HidControl.service()` every simulated 24 MHz clock.

Protocol references are [USB 2.0 Chapters 8 and 9](https://www.usb.org/document-library/usb-20-specification)
and [HID 1.11 Chapter 7](https://www.usb.org/sites/default/files/hid1_11.pdf).

## RTL adapter

Set `HID_CONTROL=1` when instantiating `usb_ls_device` to use these
controls. The default mode supports the original packet replay.

| Signal | Contract |
|---|---|
| `control_stall` | Pulse high for one clock to stall EP0 IN and OUT. A valid SETUP or bus reset clears the stall. |
| `control_status_ready` | Assert with the final EP0 data IN commit and hold through status OUT. The engine accepts the status zero-length packet after the final data packet reaches the wire. Status OUT also completes a read whose final IN ACK was lost. |
| `ep1_configure`, `ep1_enable` | Pulse configure to apply enable, clear halt, discard the queued report and reset the toggle to DATA0. EP1 starts disabled in HID mode. |
| `ep1_halt_update`, `ep1_halt` | Pulse update to set or clear halt and discard the queued report. Clearing halt resets the toggle to DATA0. Configure takes priority if both commands arrive together. |
| `in_available[1:0]`, `in_ready` | Per-endpoint empty flags and the acceptance signal for the selected IN commit. A commit transfers on a rising edge with `in_commit && in_ready`. |
| `in_acked[1:0]` | One-clock pulses for acknowledged IN packets. A slot discarded by setup, reset, or an endpoint command does not pulse ACK. |

On Windows with the MSYS2 UCRT64 Verilator and GCC tools on PATH, build
and run the live RTL simulation from the checkout root:

```powershell
$env:VERILATOR_ROOT = 'C:/msys64/ucrt64/share/verilator'
$out = 'runs/hid-rtl-verify'
$rtl = 'experiments/usb_low_speed'
$sources = @("src/usb_ls_device.v", "src/usb_ls_rx.v", "src/usb_ls_tx.v")
New-Item -ItemType Directory -Force $out | Out-Null
& "$env:VERILATOR_ROOT/bin/verilator_bin.exe" --cc --top-module usb_ls_device -GHID_CONTROL=1 --Mdir "$out/hid-obj" @sources
if ($LASTEXITCODE) { throw 'Verilator failed' }
$generated = Get-ChildItem "$out/hid-obj/*.cpp" | ForEach-Object FullName
g++ -std=c++20 -shared -O0 -DVL_TIME_CONTEXT "-I$env:VERILATOR_ROOT/include" "-I$env:VERILATOR_ROOT/include/vltstd" "-I$out/hid-obj" "$rtl/hid_sim.cpp" @generated "$env:VERILATOR_ROOT/include/verilated.cpp" "$env:VERILATOR_ROOT/include/verilated_threads.cpp" -o "$out/hid_sim.dll"
if ($LASTEXITCODE) { throw 'Simulator build failed' }
python "$rtl/verify_hid_rtl.py" "$out/hid_sim.dll"
```

The harness uses decoded J, K, SE0 and SE1 symbols at the transceiver
boundary. FPGA integration still needs a clock and transceiver interface
and a hardware or firmware implementation of the policy.

## ASIC pin timing

The ASIC pin harness schedules host VP/VM edges in units of 1/256 of an
ASIC clock period. It drives the integrated top through its external pins,
loads a report over SPI, and checks the emitted symbols and transmit enable
against the independent USB encoder. Its reply window is three to five
nominal bit periods after the host releases SE0 at EOP.

From the repository root in PowerShell with MSYS2 UCRT64 Verilator and GCC
on PATH, build and run the harness with

```powershell
$env:VERILATOR_ROOT = 'C:/msys64/ucrt64/share/verilator'
$out = 'runs/usb-asic-async'
$top = 'tt_um_davis_lester_protocol_emulator'
$rtl = (Get-Content info.yaml | Select-String '^    - "(.+\.v)"').Matches |
    ForEach-Object { "src/" + $_.Groups[1].Value }
New-Item -ItemType Directory -Force $out | Out-Null
& "$env:VERILATOR_ROOT/bin/verilator_bin.exe" --cc --top-module $top --Mdir "$out/obj" @rtl
if ($LASTEXITCODE) { throw 'Verilator failed' }
$inc = "$env:VERILATOR_ROOT/include"
$generated = (Get-ChildItem "$out/obj/*.cpp").FullName
g++ -std=c++20 -shared -O0 -DVL_TIME_CONTEXT "-I$inc" "-I$inc/vltstd" "-I$out/obj" @generated experiments/usb_low_speed/asic_pins_sim.cpp "$inc/verilated.cpp" "$inc/verilated_threads.cpp" -o "$out/asic_pins_sim.dll"
if ($LASTEXITCODE) { throw 'Simulator build failed' }
python experiments/usb_low_speed/verify_asic_pins.py "$out/asic_pins_sim.dll"
```

The sweep uses five host bit periods with nominal offsets from −15,000 to
+15,000 ppm, 16 starting phases, and deterministic jitter of up to half an
ASIC clock cycle. The bus reset cases check recovery during an outstanding
SET_ADDRESS and include a 10 ms SE0 pulse. The malformed SETUP cases check
that the device stays silent and responds to the next valid request.
