# Same-instance STOP/reprogram regression

[Documentation](../README.md) · [Verification results](../COMPETITION.md)

This maintained functional RTL regression demonstrates post-fabrication policy
selection: load the 45-word CRC responder, run it, STOP, load the 47-word
forwarder, restore RX ownership/arm, and START on the same continuously clocked
ASIC instance. Both programs use the same RTL and feature settings.

From the repo root with Python 3.10+ and installed Questa:

```powershell
python -B scripts/questa_reprogram.py
```

Use --bin to specify the directory containing vlib, vlog and vsim if they are outside PATH. Missing tools, timeout, missing
completion marker or failed semantics return nonzero and retain failure logs.
Do not use Python -O: the checkers use assertions. Each tool is capped at 300s;
overall execution admission cap 20min; simulation watchdog 500000 clocks.
No PDK, network, ignored source reports or old absolute local path is needed.

Programs are programs/crc16_reply_only.asm and crc16_forward_spi.asm. The runner
uses the real v2 assembler and checks canonical 24-bit encoded-word hashes and
45/47 counts in test/reprogram/images.json, independent of newline encoding.
Image changes require review rather than automatic golden updates.

## Shared stimulus and independent checks

One-byte profile: bad packet A5 01 01 FB 96 E8, 10000 idle clocks, then valid
A5 01 01 FB 96 E9. Repeat exactly after reload. Clock 20ns; UART 8N1 at 435
clocks/bit, SPI mode 0/MSB-first at 1280-clock half-period, timeout 7500.
Both policies reply 5A 01 01 FB 96 E9 and ignore malformed CRC. Reply-only
must keep CS high/SCK low; forwarding must emit one FB SPI frame, consume its
loopback and overlap UART. Drain allowance is 60000 clocks after valid input.

Pin oracle independently decodes exact byte/CRC/order, all UART bit levels
through full stop bits, SPI frames/edges/CS and actual sample/frame overlap.
Passive XFER_POP observation checks loopback RX, without runtime host reads.
Internal validation marker is complemented by external checksum-stop timing.
Wrong expected bytes and a translated no-overlap trace must be rejected.
Actual trace mutations of a UART bit, SPI edge and reset sample must also fail.
These are offline checker controls, not extra executed program variants.

Live bench asserts UART TX, queue, timed RX and legacy FIFOs drained BEFORE
STOP; STOP abort is not used to manufacture quiescence. It checks STOP release,
loader/config responses and restored RX. Reset/ena remain high; host commands
are restricted to setup and the explicit swap. Independent continuous audit
separates host ui_in[2:0] from emulator uio[3:6], checking output release and
no stale responses/transfers across the swap. One instance and one compile.

## Artifacts and reviewed behavior

Every fresh ignored runs/questa-reprogram-* contains report.json (commit,
dirty state, source/image/tool/command identities, exits and parsed checks),
phase traces/events, continuous audit, negative traces and verified
SHA256SUMS.json. Source hashes are rechecked after execution. Generated outputs
stay ignored; no foundry libraries or machine settings belong in commits.

Baseline PASS: START-to-ingress 338 clocks in each phase; forwarding has eight
overlapping SPI samples and four early UART bytes. STOP-to-next-ingress is
58020 clocks = 1160.40us with this deliberately slow host waveform. This is a
controlled service interruption, not uninterrupted hot swap. One payload and
one-byte packets do not qualify arbitrary lengths or sustained operation.

This result covers RTL simulation. The early 2ec5b67 experiment measured
-1.276192 ns extracted setup before final DRC/LVS. That figure applies
only to the early candidate. The [current storage layout](../COMPETITION.md)
passed at 20 ns. The [three-program gate replay](PROTOCOL_SWAP.md)
uses the 47-word forwarder in a different sequence. This runner does
no physical or FPGA work. The independent checkers compare the pin traces of both policies.
