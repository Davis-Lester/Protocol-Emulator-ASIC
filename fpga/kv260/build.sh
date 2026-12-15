#!/usr/bin/env bash
set -euo pipefail
profile=${1:-uart}
case "$profile" in uart|usb|rmii|packed|autonomous|stress|packet) ;; *) echo "Usage: build.sh [uart|usb|rmii|packed|autonomous|stress|packet]" >&2; exit 2 ;; esac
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
if [[ "$profile" == usb ]]; then
    if [[ -d "$src/usb_generated" ]]; then
        (cd "$src/usb_generated" && sha256sum -c SHA256SUMS)
        cp "$src/usb_generated/usb_peer_rom.v" "$out/"
        cat "$src/usb_generated/cases.txt"
    else
        python3 "$src/usb_vectors.py" "$out"
    fi
    demo="$src/usb_demo.cpp"
elif [[ "$profile" == rmii ]]; then
    demo="$src/rmii_demo.cpp"
elif [[ "$profile" == packet ]]; then
    python3 "$src/packet_vectors.py" "$out"
    cp "$src/packet_physical.xdc" "$out/"
    for name in SOURCE_REVISION BUNDLE_SHA256SUMS; do
        if [[ -f "$root/$name" ]]; then cp "$root/$name" .; fi
    done
    demo="$src/packet_demo.cpp"
elif [[ "$profile" == stress ]]; then
    python3 "$src/stress_images.py" > stress_images.hpp
    for name in SOURCE_REVISION BUNDLE_SHA256SUMS; do
        if [[ -f "$root/$name" ]]; then cp "$root/$name" .; fi
    done
    demo="$src/stress_demo.cpp"
elif [[ "$profile" == autonomous ]]; then
    python3 "$src/autonomous_images.py" > autonomous_images.hpp
    demo="$src/autonomous_demo.cpp"
elif [[ "$profile" == packed ]]; then
    python3 "$src/packed_images.py" > packed_images.hpp
    demo="$src/packed_demo.cpp"
else
    python3 "$src/images.py" > uart_images.hpp
    demo="$src/demo.cpp"
fi
"$cxx" -std=c++17 -O2 -Wall -Wextra -I. "$demo" "$src/linux_main.cpp" -o protocol_demo
file protocol_demo | tee executable.txt
grep -q 'ELF 64-bit.*ARM aarch64' executable.txt || { echo "Expected a Linux AArch64 executable"; exit 1; }
vivado -mode batch -source "$src/build.tcl" -tclargs "$out" "$profile"
test -s protocol_demo.bin
sha256sum protocol_demo protocol_demo.bin > SHA256SUMS
echo "Build passed. Transfer these files to the headnode:"
if [[ "$profile" == usb ]]; then
    echo "scp '$out/protocol_demo' davislester@ece-b312-recon2.ad.ufl.edu:~/usb_hid_demo"
    echo "scp '$out/protocol_demo.bin' davislester@ece-b312-recon2.ad.ufl.edu:~/usb_hid_demo.bin"
elif [[ "$profile" == rmii ]]; then
    echo "scp '$out/protocol_demo' davislester@ece-b312-recon2.ad.ufl.edu:~/ethernet_rmii_demo"
    echo "scp '$out/protocol_demo.bin' davislester@ece-b312-recon2.ad.ufl.edu:~/ethernet_rmii_demo.bin"
elif [[ "$profile" == packed ]]; then
    echo "scp '$out/protocol_demo' davislester@ece-b312-recon2.ad.ufl.edu:~/packed_serial_demo"
    echo "scp '$out/protocol_demo.bin' davislester@ece-b312-recon2.ad.ufl.edu:~/packed_serial_demo.bin"
else
    echo "scp '$out/protocol_demo' '$out/protocol_demo.bin' davislester@ece-b312-recon2.ad.ufl.edu:~/"
fi
