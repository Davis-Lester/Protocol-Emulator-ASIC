The programmable engine can now receive variable-length UART packets, check
CRC-16, reply from a 59-word program, and recover from malformed traffic.
This integrates private byte storage/counting operations and a shared
serializer with the host tools, independent model and RTL regressions.

FPGA integration includes the CRC16 fixture/host program, clock/reset/MMCM
constraint fixes and job 2437 evidence. ASIC integration includes pad-cell
mapping exclusions, post-route timing repair and reset-latched mode timing.
The GL regression is partitioned into 23 jobs with artifact identity guards.
The default full regression remains available.

Validation and provenance:
- Main reviewed at 8d90127921b7de55e5b1e1c56259a58d054794bf. PR #12 is merged;
  the fixed-packet baseline is already present. This PR adds the subsequent
  byte/CRC extension and qualified FPGA/ASIC changes.
- Production src/ and info.yaml match the physical source 6800afc exactly.
  GDS run 49908870651 passed GDS, precheck and fanout. GL run 50156142269
  passed all 23 Icarus/cocotb shards, retaining 383 CRC reply bytes and
  10,745 USB trace words. Longest GL job: 37 minutes 59 seconds.
- FPGA files match reviewed job 2437 source branch 874e450. Job 2437 passed
  all 14 measurement rows, binary identity and timing/warning review.
- Integration checks and exact evidence identities are recorded in
  BYTE_CRC_INTEGRATION.md and BYTE_CRC_INTEGRATION_RESULTS.json.

The integration branch reuses the verified netlist on push. Physical source
changes fail the reuse guard. The official Tiny Tapeout CMOS5L /8x4 flow
remains authoritative for future physical builds. FPGA board evidence and
ASIC routed evidence retain separate identities. No new GDS or board run,
external cable interoperability claim, or merge is included in preparation.
AI assistance prepared the models, implementation, verification and review,
as documented in the handoff and supporting reports.
