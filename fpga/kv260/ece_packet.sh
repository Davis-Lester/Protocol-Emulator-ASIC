#!/usr/bin/env bash
# Run on the ECE compute server, from the extracted source bundle.
set -eo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
cd "$root"
sha256sum -c BUNDLE_SHA256SUMS > bundle-verification.log
source /apps/reconfig/enable
set -u
bash fpga/kv260/build.sh packet
builds=(runs/kv260-build-*)
[[ ${#builds[@]} == 1 ]] || { echo 'Use a fresh source extraction: expected exactly one build' >&2; exit 1; }
printf '%s\n' "$root/${builds[0]}" > "$HOME/kv260-byte-crc-last-build"
stage="$HOME/kv260-byte-crc-submit"
mkdir -p "$stage"
cp "${builds[0]}"/{protocol_demo,protocol_demo.bin,SHA256SUMS} "$stage/"
(cd "$stage" && sha256sum -c SHA256SUMS)
scp -r "$stage" davislester@ece-b312-recon2.ad.ufl.edu:~/
echo "Build preserved at $root/${builds[0]}"
echo 'Next: run the headnode commands in docs/KV260_BYTE_CRC.md'
