# Packed serial RTL feasibility trial

The opt-in shared engine implements configurable packed transfers and branches on received bytes or parity. The same RTL runs the four SPI profiles, the packed JTAG scan, and the SWD ACK and parity decisions from the cycle study. The existing Tiny Tapeout top defaults to ISA v1. Set the elaboration parameter `ENABLE_PACKED_SERIAL=1` to include the trial hardware. A reset still selects the v1 decoder in that build.

## Host contract

Commands use the existing SPI request and response framing, with byte fields sent most-significant byte first.

| Command | Request payload | Successful response | Effect |
|---|---|---|---|
| `0x0C SERIAL_CAPS` | Empty | Two bytes: active ISA version (1 or 2) and feature mask (bit 0 set) | Read at any time in a build with packed serial enabled. |
| `0x0D CONFIG_SERIAL` | Four bytes: 16-bit half-period H, then 16-bit FIFO admission timeout | Empty | While stopped, select ISA v2, invalidate the previous program and partial load, clear TX and RX FIFOs, and reset PC, shifts, loop state, and parity. Preserve the open-drain mask and latched fault. |
| `0x00 STATUS` | Empty | Existing six-byte payload with the active ISA version | Use the running and fault flags to validate completion. |

The default build rejects both extension commands with `BAD_COMMAND`. An enabled build rejects invalid lengths, configuration while running, H below 3, or a zero timeout. STOP and CLEAR preserve the selected ISA version and timing configuration. Reset or Tiny Tapeout deselection restores ISA v1 and releases the pins. After configuring the decoder, load and commit the program using the existing commands.

The [cycle-model study](README.md) specifies instruction encodings and exact edge and sample timing. The RTL implements those operations with the existing two-stage synchronizer and delay counter. During a packed transfer, admission checks both FIFO directions before the first edge. A concurrent host push or pop can supply a byte or free a slot in time for admission. At completion, host reads still observe the FIFO state from before that edge. An accepted STOP suppresses execution and cancels an unfinished transfer. A TX byte already consumed at admission remains spent.

The SWD image uses program traps `0x22` for WAIT, `0x23` for malformed ACK, `0x24` for FAULT, and `0x25` for bad parity. These are distinct from the engine's timeout and instruction faults. The host clears the engine before a fresh attempt. After an accepted START, the host waits for RUNNING to clear with no fault and exactly four RX entries before reading DPIDR. An instance that reports a fault or was stopped by the host invalidates the trial result. The generic RX FIFO supports streaming and can expose tentative bytes before terminal parity is established. Software uses completion status as the validity check for this image.

## Verification and synthesis

Verilator 5.026 matched 24,419 cycles against the Python model at the core command boundary. The test compares pins, output enables, running state, faults, PC, FIFO counts, parity, and host responses. Workloads cover four SPI modes, a 32-bit JTAG scan, every SWD ACK and bad parity, a 64-case phase/order/length sweep at H=3, starvation, timeout, and abort around sample and publication edges. A separate SPI-pin sequence drives the real top-level host interface through capability discovery, configuration, program loading, a captured-data branch, rejection while busy, and deselection while a packed clock is driven. All 97 Python model tests passed.

Yosys 0.62 results for the engine core, with identical generic synthesis commands and no changes to program memory depth or width:

| Build | Boolean primitives including registers | Register bits | Longest combinational path, primitive count |
|---|---:|---:|---:|
| Previous v1 core at `b6d17db` | 5,804 | 1,726 | 52 |
| Trial source, feature disabled | 5,866 | 1,726 | 52 |
| Trial source, feature included | 7,028 | 1,784 | 57 |

Including packed serial adds 1,162 generic primitives (19.8%) and 58 register bits versus the disabled trial. The comparison counts logic in the core only. Counts and path depth do not give routed area or clock timing. The local WASM Yosys Liberty mapping attempt stopped during ABC extraction, before it produced a complete CMOS5L report. Use the pinned flow for cell area and timing at the project's clock constraints.

Yosys also proved all 1,983 equivalence points between the previous v1 core and the trial core with the extension disabled. The proof applies the same synchronous abstraction of async reset to both cores and uses sequential induction. The SPI-pin test separately exercised immediate pin release on deselection.

## Reproduce

From the repository root in this Windows environment:

```powershell
python scripts/workflow.py test-model
python -m experiments.programmable_serial.run_rtl --verilator-root C:/msys64/ucrt64/share/verilator
python -m experiments.programmable_serial.run_rtl --verilator-root C:/msys64/ucrt64/share/verilator --legacy
$techmap = Join-Path (python -c "import pathlib, yowasp_yosys; print(pathlib.Path(yowasp_yosys.__file__).parent)") 'share/techmap.v'
python -m experiments.programmable_serial.run_synth --yosys yowasp-yosys --techmap $techmap
```

The saved run records include the source revision, input hashes, commands, versions, pass criteria, and exit status. Native Yosys can use its installed techmap file without the extra option. The optional `--liberty` argument adds a standard-cell mapping comparison and checks that every cell was mapped before recording area.

Before freezing a demonstration bitstream, measure the enabled trial in the pinned physical flow. This establishes the cost of the shifter, FIFO logic, and branch at the target timing. Then keep one bitstream and load a fresh protocol image against an independent peer. USB and Ethernet timing profiles remain separate work.
