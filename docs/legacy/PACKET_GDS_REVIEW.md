# Packet physical and CI review, 2026-12-14

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Qualified source: f3e9a22f69b45016048b83b0d53966a600c54efa.
[GDS workflow](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/49224876027)
and [RTL workflow](https://github.com/Davis-Lester/Protocol-Emulator-ASIC/actions/runs/49224876029)
report success for this exact commit. Infrastructure/software run 49224876005
and docs run 49224875999 also succeed. GDS, fanout, precheck, gate-level and
viewer jobs all report success through GitHub Actions job metadata.

The authenticated raw logs independently confirm PACKET REPLY PIN CHECKS
PASSED and ENGINE PIN CHECKS PASSED in both RTL job 151434778742 and gate-level
job 151482345521. RTL also prints FIFO EDGE CHECKS PASSED. This closes the
packet-specific marker gap in the original archive review. The checkout SHA
in both logs is f3e9a22. No sign-in credentials or temporary signed log URLs
are retained in this report.

All four user-supplied ZIPs pass CRC checks. Archived RTL matches the candidate
after newline normalization. Netgen reports a unique circuit match, flow.log
ends with Flow complete and error.log is empty. Final routing/Magic DRC,
antenna, LVS and slew/fanout/capacitance violation counts are zero. All ten
prechecks pass and all three KLayout DRC XMLs have zero items. Gate XML reports
one passing test_engine_pins, with 192,478,553.054 ns simulated.

| Corner | Setup slack ns | Hold slack ns | Setup/hold TNS |
| --- | ---: | ---: | --- |
| Fast | +4.946941 | +0.189706 | 0 / 0 |
| Typical | +4.711552 | +0.422081 | 0 / 0 |
| Slow | +2.516622 | +0.165966 | 0 / 0 |

The resolved configuration and final SDC specify **20 ns / 50 MHz**, not
50 ns. This corrects the earlier preparation handoff. Packet UART timing
uses 174 cycles per bit at an operating clock of 20 MHz; it must be retimed
if operated at 50 MHz. Passing 50 MHz STA does not change the program timing.

The physical PDK is ihp-sg13cmos5l revision
e73adb4045731ddec21634146d536380057f6a26, different from the 89d42ee6
library used by local comparative synthesis. Cross-run physical differences
cannot be attributed solely to packet operations. Whole-design final standard
cell area is 786,860 µm², utilization 65.1281%, die about 1.22526 mm².
XOR/EQY were skipped; KLayout DRC is established by the separate precheck.

This review establishes routed and functional gate-level evidence, not
external protocol interoperability or clock-offset qualification. KV260 and
FPGA execution remain on hold. No merge is authorized or performed by this
review. The results checkpoint changes documentation only; RTL and test
sources remain byte-identical to the qualified source.

Raw artifacts remain in the primary checkout's ignored runs/packet-gds-review.
Archive hashes and parsed metrics were retained in the chat review output.
AI contribution: Codex inspected physical artifacts, exact-commit CI metadata,
authenticated RTL/GL log markers and integration scope, then updated this handoff.
