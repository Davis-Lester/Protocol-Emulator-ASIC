Repository reproduction commands (Python only; private ISA trials):

```powershell
python -m experiments.serial_rx.packet_assessment --out runs/packet-reviewed
python -m experiments.serial_rx.packet_variants --out runs/packet-reviewed
python -m experiments.serial_rx.packet_exchange --out runs/packet-reviewed
python -m experiments.serial_rx.packet_contract_checks --out runs/packet-reviewed
```

The self-contained report bundle provided in the chat includes a minimal
`reproduce/` snapshot and saved `results/`. In this checkout the commands
above generate the equivalent evidence under ignored `runs/packet-reviewed/`.
The separate baseline regression command is `python scripts/workflow.py test-model`.

# Programmable multi-byte command/reply assessment

Completed 2026-12-14. Software simulation only. Baseline:
`96e3aad30317081d4dee4a3b1d3f6d0d6b6effb8`, with 64 × 24-bit program words,
ISA v2 packed serial, GET_TIMED_RX, MOV_RX_TX, and the two-byte timed RX FIFO.

## Decision

The current ISA receives packets and chooses replies, but arbitrary byte
integrity checks need data-combining operations. Literal comparison tables
work for a small set of values and exhaust program memory quickly. Timed
receive errors also stop execution, so incomplete-packet recovery currently
needs the host.

A concrete model candidate handles a four-byte request, returns a checked
two-byte reply, and recovers from tested truncation and framing failures in
**35 words / 105 bytes**. It uses existing RX/TX shifters, two proposed byte
operations, and two proposed recovery operations. No extra byte accumulator
is needed for this packet format. This is the preferred bounded RTL trial.

An eight-bit accumulator is a useful alternative for longer streaming
checksums, but this experiment does not justify selecting it over shifter
reuse. Mapped area, power and timing costs are unmeasured. No GDS, synthesis,
RTL simulation, or KV260 job was run for this assessment.

## Packet and replies

| Request byte | Meaning |
| --- | --- |
| 0 | Sync marker A5 |
| 1 | Command 01 = ECHO; command 02 = IDENT |
| 2 | Arbitrary eight-bit payload |
| 3 | Integrity check = command XOR payload |

The main dispatch experiment returns one byte: ECHO returns the payload;
IDENT returns 5A. Both commands validate their check byte before replying.
An unknown command, wrong header, or wrong check normally produces no reply.

The separate experiment with multi-byte traffic in both directions uses ECHO:
`A5 01 payload (01 XOR payload)` → `payload (01 XOR payload)`.
The peer validates the two-byte reply using `reply[0] XOR reply[1] == 01`.
Both reply bytes vary with the request. Each implementation is exercised
with all 256 payload values; the unextended baseline covers 00 and FF.

UART uses separate P2/RX and P1/TX pins, 8N1, 174 clocks per bit at an assumed
20 MHz: 8.7 µs/bit and approximately 114,942.53 baud. Requests are fixed length;
there is no variable-length field. A receive wait inside a packet permits
3,000 unsuccessful checks, or 150 µs. A normal byte takes 1,740 clocks.

The SPI experiment uses mode 0 at nominal 1 MHz, P0/CS, P3/SCK, P1/MOSI,
P2/MISO. The engine is the controller. An independent modeled peripheral
supplies command, payload and XOR check during the first 24 clocks. The
engine supplies the selected reply during the next eight clocks. CS provides
the transaction boundary, so there is no A5 byte in this profile.

## ISA and program-size results

| Workload | Current ISA, payloads 00/FF | Accumulator candidate, all 256 values | Shifter-reuse candidate, all 256 values |
| --- | ---: | ---: | ---: |
| UART: two commands, one-byte reply | 40 words / 120 B | 32 words / 96 B | 31 words / 93 B |
| SPI: two commands, one-byte reply | 32 words / 96 B | 24 words / 72 B | 23 words / 69 B |
| UART: ECHO, checked two-byte reply | 37 words / 111 B | 33 words / 99 B | 33 words / 99 B |

Adding recovery to the shifter-reuse programs costs two program words:
33 words for the two-command dispatch experiment, or **35 words for the
checked two-byte ECHO reply**. Recovery requires additional instruction
semantics; it is not an improvement available merely by editing today's
program.

The generated literal-table UART implementation needs 1,044 words for one
command over all 256 values, or 2,072 words for two commands. Its 64-word
limit accommodates eleven values for one command or five values per command
for two. These are measured costs of this straightforward implementation,
not a proof that no clever current-ISA program can do better.

A second UART profile changes only the program's sync marker and command
constants to `5A / 11 / 22`. The accumulator model again accepts both commands
over all 256 payload values. The interpreter and hardware sources are unchanged.

### Missing data operations and alternatives

