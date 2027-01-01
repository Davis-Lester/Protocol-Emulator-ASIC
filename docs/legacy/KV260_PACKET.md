# KV260 programmable packet demonstration

> Historical record · [Design history](README.md) · [Current 50 MHz reference](../ARCHITECTURE.md)

Local Codex owns `local/kv260-packet`, isolated from the qualified c6404b7
packet branch. The user authorized KV260 preparation on 2026-12-14.
Server Codex/the user's authenticated ECE session owns Vivado execution and
scheduler submission. No production `src/` RTL or original packet program
is changed. This experiment demonstrates useful behavior reloaded over SPI
after the hardware is frozen, independent reply checking and recovery.

## Acceptance and measurements

The `packet` build profile connects the production top to an independent
8N1 UART sender and center-sampling reply checker inside the FPGA. P2 receives;
P1 transmits. A request is `A5 01 payload (01 XOR payload)`; the reply is
`payload (01 XOR payload)`. Both 35-word / 105-byte programs are assembled
from the exact candidate. The alternate program changes command and XOR
constant to 2; the bitstream and ASIC RTL stay fixed.

The executable requires 14 case PASS lines in this sequence:

| Scenario | Coverage |
| --- | --- |
| 0, 0 | Every payload 00–FF, launch offsets 0 and 161 engine clocks |
| 1 | Sixteen wrong checksums, each followed by a valid packet |
| 2 | Junk and eight unsupported commands, each followed by a valid packet |
| 3 | All three truncated packet boundaries, each followed by a valid packet |
| 4 | Bad stop at each of four byte positions, each followed by a valid packet |
| 5, 6 | 64 packets each at 168- and 181-clock sender bits |
| 7 | Valid reply, 64 uninterrupted junk bytes overlapping TX, quiet interval, eight valid packets |
| 8 | Flip one sampled bit in every reply byte: exactly 32 detected mismatches |
| 10 | Command 2 rejected by the original program |
| 9 | Reload alternate program over SPI; command 2 accepted with checked reply |
| 11 | Original command 1 rejected by alternate program |
| 0 | Reload original program; all 256 payloads pass again |

Only initial setup resets the ASIC. Between cases STOP/CLEAR flushes the
receiver; each malformed packet recovers within its case without host
commands. No SPI traffic occurs while a source/checker case is active.
The Arm host polls only fixture observation registers during that interval.
Every case requires a running engine, zero fault, exact source/reply counts,
correct pin ownership and zero unexpected checker errors. The injection
case alone requires errors. The final marker is:

```text
PASS KV260 programmable packet replies and recovery
```

The first complete local simulation (`runs/kv260-packet-704683v8`) passed all
14 cases with Verilator 5.026 and GCC 14.2.0. Every checked first reply began
1,662 engine clocks after checksum-byte launch: 83.1 us at 20 MHz, nine clocks
after the nominal 9.5-bit stop center. This is the peer's observed boundary,
including digital synchronization and monitor sampling. All-payload cases
measured 3,079,276 clocks from first request launch through the last reply's
stop-center sample: 256 packets / 153.9638 ms = 1,662.73 packets/s. The offered
steady interval is 12,035 clocks (1,661.82 packets/s). This is a checked
workload rate, not a maximum throughput claim. No extra ASIC buffering is
introduced; the independent receiver retains its two-byte FIFO. Pressure
checks recovery/delivery of the designated valid packets, not a measured
internal overrun count or lossless delivery of arbitrary pipelined packets.

The 168/181-bit cases are +3.571% / -3.867% sender rate offsets relative
to 174 clocks. The engine and peer share a nominal 20 MHz clock; whole-clock
launch offsets do not establish analog, external oscillator, electrical,
metastability, fractional phase or cable tolerance. XOR integrity cannot
detect every multi-bit corruption; A5 is unescaped. This fixture is internal
digital board validation. No external peripheral or wiring is needed.

Local `python scripts/workflow.py check`, all 111 software tests, and Bash
syntax checks passed. Local Vivado is absent. The ECE host was reachable,
but SSH BatchMode authentication was denied; no remote build or physical
KV260 job has been executed for this packet fixture. FPGA resource use and
routed timing remain unmeasured until the server build reports are reviewed.

Final-source repeat at committed implementation `c2a017a` also passed all
14 cases in `runs/kv260-packet-hzlz248_`: 4,142 offered UART bytes, 1,936 reply
bytes and exactly 32 expected injected mismatches. All compiled RTL, C++ and
vector/program source hashes match the delivered files. Subsequent changes
only document results and tidy text formatting. No-reply cases report zero
timing in this repeat. `result.json` and `reviewed-summary.json` preserve the
parsed evidence alongside full logs. This remains a behavioral result.

## Local reproduction and provenance

Run `python fpga/kv260/run_packet.py` in the established Windows native
Verilator/GCC environment. It builds the actual C++ application against
the fixture, records source commit, dirty status, source hashes, tool versions,
commands and exits under ignored `runs/kv260-packet-*`, and parses exact case
order, count and final marker. Expected UART bytes come from an independent
packet contract oracle, not from executing the engine model. The existing
packet model/RTL differential evidence is in [PACKET_RTL.md](PACKET_RTL.md).

Generate a source bundle only after committing a clean checkout:

```powershell
python fpga/kv260/package_packet.py
```

It verifies the archive's contents, includes SOURCE_REVISION and an internal
SHA256 manifest, and creates `runs/kv260-packet-src.tar.gz` and `.sha256`.
All transported shell/Python/Tcl text has LF endings. No installed tools,
PDKs, credentials or generated builds are included.
