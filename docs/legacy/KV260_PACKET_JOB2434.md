# KV260 job 2434 reviewed

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Job 2434 on kv260-17 passes all 14 cases; every case count, mismatch, fault,
latency and elapsed-cycle field matches the local simulation. Runtime clock
measurement is 20.019 MHz. Checker injection detects exactly 32 errors;
other cases have none. Firmware programming and UIO discovery succeed.

Source 61a914a92cd748ab9831c86264cc3192d2dc745f and its transported manifest
were verified against Git, accounting for Windows text checkout line endings.
All collected files verify against collection.json. Both supplied headnode
binary hashes match the archive and its SHA256SUMS; the submitted BIN equals
the routed implementation BIN. Job association relies on the supplied
headnode checksum file and scheduler log, which does not itself print hashes.

Vivado 2025.2.1 build 6403652, ece-lnx-03, xck26-sfvc784-2LV-c;
build.sh packet / build.tcl packet, exit 0. Routed setup +41.980 ns,
hold +0.003 ns, pulse width +2.000 ns; zero failing endpoints/TNS and
zero unconstrained internal endpoints or no-clock pins. Routed DRC finds
zero checks. The ancestry guard passes clk_pl_0 -> clk_out1_design_1_clocks_0;
output period 49.990 ns / 20.004 MHz. Fresh methodology report has no
TIMING-2/TIMING-4: the duplicate primary-clock repair is verified.

This passes the clock-definition repair and reported timing acceptance.
It is not a warning-free methodology result: LUTAR-1 reset LUT glitch risk
and CLKC-56 MMCM LOC advisory remain unwaived, separate follow-up items.
The positive hold margin is only 3 ps in this routed report. Do not infer
external UART electrical tolerance or ASIC timing from this internal fixture.

Raw evidence and reviewed-results.json remain in the primary checkout's
ignored runs/kv260-packet/hardware-checkpoint-2434 directory. Job 2433 is
preserved separately. AI contribution: Codex reviewed archive/source/binary
integrity, functional output and routed reports and documented this result.
No RTL, constraints, GDS, board execution or publication changed in review.

Archive SHA256: `59a8dcf27ffc07c2d3dcc71b73032049497386386964b1bf287032f699dcffb0`

- protocol_demo: `da926357b9f1d71ba965515e5ede063f321faa181fe624b8a7614768c746b30b`
- protocol_demo.bin: `4cb3d520da9b56621931d44e32d3fa2febe9386abc4a1bb383c72b3f4f85b2c9`
