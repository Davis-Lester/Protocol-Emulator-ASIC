#!/usr/bin/env bash
set -eo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
cd "$root"
sha256sum -c BUNDLE_SHA256SUMS > bundle-verification.log
source /apps/reconfig/enable
set -u
bash fpga/kv260/build.sh packet
builds=(runs/kv260-build-*)
[[ ${#builds[@]} == 1 ]] || { echo 'Use a fresh source extraction' >&2; exit 1; }
build="$root/${builds[0]}"
test -s "$build/vivado.log"
if grep -F 'CRITICAL WARNING:' "$build/vivado.log"; then
    echo 'Review critical warnings before transferring.' >&2
    exit 1
fi
stage="$root/kv260-validation-submit-$(basename "$build")"
mkdir "$stage"
cp "$build"/{protocol_demo,protocol_demo.bin,SHA256SUMS} "$stage/"
(cd "$stage" && sha256sum -c SHA256SUMS && cat SHA256SUMS)
echo "Submit directory: $(basename "$stage")"
echo "Transfer the verified directory to your approved submission host manually."
printf '%s\n' "$build" > "$HOME/kv260-validation-last-build"
echo "Build preserved at $build"
