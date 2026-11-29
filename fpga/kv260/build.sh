#!/usr/bin/env bash
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$src/../.." && pwd)
mkdir -p "$root/runs"
out=$(mktemp -d "$root/runs/kv260-build-XXXXXX")
cd "$out"
exec > >(tee build.log) 2>&1
trap 'code=$?; echo "Build exit status: $code" > exit-status.txt' EXIT
echo "Build directory: $out"
if [[ -f "$root/SOURCE_REVISION" ]]; then cat "$root/SOURCE_REVISION"; else git -C "$root" rev-parse HEAD; fi
cxx=${CXX:-aarch64-linux-gnu-g++}
"$cxx" --version
vivado -version
python3 "$src/images.py" > uart_images.hpp
"$cxx" -std=c++17 -O2 -Wall -Wextra -I. "$src/demo.cpp" "$src/linux_main.cpp" -o protocol_demo
file protocol_demo | tee executable.txt
grep -q 'ELF 64-bit.*ARM aarch64' executable.txt || { echo "Expected a Linux AArch64 executable"; exit 1; }
vivado -mode batch -source "$src/build.tcl" -tclargs "$out"
test -s protocol_demo.bin
sha256sum protocol_demo protocol_demo.bin > SHA256SUMS
echo "Build passed. Transfer these files to the headnode:"
echo "scp '$out/protocol_demo' '$out/protocol_demo.bin' davislester@ece-b312-recon2.ad.ufl.edu:~/"
