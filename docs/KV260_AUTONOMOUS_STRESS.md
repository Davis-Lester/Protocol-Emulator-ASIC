# Earlier autonomous receiver fixture

The original stress build script points here for its submission instructions. It exercised the [receiver limits](legacy/AUTONOMOUS_RX_ENVELOPE.md) with simulated peers inside the FPGA. The [current evidence](evidence/README.md#fpga-tests) covers a later set of programs.

The earlier fixture used the following commands on its submission host with a matching build and checksum file.

```bash
(
  set -euo pipefail
  cd "$HOME/kv260-stress-submit"
  sha256sum -c SHA256SUMS
  kv-submit -s ./protocol_demo -b ./protocol_demo.bin 2>&1 | tee stress-job.log
)
```
