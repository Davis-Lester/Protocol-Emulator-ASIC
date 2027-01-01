# Byte/CRC16 synthesis comparison

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Reviewed 2026-12-15 on isolated branch codex/byte-crc-synthesis, based on
c6d0912. Local Codex owns this synthesis and timing experiment under the
user's explicit authorization. The RTL is byte-for-byte unchanged from that
verified baseline. Both configurations enable packed serial, timed receive,
autonomous receive and packet operations. Only ENABLE_BYTE_OPS changes.

## Measurements

| Scope | Byte operations | Mapped area, um² | Cells | Register bits | Worst setup slack, ns |
| --- | --- | ---: | ---: | ---: | ---: |
| Core | Disabled | 166991.6304 | 8550 | 1877 | -2.8628 |
| Core | Enabled | 183593.0502 | 9273 | 2052 | -4.5309 |
| Full chip | Disabled | 440033.8446 | 22406 | 4205 | -17.4036 |
| Full chip | Enabled | 456306.4422 | 23413 | 4380 | -20.5978 |

The core adds 16601.4198 um², 9.9415%, and 175 register bits. The full chip
adds 16272.5976 um², 3.6980%, with the same 175-bit increase. Independent
flattening and optimization make the two area deltas slightly different.
The full-chip scope retains the existing USB and Ethernet blocks.

Core register-path arrival changes from 22.6833 to 24.4042 ns. The critical
launch is pc[0] in both variants, through instruction selection and execution
logic. The endpoints are delay_left[0] when disabled and serial_tx[0] when
enabled. Full-chip register-path arrival changes from 37.2031 to 40.3980 ns.
Both full-chip critical paths launch at reset_pipe[1] and end at
usb.idle_ticks[0], through the shared reset/control network. The enabled
core and whole-chip slack penalties are 1.6681 and 3.1942 ns respectively.

All four 20 ns setup targets fail in this mapping experiment. Synthesis and
timing analysis completed successfully, with these negative slacks explicitly
recorded. The large program-counter and reset fanouts have no physical buffer
repair in this flow. Their cell delays dominate these reports. Clock trees,
placement, wire parasitics, hold repair and routed timing remain unmeasured.

## Method and inspected warnings

Yosys 0.33 (2584903a060), ABC 1.01 (Ubuntu build 2024-04-01), OpenSTA 2.0.17.
Tools were downloaded and extracted into ignored runs/tool-env under WSL
Ubuntu 24.04. System package installation was unnecessary. Package hashes
and tool version logs are retained.

Mapping and timing use sg13cmos5l_stdcell_typ_1p20V_25C.lib from the locally
available pinned IHP source 89d42ee6d2fd9b50b86a1aada6fee6673c3e6008.
The reviewed JSON records the exact Liberty hash. This is a single typical
1.2 V, 25 C comparison. The official Tiny Tapeout flow and its selected PDK
revision remain authoritative for physical qualification.

All runs use identical memory mapping, generic techmap, DFF mapping and ABC
Liberty mapping. Mapping checks passed and no generic cells remained.
Undriven signals from unused address holes in the 124-byte RMII memory are
resolved to zero using setundef -undriven -zero in both configurations.
This experiment makes that explicit synthesis assumption without editing RTL.

STA uses an ideal 20 ns clock, 2 ns input/output delay, 0.1 ns input
transition and 0.005 pF output load. These I/O budgets are experiment
assumptions. External rst_n paths are false-pathed. Internal generated reset
paths remain analyzed, including recovery checks. Reset's missing input-delay
warning is expected under this exception. In the core, the 20 unconstrained
endpoints are constant-zero STATUS response bits. In the chip, uo_out[7]
and the first reset synchronizer D input are tied constants. These were
inspected in each mapped netlist. No STA errors were accepted.

Yosys reports conversion of FIFO storage into registers and skips unsupported
scan-flop functions from the Liberty file. The mapped designs use supported
non-scan flip-flops. Earlier failed setup attempts are preserved under runs/.
The completed run is runs/byte-synth-dqjfak3w, with source hashes, generated
Yosys scripts, mapped netlists, Tcl constraints, full logs and command exits.
The reviewed summary corrects arrival extraction across multiple STA path
groups. Raw area and worst-slack values were already correct.
See [the reviewed JSON](results/BYTE_PACKET_SYNTH_RESULTS.json).

## Decision and reproduction

The additional 3.70% full-chip area supports an isolated official-flow
physical experiment. It buys a verified 59-word program with variable
payload storage, bounded counting, a shared serializer and CRC16 integrity
checking. Physical evaluation should check whether fanout repair restores
50 MHz timing, quantify placed/routed area overhead and inspect DRC/LVS and
all timing corners before integration. These measurements leave physical
timing closure unresolved. GDS and KV260 execution remain pending user
authorization.

Run from a Linux checkout with native tool paths, or use Windows Git through
WSL for a checkout whose .git file contains Windows paths.

```sh
python3 -B -m experiments.variable_packet.run_synth   --yosys /path/to/yosys --abc /path/to/yosys-abc   --sta /path/to/sta --techmap /path/to/yosys/techmap.v   --liberty /path/to/sg13cmos5l_stdcell_typ_1p20V_25C.lib
```

The optional --git argument selects the provenance executable. For the
extracted Ubuntu tools set LD_LIBRARY_PATH to root/usr/lib/x86_64-linux-gnu
and TCL_LIBRARY to root/usr/share/tcltk/tcl8.6. Exact executed commands and
the final parser hash appear in the JSON. scripts/workflow.py check passed
as an infrastructure check. RTL sources match the previously verified
c6d0912 baseline.

AI contribution includes the paired runner, tool setup, result inspection
and this comparison. No remote publication or physical execution occurred.