| Candidate | Semantics | Structural cost and benefit |
| --- | --- | --- |
| XOR_RX_IMM value | RX ← RX XOR eight-bit literal; TX unchanged | Eight XOR bit slices and immediate selection; reuses RX storage |
| BR_TX_RX target | Branch when TX == RX; preserve both | Eight-bit equality and branch selection; existing literal comparator may be reusable with an input mux |
| LOAD_ACC_RX | ACC ← RX | Alternative: add an eight-bit accumulator and input selection |
| XOR_ACC_RX | ACC ← ACC XOR RX | Alternative: eight XOR bit slices and accumulator write path |
| BR_ACC_RX target | Branch when ACC == RX | Alternative: compare and branch selection |

For ECHO, shifter reuse saves payload in TX, receives the check in RX, XORs
RX with the command literal, then compares RX with TX. A second XOR restores
the received check before the second reply byte. IDENT delays loading 5A
until the payload comparison succeeds. No new flags are required. Each
operation retires in one model clock; a taken branch validates its target.
The combined recovery model composes decoder classes and has an unused
accumulator field; the shifter-reuse instruction stream never accesses it.
Zero added data-register bits is the proposed architectural cost, not a
measured synthesized implementation.

The accumulator alternative preserves the original received check in RX
and supports a rolling XOR across multiple captured bytes. It adds eight
architectural state bits and three decoder cases. Shifter reuse adds zero
architectural data bits and two cases, with one or two additional clocks
after check capture in the tested workloads. Gate sharing, added mux delay,
fanout, reset cost, and mapped area require implementation and synthesis.

Neither candidate is a general ALU, CRC engine, variable-length packet
buffer, or arbitrary-payload storage solution. An eight-bit accumulator
alone cannot compute arbitrary CRC-8/CRC-16 protocols without additional
shift, feedback and polynomial operations.

### Recovery operations, assessed separately

`RX_OR failure_target` consumes a queued timed byte, or branches on receive
timeout, framing error or overrun. `RX_OR_IDLE` is an unbounded variant of
the same trial operation, selected by one encoding bit. A queued byte wins
on the final allowed timeout edge; sticky errors take priority over data.
Disabled or host-owned receive remains an illegal instruction fault.

`RX_DISCARD` explicitly clears queued bytes, a partial frame and sticky
receiver errors, retaining the profile, enable and engine ownership. It
requires enabled, engine-owned receive and faults otherwise. The
failure handler then returns to header seeking. The discard may lose
traffic, which is intentional after a damaged packet; it is not lossless
overflow recovery. STOP/reset take priority over consumption.

The model has an independent 16-bit recovery-timeout configuration, set to
3,000. A hardware design must either allocate that configuration storage or
explicitly reuse an existing configured timeout with documented coupling.
The execution timeout counter and PC branch path are reusable; no second
running timer or full-packet buffer is required by the proposed semantics.

Idle header seeking has **no timeout**. A directed boundary test verifies
that a new frame crossing an arbitrary idle-wait boundary is not discarded.
Applying the packet timeout to idle seeking had caused that failure during
development and was corrected before the passing runs.

All proposed encodings and syntax remain private to the experiment. The
public assembler and RTL are unchanged. Production integration needs
capability negotiation, loader rejection on older devices, reserved-field
validation and an explicit compatibility contract.

## Latency and buffering

| Measurement | Result at nominal 20 MHz |
| --- | --- |
| Current and accumulator, one-byte UART reply: check pop → TX start | 3 clocks / 150 ns |
| Current and accumulator: check FIFO enqueue → TX start | 4 clocks / 200 ns |
| Shifter reuse, one-byte reply: check pop → TX start | ECHO 4 clocks / 200 ns; IDENT 5 clocks / 250 ns |
| Shifter reuse: check enqueue → TX start | 5–6 clocks / 250–300 ns |
| SPI accumulator: check capture retirement → first reply SCK rising edge | 12 clocks / 600 ns |
| SPI shifter reuse: same interval | 13–14 clocks / 650–700 ns |
| SPI valid transaction, accumulator | 654–655 clocks / 32.70–32.75 µs |
| SPI valid transaction, shifter reuse | 653–655 clocks / 32.65–32.75 µs |

FIFO enqueue occurs at the center of the checksum's stop bit, before the
entire stop interval finishes. UART reply starts are therefore about
78–80 clocks **before** the request's full stop interval ends. This is a
full-duplex separate-pin result, not a single-wire turnaround guarantee.

The checked two-byte accumulator reply starts at 3 and 1,743 clocks after
check pop. The shifter-reuse version starts at 4 and 1,745 clocks. Complete
reply frames still consume approximately 87 µs each. These nanosecond
dispatch figures must not be presented as the complete exchange time.

The one-byte reply workloads reach timed-FIFO occupancy one. Continuous
four-byte requests pass for 512 packets at gaps of 0, 1 and 3 clocks in
the accumulator model. The zero-register model also passes 512 back-to-back
four-byte requests across both commands. Nominal offered rate with zero
gap is about 2,873.56 requests/s.

