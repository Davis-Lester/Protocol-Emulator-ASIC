# Byte/CRC16 ISA RTL implementation and verification

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Local Codex owns isolated local/byte-packet-rtl from model 149241f. The user
authorized RTL and behavioral verification; GDS and KV260 remain on hold.
This implements the frozen [byte ISA contract](BYTE_PACKET_ISA.md), preserving
the 59-word /177-byte image and its shared UART routine. No synthesis,
physical timing/area/power, FPGA or KV260 result is claimed.

## Selection, capabilities and tooling

ENABLE_BYTE_OPS defaults to 0 on both protocol_core and Tiny Tapeout top.
The top appends this parameter after existing parameters to preserve positional
compatibility. Set it to 1 in a test build along with packed, timed RX,
autonomous RX and packet operations. SERIAL_CAPS feature bit 3 advertises
byte operations only when all those build dependencies are present. Fully
enabled features are 0F; ordinary packet builds remain 07. Runtime v2 must
still be selected with CONFIG_SERIAL, or the words fault as illegal.

The public assembler/disassembler now support the new mnemonics with --isa 2.
The encoded model's private encoder remains independent, and the tools test
compares all operand decoding plus the exact 59-word image. The host loader
requires feature mask 0F before any STOP/CLEAR/load operation for a byte image.
Reserved images are rejected before transport. Older v1 and packet programs
retain their encodings and loading sequence. Loading still leaves the engine
stopped; configure receiver ownership/profile and START as documented before.

Reproduce the exact image:

```powershell
python -m tools.assembler experiments/variable_packet/crc16_reply.asm --isa 2 -o runs/crc16.hex
```

The prototype remains isolated and default off, with no remote publication.
The original model contract's software-only/no-public-tool wording describes
its earlier milestone; this document supersedes that implementation status.

## RTL behavior

The E/op/arg/5A decoder checks every reserved argument bit/value before
execution. Bounded 16-byte storage has a single synchronous write port and
no reset on the memory array. Reset/STOP/START/CLEAR invalidate metadata;
CONFIG_SERIAL also clears byte state while stopped. Valid-count guards
prevent reading uninitialized/stale storage and out-of-bounds writes.

The 16-bit CRC register updates one bit per clock for exactly eight clocks;
PC holds for the first seven edges. Timed RX continues during CRC execution.
STOP/reset/fault suppress the instruction and invalidate byte state. These
operations preserve the independent bit-loop counter and existing parity.
CRC uses polynomial 1021, non-reflected, seed 0000 or FFFF as specified.

Single-level CALL checks both target and PC+1 before storing a six-bit return
address. Nested calls, invalid returns, buffer bounds and count underflow
use the specified faults. PC+1=64 faults instead of wrapping. RX_DISCARD
retains receiver-only semantics and preserves byte/CRC/return metadata.
Fault handling invalidates metadata and releases pins. Fault reason bytes
90..94 appear in the existing STATUS fault byte, consistent with the model's
PROGRAM_TRAP reason. No new host command or RAM readback interface is added.

## Verification evidence

Verilator 5.026, GCC 14.2.0, Python 3.12.7; behavioral simulation, no PDK.
Every run stores source commit/dirty status, input hashes, commands, tool
versions, exits and parsed acceptance under ignored runs/. Reviewed concise
results are [BYTE_PACKET_RTL_RESULTS.json](results/BYTE_PACKET_RTL_RESULTS.json).

| Check | Result |
| --- | --- |
| New model/RTL full sweep | PASS, 3,156,610 compared edges, runs/byte-rtl-cwjwv35q |
| Final directed supplement | PASS, 116,986 compared edges, runs/byte-rtl-pl44ru68 |
| New top-level SPI/UART | PASS in both runs, 59 real SPI writes and 383 checked reply bytes |
| Default-disabled versus pinned 149241f core | PASS on every full/supplement edge; bounded replay, not formal proof |
| Existing packet model/RTL suite | PASS, 2,321,345 edges, runs/packet-rtl-vzu579yk |
| Existing packet SPI/UART suite | PASS, six checked bytes, recovery and deselection |
| Deliberately corrupted expected reset output | Rejected in all runners; negative controls pass |
| Python software tests | 116 pass, including five new tools/loader tests |
| Structure check | PASS; not design verification |

