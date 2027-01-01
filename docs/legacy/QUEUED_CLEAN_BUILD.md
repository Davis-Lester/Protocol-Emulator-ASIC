# Rebuilding the queued 50 MHz design

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

The opt-in recipe targets the measured 8Ã—4 CMOS5L layout. Run the following
PowerShell commands from a clean repository checkout. Use fresh output
directories. The scripts never need an older layout, reference checkout or
saved database. The checkout needs Git, Python 3.12, Docker Desktop with
two Linux CPUs and at least 6 GiB available, and the installed Questa
simulator for gate verification. The baseline and timing edits depend on
the exact tool image, source and PDK. Changing the placement seed, CPU
count, cell library or source can invalidate named cell edits.

The existing read-only Docker volume `asic-cmos5l-e73adb4` must contain
the Ciel IHP PDK in
`/ciel/ihp-sg13/versions/e73adb4045731ddec21634146d536380057f6a26/ihp-sg13cmos5l`.
Provision this separately. No PDK or simulator license is bundled.
The setup script clones Tiny Tapeout support tools at
`a329b99ef7e38e8c7953c06e2a02fb94bf67dbdd` and installs their precheck
requirements into an ignored directory. Setup uses the network. The
physical and precheck containers run offline with the LibreLane image
pinned in `scripts/queued/build.py`.

```powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$tools = 'runs/tt-tools'
$out = 'runs/queued-release'
python scripts/queued/setup_precheck.py $tools
python scripts/queued/build.py $out "$tools/tech/ihp-sg13cmos5l/def/tt_block_8x4_pgvdd.def"
python scripts/queued/route.py $out
python scripts/queued/signoff.py $out
python scripts/queued/gates.py $out C:/intelFPGA/23.1std/questa_fse/win64
python scripts/queued/precheck.py $out $tools
```

The build stages a queue-enabled wrapper, the proved zero-extension cast
and the shared constraints. The 200 Âµm repair checkpoint must match the
reference netlist. OpenROAD moves and resizes wire15632, updates the NOR
with named-pin checking and incremental global routing, then reloads for
slow-corner upsizing with a 5 ns optimization margin. The clock stays at
20 ns. After legalization and full global routing, both DEF and netlist
must match the previously proved design before detailed routing starts.
A mismatch requires renewed engineering review. Never replace the hashes
just to continue a changed design.

The layout continuation ends after writing the LEF. Check `physical.json`
for extracted three-corner slack, TNS and output identities. The stream
comparison excludes only BGNLIB/BGNSTR date fields. See
[the physical report](QUEUED_PHYSICAL_VERIFICATION.md) for the matching
cell-level LVS, Magic and KLayout evidence. The signoff command
calls verify.py, continues from the LEF state at Magic.DRC and requires
zero Magic errors and illegal overlaps, zero Netgen mismatch counts and
a unique circuit match. It stages the checked files in submission/.
Use verify.py alone to inspect an existing layout without rerunning signoff.

The gate runner executes 25 serial functional Questa shards, then the
same-instance STOP/reload demonstration. It records subprocess results in
`gates.json` and links each simulator directory through its captured output.
The gate options select the 0x3f feature byte and unchanged encoded 45/47
images. Only the mapped probes differ from the RTL regression. PC 29 marks
validated entry, and the forwarding program's transition from 43 to 44
marks completion. This observer depends on the pinned image and net names.
The RTL test retains the internal drain and timed RX assertions optimized
out of the netlist. Functional simulation uses no SDF. STA checks delays.

The official precheck script runs locally on GDS, LEF, Verilog and info.yaml.
The launcher specifies the top cell, batch mode, deep processing and two
threads for the CMOS5L KLayout deck. It preserves the rule selection.
See `precheck-explicit/results.xml` for all ten required checks.

## Isolated GitHub run

A push to `main` or `queued-gds` selects `.github/workflows/queued-gds.yaml`.
The ordinary GDS push workflow excludes both branches and `queue-integration`.
Its manual dispatch
still builds the default design. Do not dispatch it to validate the queue.
No change to the production feature defaults or viewer deployment is needed.

The isolated workflow uses the official Tiny Tapeout Ciel installer and
8×4 DEF, mounts the pinned PDK read-only via QUEUED_PDK_ROOT and sets
OPENROAD_THREADS=2 to match the clean run. The layout job runs the recipe
through Magic DRC and Netgen LVS, then checks three-corner fanout. Review
`queued-physical-reports` for the source manifest, tool commands, logs,
timing reports and metrics. Hash mismatches are hard failures.

Precheck and all 25 functional Icarus shards consume `queued-submission`
from that run. Each verifies the GDS, LEF, functional netlist and info.yaml.
Shard 7 additionally runs the same-instance pin and lifecycle regression
using Icarus 13 with the same oracles and negative controls as Questa.

```bash
python3 scripts/questa_reprogram.py --icarus --queued-gl runs/ci/submission/*.v \
  --models "$QUEUED_PDK_ROOT/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/verilog"
```

Require green layout, all ten prechecks, every GL shard including the
STOP/reload report, and the separate RTL and software jobs before integration.
This engineering workflow does not publish to Tiny Tapeout or replace its
official submission flow. Functional GL uses no delay annotation.