The **two-byte reply** workloads reach occupancy **two**, with the oldest
queued byte waiting as long as 1,745 clocks before consumption. Thus the
existing two-byte timed FIFO is needed for the tested schedule; a one-byte
FIFO would not preserve that traffic. All three arbitrary-value variants,
including recovery, pass 256 consecutive requests / 512 reply frames.

A separate 6,000-clock execution stall retains two arriving bytes. A third
arrival overruns the FIFO and the current ISA faults. This bounds the
buffering result: passing packet traffic does not imply unlimited bursts
or indefinite execution stalls. The existing four-byte host FIFOs are
unused by these packet programs. Payload retention uses the existing TX
shifter; the accumulator version adds one byte of working state. No complete
request is buffered in software RAM.

## Recovery and integrity results

| Input condition | Current ISA / arithmetic-only candidates | Recoverable candidate |
| --- | --- | --- |
| Wrong header, unknown command, wrong check | Reject; directed following packets accepted | Reject; directed following packets accepted |
| Truncated after header, command, or payload | Fault 5; outputs released; host rearm required | Timeout branch and discard; following packet accepted without host work |
| Bad UART stop bit | Fault 7, framing trap 81; outputs released | Error branch and discard; following packet accepted |
| FIFO overrun | Fault 7, overrun flag | Error branch can discard queue; intervening data is lost |

Recovery tests insert 5,000 idle clocks after truncation or framing damage
and then send a valid request. They cover each truncation boundary and each
of the four byte positions for bad stop bits. The multi-byte-reply candidate
passes those seven recovery cases as well as continuous valid traffic.
Host rearm tests for the current ISA are explicitly separate episodes using
STOP/CLEAR/reload/configure/START model calls. Their rearm time and physical
SPI command timing were not measured. Zero host operations during an episode
does not turn that out-of-band restart into autonomous recovery.

The XOR check detects the exercised single-bit changes to command, payload
and check. Exhaustive instruction tests cover all 65,536 input pairs for
each arithmetic candidate. Packet-level tests cover all payload values,
both command handlers, rotating bit corruptions, and all field/bit positions
on a directed packet.

XOR is deliberately a weak integrity check: paired payload/check changes
pass. The explicit example `A5 01 01 00` is accepted. It is not a CRC.
The sync marker is also not escaped. After an invalid command, the stream
`A5 80 A5 01 02 03` is accepted as a nested valid ECHO and returns 02.
This is measured ambiguity, not guaranteed recovery of an intended outer
packet. A stronger framing requirement needs idle-gap framing, escaping,
or an external transaction boundary such as CS, plus a suitable integrity
check. The present acceptance contract is bounded and intentionally small.

## Reuse across protocols

| Protocol/workload | Evidence | Benefit and limit |
| --- | --- | --- |
| UART binary command/reply | Full pin-level software model, all payloads, corruption, recovery, continuous traffic | Smaller general payload handling; recovery operations avoid host restart |
| SPI packet exchange | Full independent mode-0 peripheral model: 512 valid and 512 bad checks for accumulator; 512 valid for shifter reuse | Same byte operations reused after SERIAL capture; no timed-UART recovery operations required |
| PS/2 keyboard frames | Existing 28-word v1 image, seven valid and seven bad-parity modeled frames | No accumulator benefit for per-frame one-bit parity; existing control flow suffices |
| Longer XOR-protected serial/register transactions | Architectural analysis only | Accumulator could combine multiple captured bytes; shifter/literal candidate is limited to the tested fixed-command, one-payload-byte check |

This comparison supports a small reusable byte path, not a claim that adding
it implements every serial protocol. Full I²C packet checks, CRC workloads,
UART clock-offset sweeps, asynchronous phase sweeps, and external hardware
interoperability were not assessed here.

## Evidence and next implementation gate

The existing software regression passes **104 tests**. The main packet
runner passes **73 cases**, including approximately 32.4 million UART model
edges; variants, checked exchanges and instruction-boundary checks pass in
their separate result files. Every script uses independent pin encoders or
peers and decodes observed outputs; packet validity is not inferred merely
from interpreter state. Arithmetic truth-table tests separately inspect
instruction state.

The `results/` directory contains JSON measurements and the exact assembly
listings and hex images used by each trial. Candidate hex is simulation-only.
`reproduce/` contains a standard-library-only snapshot and rerun instructions.
`MANIFEST.json` records file hashes and software command results.

Next, implement the four candidate operation semantics behind an opt-in
capability in an isolated RTL branch, compare the 35-word checked-reply
program against this model at FIFO and error boundaries, and measure mapped
incremental area and critical paths. That produces the implementation
evidence needed to decide whether a board or official physical-flow run is
worthwhile. Those runs remain deferred.

AI contribution: Codex reviewed the interrupted earlier packet prototype,
corrected the scope of recovery and buffer claims, implemented the new
models, independent peers and boundary checks, ran the software assessment,
and prepared this report. Existing production RTL and public tools were
preserved.