The full comparison checks pins, enables, running/fault/PC, RX/TX, parity,
receiver flags, timeout, every new count/cursor/CRC-progress/return-valid
field, the live return address and every valid payload slot after each edge.
Only host commands and input pins stimulate RTL; no force/deposit initializes
its state. A separate same-stimulus core with the extension disabled is
compared against exact pre-extension RTL recovered from Git 149241f.

The UART source/oracle checks all lengths 0..16, zero/FF/A5 maximum payloads,
repeated requests, both bad CRC bytes, unsupported command/length, every
representative truncation and bad-stop position, and clean recovery.
Direct tests cover all 4096 operation/argument combinations, both CRC seeds
over all 256 feed literals, feed sources, full buffer/empty read, counter
underflow, nested/invalid calls, valid return PC 63, forbidden return PC 64,
v1 rejection and STOP/reset on all CRC phases. Completion of a real UART byte
and FIFO overrun are aligned inside CRC_STEP; STOP coincident with completion
suppresses both updates. CRC is also tested with disabled/unowned receiver.

The independent top-level test uses only real SPI/UART and enable/reset pins
for control, including retained-program restart and active deselection. It
checks capabilities before and after v2 selection, all 59 program writes,
variable replies, bad integrity, framing, timeout, STOP, reset and rearming.

Full-run core input hash matches the final core. The supplement adds boundary
tests and preserves existing top parameter order, then reruns the complete
pin test. Public tool support was added afterward without changing RTL;
the public encoder matches the independent image and all 116 software tests
pass. Source snapshots/hashes identify these stages; no unexecuted final
source is represented as a new physical qualification.

## Reproduction and limits

```powershell
python -m experiments.variable_packet.run_rtl
python -m experiments.serial_rx.run_packet_rtl
python -m unittest discover -s verification -p test_*.py
python scripts/workflow.py check
```

--directed-only runs the shorter primitive supplement and still executes the
complete independent SPI/UART program test. Native tool defaults match the
established Windows Verilator/GCC installation; paths/compiler can be supplied.
Unused RTL modules emit timescale warnings, and a testbench byte assignment
has an intentional width truncation; no tool error was accepted as success.

The receiver FIFO is still two bytes and transmit blocks execution. Successful
stop-and-wait behavior is not a lossless streaming claim. The inherited model
and sampled waveform tests do not establish analog clock tolerance or pad
behavior. The 175-state-bit contract is not a physical cost estimate. Public
tool support does not enable the feature in ordinary hardware builds.

AI contribution: Codex implemented the default-disabled RTL, capability bit,
public tool integration, directed/model comparisons, independent pin test,
negative controls and this review. No GDS, synthesis, KV260, merge or push.

## Correctness review of 60e9331

The complete committed vector set reproduced 3,165,648 matching model/RTL
edges in `runs/byte-rtl-ljt25e4m`. This includes the directed cases that
were added after the earlier full sweep. The disabled core also matched
149241f on the same trace.

Review found that Python optimization could silently remove the runner's
acceptance assertions. The runner now rejects that mode before generating
vectors (verified exit 1 with `python -O`). The SPI test now loads the public
assembler output, checks it against the reference encoder and requires the
383-byte completion marker. With these changes, `runs/byte-rtl-dg9u_w23`
passed 116,986 directed edges, rejected the injected mismatch at row zero
and checked all 383 UART reply bytes across lengths 0 through 16 and recovery
cases. Both encoders reproduced the documented 177-byte image. All 116
software tests passed. The isolated RTL sources are identical to 60e9331.
