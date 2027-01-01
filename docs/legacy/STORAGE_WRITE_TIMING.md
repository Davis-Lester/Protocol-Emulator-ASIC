# Storage-write timing and slew repair candidate

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Isolated branch: codex/storage-write-timing, from a3b1420.
Implementation: 6b278f3. Local Codex owns RTL/setup/verification and review;
the user owns push/run, with server physical EDA ownership unchanged.
The task advances physical feasibility of the programmable packet engine.
KV260 remains on hold. No physical closure is claimed by this preparation.

## Evidence and repair

The second uploaded GDS archive has slow setup slack -1.808671 ns. Its worst
path launches at engine.pc[1] and ends at byte_storage[4][5]; the next worst
paths also end in payload storage. Five slow-corner slew violations share
one net (_11709_), driven by _59168_/Y (NOR4) and feeding four gates. Worst
slew is 3.018712 ns against a 2.507400 ns limit. Fast/typical setup and all
hold corners passed in that failed run. Archive identity is recorded in
STORAGE_WRITE_TIMING_RESULTS.json.

Previously, writing a payload byte required execute, whose general priority
fault result combines checks for many instruction families. B_STORE now
uses its canonical E4005A encoding and only its own admission conditions:
reset released, running, no accepted STOP, serial/byte support active, PC in
range, and byte_valid below both byte_length and sixteen. Other fault
conditions cannot apply to that canonical instruction. This removes the
general fault-result dependency from the storage-write cone. Sixteen local
eight-bit bank write enables replace the indexed write process. Capacity,
write address/data, lack of bulk reset, read behavior and cycle timing remain
unchanged. No opcode, program, state register or pipeline stage was added.
The existing fault reporting and controller execution logic are untouched.

The shared control-net slew may still be sensitive to placement/optimization.
The physical flow now requests additional pre-detail-route headroom:

| Setting | Previous | Candidate |
| --- | ---: | ---: |
| Maximum repair wire length (um) | 400 | 200 |
| Repair slew margin (percent) | 20 | 40 |
| Setup repair slack reserve (ns) | 0.5 | 2.5 |

The failed run log confirms the existing settings were consumed by
repair_design (-max_wire_length 400 -slew_margin 20); the candidate changes
the same established configuration keys. Clock period remains 20 ns, the
allocation remains 8x4, and all-corner slew/signoff checks and hold margins
remain enabled. No SDC, false path, multicycle exception or real cell limit
was relaxed. Stricter repair can add cells and alter hold/congestion, so
those results must be reviewed alongside setup in the next official run.
These are requested repair targets, not evidence that slew is already clean.

## Verified behavior and proof scope

The exact final RTL passed 3,767,611 primary model-comparison edges plus
346,354 host-burst edges (4,113,965 total), including the frozen disabled-core
baseline comparison and deliberate mismatch negative control. Vector reuse
was accepted only after generator/model dependency hashes matched.

The full Questa pin regression passes all legacy protocols, 383 reply bytes
from the 59-word CRC16 program and 1055 from the 45-word program, including
32 continuous maximum-length packets. Compile/simulation summaries report
zero errors/warnings. The ISA, model, programs and public cycle behavior
remain unchanged.

A reproducible Yosys 0.33 SAT proof independently establishes equivalence of
the old and new B_STORE write admission predicates. The proof harness
replaces instruction fetch with an arbitrary 24-bit input and treats shared
register outputs as arbitrary cut points. It checks serial feature enabled
and disabled, including arbitrary runtime selection and malformed encodings.
Ignored cells are restricted to sequential types; no combinational cell may
be ignored. Both cases report SAT proof SUCCESS. This proves admission
logic equivalence for arbitrary state, not full sequential core equivalence.
Bank indexing selects exactly the same old array element with the same data.
The behavioral model/pin regressions check execution over time.

ASIC-top Verilator 5.026 lint passes latch and multiple-driver error checks.
One inherited rmii_active SYNCASYNCNET notice remains; no waiver was added.
Infrastructure/diff checks pass separately from RTL verification. An initial
proof harness attempted to display optimized-away diagnostic nets; it was
corrected before accepting either proof. No design change was required for
that harness issue.

Full results and input/log hashes are in STORAGE_WRITE_TIMING_RESULTS.json;
full raw output remains ignored in runs/autonomous-tx-rtl-2pr_vx2u,
runs/questa-engine-8nepg8fq and runs/store-admission-proof-92c1e356.

Reproduce with the configured local simulation tools:

```powershell
python -B -m experiments.autonomous_tx.run_rtl
python -B scripts/questa_engine.py --bin C:/intelFPGA/23.1std/questa_fse/win64
python -B scripts/workflow.py check
```

From a Linux tool environment, reproduce the admission proof with native
Yosys (use --git to select Windows Git for Windows-created worktrees):

```sh
python3 -B -m experiments.autonomous_tx.prove_store_admission --yosys /path/to/yosys
```

Exact native command lines, source identities and versions are captured in
the reviewed JSON. Extracted Ubuntu tools require their library directory
in LD_LIBRARY_PATH, as in the preceding synthesis studies.

## Push and review

All 31 inherited fresh-netlist GL shards remain, including legacy CRC16,
autonomous CRC16, continuous packet reception and host FIFO pressure.
The GDS push workflow includes this branch. The physical-input identity
guard rejects the old netlist because RTL and repair configuration changed.
FPGA sources, source manifests and production SDC files are unchanged.

```powershell
git -C "C:\Users\Lester\.codex\worktrees\storage-write-timing\protocol-emulator-asic" push https://github.com/Davis-Lester/Protocol-Emulator-ASIC.git codex/storage-write-timing
```

Review actual resolved repair commands, placed/routed area, utilization,
congestion, all-corner setup/hold, zero slew/fanout/capacitance violations,
DRC/LVS/antenna checks, precheck and all GL shards. The next routed run must
establish whether the shorter write cone and stricter repair targets close
timing. No measured routed improvement, GDS pass or board qualification is
inferred from these local checks. No push, GDS, Vivado or KV260 run was
launched; no merge occurred. AI assistance analyzed the reports, implemented
the repair, proved/tested behavior and prepared this isolated handoff.
