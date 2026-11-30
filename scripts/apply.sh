#!/usr/bin/env bash
# Apply our P2P-direct patches to a vendor K200 driver source tree.
# Usage: ./apply.sh /path/to/vendor-driver-src
set -euo pipefail
DST="${1:?usage: apply.sh <vendor-driver-src-dir>}"
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$DST"
for f in "$HERE"/../patch/*.diff; do
  echo "apply $(basename "$f")"
  patch -p1 --no-backup-if-mismatch < "$f"
done
echo "OK: patches applied to $DST"