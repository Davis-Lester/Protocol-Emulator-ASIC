# KV260 job 2433 review

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Job 2433 on kv260-16 passes all 14 packet cases, with zero unexpected
mismatches/faults and exactly 32 expected checker-injection mismatches.
Board cycles match the local simulation. Runtime clock measurement is
20.019 MHz; reply latency is 1662 cycles from checksum-byte launch.

Source is 50dfc17d8d6f8657d02734846e12b7ad77eba13d. All 53 collected files,
the complete transported source manifest, both submitted binary hashes and
the routed implementation BIN versus submitted BIN were verified. This
association relies on the supplied headnode SHA256SUMS and scheduler log;
the scheduler log itself does not independently print binary hashes.

Vivado 2025.2.1 build 6403652 on ece-lnx-03, xck26-sfvc784-2LV-c,
KV260 SOM 1.4; build.sh packet / build.tcl packet, build exit 0.
Routed reports: setup +42.763 ns, hold +0.008 ns, pulse width +2.000 ns;
zero setup/hold/pulse failing endpoints and zero unconstrained internal
endpoints. Generated clock is 49.990 ns / 20.004 MHz. Routed DRC: 0 checks.
Full fixture/platform utilization: 2531 LUTs (2.16%), 1906 registers (0.81%),
no BRAM or DSP. These are FPGA fixture figures, not ASIC area measurements.

Timing qualification remains OPEN despite positive reported slack:
TIMING-2 identifies a primary clock on internal clocks/inst/clk_in1;
TIMING-4 says this downstream primary clock overrides upstream clk_pl_0
insertion delay/waveform. Resolve clock-wizard/PS constraint generation and
rerun routed timing/methodology before claiming clean timing signoff.
LUTAR-1 also flags the engine reset LUT driving asynchronous reset; CLKC-56
advises an MMCM LOC for the globally buffered source. Neither is silently
waived. This review records a functional hardware pass with constraint and
reset methodology follow-up, not an unconditional physical qualification.

Raw archive, scheduler log, supplied checksum file and reviewed-results.json
remain under ignored runs/kv260-packet/hardware-checkpoint-2433 in the primary
checkout. AI contribution: Codex checked archive/source/binary integrity,
parsed functional/timing/DRC/utilization evidence and wrote this review.
No RTL, FPGA constraints, board run, GDS or remote publication changed.

Binary SHA256:

- protocol_demo: `da926357b9f1d71ba965515e5ede063f321faa181fe624b8a7614768c746b30b`
- protocol_demo.bin: `b8d401d06f3481e6a7efdaf607b482e5532b0aeb7b5c1fd11a5333cebbf50191`
