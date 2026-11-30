#!/usr/bin/env bash
# Build the patched K200 driver module (vendor build flow, module only).
# Usage: ./build.sh /path/to/patched-vendor-driver-src
set -euo pipefail
SRC="${1:?usage: build.sh <patched-vendor-driver-src-dir>}"
cd "$SRC"
# The kernel was built with gcc-12 on Ubuntu 22.04 (6.8.0-38x); gcc-11 rejects
# -ftrivial-auto-var-init=zero. Default to gcc-12 unless CC is provided.
make -C kunlun_module -j"$(nproc)" CC="${CC:-gcc-12}"
ls -l kunlun_module/kunlun.ko 2>/dev/null || ls -l kunlun.ko
echo "OK: kunlun.ko built (install with scripts/install.sh after backup of the original module)"