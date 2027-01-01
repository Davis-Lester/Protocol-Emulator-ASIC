# Queued release candidate

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

The queue lets a loaded program start SPI work while the engine services UART.
The 45-word program replies over UART. After a controlled STOP, a 47-word
program also forwards the validated byte over SPI. Both reject bad CRCs.

## Historical build selection

The separate queue workflow has since been retired. The current design uses the [official GDS workflow](../../.github/workflows/gds.yaml).

| Event | Result |
| --- | --- |
| Push to queue-integration | Input comparison, software, RTL and docs checks. No layout. |
| Push to main after integration or to queued-gds | Queued GDS using scripts/queued/variant_top.v with ENABLE_QUEUED_TRANSFER=1 |
| Manual dispatch of gds.yaml | Original queue-off build and viewer |

The reusable top retains its off default. See the [build recipe](QUEUED_CLEAN_BUILD.md).
The custom workflow emits queued-submission. It does not automatically
publish a viewer or select a Tiny Tapeout submission. Confirm shuttle
acceptance of this format and the selected GDS identity before submission.
The earlier qualified engine-only fallback is 4ef8613.

## Evidence

[Run 51458209817, attempt 1](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/51458209817)
qualified source 98a7b6999c2cb5b423e0ac35bd06f6a8bf1c7d44. The
[manifest](../QUEUED_RELEASE.json) records all 28 archive hashes, exact physical
inputs and output identities. The raw stream is preserved externally.
Only GDS date fields are excluded from the normalized hash.

- 8x4 IHP CMOS5L at 20 ns. Worst setup +0.750632 ns and hold +0.190940 ns.
  Zero setup and hold TNS, router and Magic DRC errors, LVS errors,
  final antenna or fanout violations. All ten prechecks passed.
- All 25 functional GL shards passed on the same netlist. Shard 7 also
  checked STOP/reload without chip reset, eight SPI sampling edges during
  UART transmission, and corrupted UART, SPI and reset traces. No SDF.
- KV260 job 2438 on kv260-01 used the v2 source bundle and Vivado 2025.2.1.
  Archive and both binary hashes matched the transferred manifests. At
  20.022 MHz measured, the monitor returned 02 with zero rises, then 06
  with eight rises. Both matched expected pins and the injected errors
  were detected. This is internal loopback with one-byte packets and a
  stopped reload interval. FPGA RX state was not read independently.
- The FPGA wrapper including monitors used 3,809 LUTs and 2,649 registers,
  no block RAM or DSPs. Routed setup +38.139 ns, hold +0.018 ns. Recheck
  the small hold margin after changes. No unconstrained internal endpoints
  or critical warnings. Ordinary device-name warning 74 remains unresolved.
  Bitstream generation and programming succeeded.

To compare staging without running EDA, use the pinned tt-support-tools
checkout at a329b99ef7e38e8c7953c06e2a02fb94bf67dbdd and run
`python scripts/queued/check_release.py runs/tt-tools`. Any mismatch
requires investigation. Verify the new main run separately after merge.
