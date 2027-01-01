# KV260 F4 single-bitstream demonstration

[Documentation](../README.md) · [Verification results](../COMPETITION.md)

> **Takeaway:** Job 2443 matched all 228 expected events on a single FPGA bitstream.
> The host changed protocols and restored SENT without resetting the chip.

This test replays the [four program loads](PROTOCOL_SWAP.md) from an
ARM executable. The fixture has no protocol program ROM. The driver
uploads 31,075 peer tokens to FPGA memory while the engine is held in
reset. One start releases the engine after the six initial reset clocks.
The fixture clocks the host SPI pins and UART peer, loops P4 back to P5,
and captures changes in running state, OE and driven values. The engine
remains selected and out of reset through all four loads. The operator
uses a fresh job for each demonstration.

The executable checks F4, the measured 19.6 to 20.4 MHz clock range, the
upload count, 14,304 MISO bits including capabilities FF, faults, elapsed
clocks and all 228 captured state transitions. It deliberately mutates
one captured state per phase to exercise its comparator. The saved gate
trace supplies pin expectations. Running transitions follow START, STOP
and the NEC model HALT. Internal memory, queue retirement and loopback
data were inspected in simulation. This FPGA fixture observes public
signals only. The sample clock scales the original 50 MHz intervals by
about 2.5. This is an internal digital demonstration, without a physical
UART peer or IR carrier.

## Reproduce the fixture

Use the output directory from the [functional gate replay](PROTOCOL_SWAP.md#functional-gate-level-replay) in place of GATE_RUN. The preparation command needs Python with assertions enabled and the Windows UCRT64 Verilator setup.

~~~sh
python -m fpga.swap.prepare GATE_RUN
~~~

The source bundle contains the F4 wrapper, generated images and checker. Keep its manifest with the build. A different FPGA build needs its own timing and provenance review.

## Job 2443 review

The job log records
one firmware programming event, F4 at 20.003 MHz, capabilities FF,
64/29/47/64 words, 3,980,576 clocks, 14,304 SPI samples, 228 transitions,
first_error=0 and four rejected comparator mutations. The matched trace
covers the two initial SENT frames, NEC envelope, malformed packet
silence, six-byte valid UART reply, FB on MOSI with eight overlapping
sample edges and three final SENT frames. This is internal peer evidence.
The board does not independently expose the queued receive register.

<details><summary>SHA-256 provenance and archive hashes</summary>

| Evidence | SHA-256 |
|---|---|
| Collected archive | 4df541d855326fef20295231093a03694a49926a76445c970efddbdca3e8daa3 |
| F4 source archive | 960b9fbfa057c2d5ae1d009d3d15d7e6ea39629469c8e3aa84763fcd30be72f2 |
| protocol_demo | 7b6797f98da10ca607fb62b32cf1e89a25d738994b5a16be8dbffce4c0cf6a94 |
| protocol_demo.bin | beaf612d505be2c8cf2f156855cf5a8b8b67975b1400c9f2439a21aef76eef96 |

All 88 collection entries passed checksum verification.
The build and submit manifests and the submission hashes match the
AArch64 executable and firmware. The implementation output design_1_wrapper.bin
is byte-identical to protocol_demo.bin. Regeneration at fixture 772d59b
using the qualified gate trace reproduced all 24 source archive members.
The archived manifest, wrapper, header, cases, XDC and SOURCE_REVISION
match that bundle. SOURCE_REVISION identifies the pre-fixture baseline
0d47d21b24b805cc5ba14fdbbcfeb9e4c952407c. This establishes consistency
with the submitted files via the scheduler log and hashes. No independent
readback of programmed FPGA configuration was performed.

</details>

The ECE packet build exited 0 with Vivado 2025.2.1 and GCC 13.4.0.
Both physical placement and clock ancestry guards passed. The routed
clock period was 49.990 ns. Both timing summaries agree on setup
+37.091 ns and hold +0.023 ns across 9,093 endpoints. The narrowest
hold path is inside AXI interconnect. Pulse-width slack was +2.000 ns.
No failing endpoints, negative slack totals or unconstrained internal
endpoints. Full wrapper usage was 4,189 LUTs (3.58%), 2,774 registers
(1.18%), 15 block RAM tiles (10.42%), one MMCM and zero DSPs.

The 43 logs, journals and reports contained no critical warnings or
errors. Routed DRC and methodology reported zero checks found.
Noncritical WARNING::74 flagged the device name before write_bitstream.
Vivado selected kv260_som 1.4 and xck26-sfvc784-2LV-c, completed
write_bitstream and the scheduler ran the matching firmware. The warning
remains unresolved. Power 33-332 limits confidence in estimated power.
No power or external line-rate claim is made. Local review records are
runs/review2443.py and runs/review2443.log.
