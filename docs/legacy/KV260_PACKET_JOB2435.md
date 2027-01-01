# KV260 job 2435 reviewed, 2026-12-15

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

PASS: user-executed job 2435 on kv260-18, source b076d025fe505bf6681c051ac40121b55195ee53.
All 14 hardware cases exactly match local simulation, including 1662-clock
reply latency and 32 expected injected mismatches, with no unexpected faults.
Runtime clock measurement is 20.012 MHz.

The source manifest matches Git (accounting for Windows text line endings).
All collected payload hashes verify. Both supplied headnode binary hashes
match the archive; submitted BIN equals the routed implementation BIN.
Job association relies on the supplied scheduler log and headnode SHA256SUMS;
the job log does not independently print hashes. Detailed hashes and archive
identity are recorded below and in ignored reviewed-results.json.

Vivado 2025.2.1 build 6403652 on ece-lnx-03, xck26-sfvc784-2LV-c;
build.sh packet / build.tcl packet, build exit 0. Routed setup +40.472 ns,
hold +0.014 ns, pulse-width +2.000 ns. Zero failing endpoints/TNS,
zero unconstrained internal endpoints and no-clock pins. Routed DRC: zero
checks. Generated clock 49.990 ns / 20.004 MHz; ancestry guard passes.

Fresh fully routed methodology report: Checks found: 0. LUTAR-1 and CLKC-56
are gone, as are TIMING-2/TIMING-4. Thus the FPGA reset and MMCM follow-up
passes the recorded timing/methodology acceptance. The small positive hold
margin is a report result, not an external timing-tolerance claim. This
is internal FPGA fixture evidence, not new ASIC GDS or electrical validation.

Raw files remain under the primary checkout's ignored
runs/kv260-packet/hardware-checkpoint-2435/. Prior jobs remain preserved.
AI contribution: Codex verified provenance, parsed reports and functional
results and updated the review/handoff; no new build or publication occurred.

Archive SHA256: `1a04587124479a1fa4a300545187fdc17fb8780da4d44a36c6499b159c03cb42`

- protocol_demo: `da926357b9f1d71ba965515e5ede063f321faa181fe624b8a7614768c746b30b`
- protocol_demo.bin: `7dfeedc4c9641e8e6931ee60634bea6fdf9eb076b7da0f8f104183c5f6f2c865`
