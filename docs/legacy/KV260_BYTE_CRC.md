# Earlier CRC-16 FPGA fixture

The original packet build script points here for its submission instructions. This fixture measured the 59-word variable-length UART program. See [job 2442](../evidence/KV260_FULL_CRC.md) for the later 64-word SENT uploader and [job 2444](../evidence/KV260_F5.md) for the programmable validation suite.

The earlier fixture used the following commands on its submission host with a matching build and checksum file.

```bash
(
  set -euo pipefail
  cd "$HOME/kv260-byte-crc-submit"
  sha256sum -c SHA256SUMS
  kv-submit -s ./protocol_demo -b ./protocol_demo.bin 2>&1 | tee packet-job.log
)
```
