# Packed serial RTL feasibility trial

> Historical experiment. See the [current engine](../../docs/guides/engine.md) and [50 MHz instruction set](../../docs/ARCHITECTURE.md) for the implemented design.

The shared engine implements configurable packed transfers and branches on received bytes or parity. The same RTL runs the four SPI profiles, the packed JTAG scan, and the SWD ACK and parity decisions from the cycle study. The Tiny Tapeout top includes the trial hardware by default so automatic GDS runs measure the enabled design. Reset selects the v1 decoder. The host opts into ISA v2 through CONFIG_SERIAL. Set the elaboration parameter `ENABLE_PACKED_SERIAL=0` for a hardware comparison with the feature disabled.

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

Yosys 0.62 results for the engine core, with identical synthesis commands and the same program memory depth and width. ABC mapped every cell to the IHP CMOS5L typical Liberty at 1.20 V and 25 °C.

| Build | Register bits | Generic primitives | Mapped cells | Mapped cell area |
|---|---:|---:|---:|---:|
| Previous v1 core at `b6d17db` | 1,726 | 5,804 | 7,682 | 143,926.56 µm² |
| Trial source, feature disabled | 1,726 | 5,866 | 7,713 | 144,370.03 µm² |
| Trial source, feature included | 1,784 | 7,028 | 8,402 | 154,384.54 µm² |

Including packed serial adds 10,014.51 µm² (+6.94%) and 58 register bits versus the disabled trial. The comparison covers the core before physical implementation. The generic longest combinational path grew from 52 to 57 primitives. The project clock constraints, cell and wire delays, congestion and pad timing still need verification in the pinned physical flow.

Yosys also proved all 1,983 equivalence points between the previous v1 core and the trial core with the extension disabled. The proof applies the same synchronous abstraction of async reset to both cores and uses sequential induction. The SPI-pin test separately exercised immediate pin release on deselection.

## Reproduce

From the repository root in this Windows environment:

```powershell
python scripts/workflow.py test-model
python -m experiments.programmable_serial.run_rtl --verilator-root C:/msys64/ucrt64/share/verilator
python -m experiments.programmable_serial.run_rtl --verilator-root C:/msys64/ucrt64/share/verilator --legacy
$techmap = Join-Path (python -c "import pathlib, yowasp_yosys; print(pathlib.Path(yowasp_yosys.__file__).parent)") 'share/techmap.v'
$env:YOWASP_CACHE_DIR = Join-Path (Get-Location) 'runs/packed-yowasp-cache'
$liberty = 'C:/path/to/sg13cmos5l_stdcell_typ_1p20V_25C.lib'
python -m experiments.programmable_serial.run_synth --yosys yowasp-yosys --techmap $techmap --liberty $liberty
```

The saved run records include the source revision, input hashes, commands, versions, pass criteria, and exit status. Native Yosys can use its installed techmap file. The mapped run used `sg13cmos5l_stdcell_typ_1p20V_25C.lib` from the locally saved pinned PDK tree. Its SHA-256 is `6f3008e464f55d3813b9d1caecda3ac9d64fcc4fe850e2d36f329b57fcfc45f5`. The runner checks that every cell was mapped before reporting area.

Before freezing a demonstration bitstream, check the enabled trial's timing and fit in the pinned physical flow. Then keep one bitstream and load a fresh protocol image against an independent peer. USB and Ethernet timing profiles remain separate work.
