#!/usr/bin/env bash
# Unload the patched kunlun module.
#   - lsmod query itself fails            -> error, non-zero exit (state unknown)
#   - query succeeds, module not loaded   -> nothing to do, exit 0
#   - modprobe -r fails or module remains -> error, non-zero exit
set -euo pipefail

LSMOD_OUT=""
if ! LSMOD_OUT="$(lsmod 2>/dev/null)"; then
  echo "ERROR: 'lsmod' failed; cannot determine whether kunlun is loaded" >&2
  exit 1
fi
if ! grep -q '^kunlun ' <<<"$LSMOD_OUT"; then
  echo "kunlun module is not loaded; nothing to do"
  exit 0
fi

if ! modprobe -r kunlun; then
  echo "ERROR: 'modprobe -r kunlun' failed; module is still loaded" >&2
  exit 2
fi

if ! LSMOD_OUT="$(lsmod 2>/dev/null)"; then
  echo "ERROR: 'lsmod' failed after unload; cannot verify module state" >&2
  exit 3
fi
if grep -q '^kunlun ' <<<"$LSMOD_OUT"; then
  echo "ERROR: kunlun is still loaded after 'modprobe -r'" >&2
  exit 4
fi
echo "unloaded kunlun; load the stock module with: insmod /path/to/kunlun.ko.orig"
