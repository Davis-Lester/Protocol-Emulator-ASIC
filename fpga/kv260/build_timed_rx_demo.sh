#!/usr/bin/env bash
set -euo pipefail
if [[ $# != 1 ]]; then
    echo "Usage: $0 /path/to/job-1847/protocol_demo.bin" >&2
    exit 2
fi

src=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$src/../.." && pwd)
bitstream=$(realpath "$1")
frozen_sha=59c7ac6387668d75a827e4ca655ef9c2c9e349f2c1052508e1686aa0bab5b65f
mkdir -p "$root/runs"
out=$(mktemp -d "$root/runs/kv260-timed-rx-host-XXXXXX")
cd "$out"
exec > >(tee build.log) 2>&1
trap 'code=$?; echo "Build exit status: $code" > exit-status.txt' EXIT

echo "Build directory: $out"
if [[ -f "$root/SOURCE_REVISION" ]]; then cat "$root/SOURCE_REVISION"; else git -C "$root" rev-parse HEAD; fi
printf '%s  %s\n' "$frozen_sha" "$bitstream" | sha256sum -c -
cxx=${CXX:-aarch64-linux-gnu-g++}
"$cxx" --version
python3 "$src/images.py" > uart_images.hpp
"$cxx" -std=c++17 -O2 -Wall -Wextra -I. "$src/timed_rx_demo.cpp" "$src/linux_main.cpp" -o timed_rx_profile
file timed_rx_profile | tee executable.txt
grep -q 'ELF 64-bit.*ARM aarch64' executable.txt || { echo "Expected a Linux AArch64 executable"; exit 1; }
sha256sum timed_rx_profile > timed_rx_profile.SHA256SUMS
printf '%s  protocol_demo.bin\n' "$frozen_sha" >> timed_rx_profile.SHA256SUMS
cat timed_rx_profile.SHA256SUMS
