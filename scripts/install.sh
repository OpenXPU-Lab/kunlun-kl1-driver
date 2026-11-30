#!/usr/bin/env bash
# Install the built module, backing up the currently loaded one first.
# Fails closed: if the module state cannot be determined, nothing is unloaded/loaded.
set -euo pipefail
KO="${1:?usage: install.sh <path-to-built-kunlun.ko>}"
[ -f "$KO" ] || { echo "ERROR: built module not found: $KO" >&2; exit 2; }
BAK="${2:-/var/tmp/kunlun.ko.orig-$(date +%Y%m%d-%H%M%S)}"

# Step 0: determine module state; if lsmod itself fails -> unknown state -> abort.
LSMOD_OUT=""
if ! LSMOD_OUT="$(lsmod 2>/dev/null)"; then
  echo "ERROR: 'lsmod' failed; cannot determine module state; refusing to install" >&2
  exit 3
fi
if grep -q '^kunlun ' <<<"$LSMOD_OUT"; then
  MODPATH="$(modinfo -F filename kunlun 2>/dev/null || true)"
  if [ -z "$MODPATH" ] || [ ! -f "$MODPATH" ]; then
    MODPATH="$(find "/lib/modules/$(uname -r)" -type f -name 'kunlun.ko*' 2>/dev/null | head -n 1 || true)"
  fi
  if [ -z "$MODPATH" ] || [ ! -f "$MODPATH" ]; then
    echo "ERROR: cannot locate the currently loaded kunlun module; refusing to unload" >&2
    echo "       (use: modinfo -F filename kunlun; or pass the module path explicitly)" >&2
    exit 4
  fi
  echo "backing up current module: $MODPATH -> $BAK"
  cp -f "$MODPATH" "$BAK"
  if [ ! -s "$BAK" ]; then
    echo "ERROR: backup failed (empty or missing: $BAK); refusing to unload" >&2
    exit 5
  fi
  if ! cmp -s "$MODPATH" "$BAK"; then
    echo "ERROR: backup verification failed ($BAK differs from $MODPATH); refusing to unload" >&2
    exit 6
  fi
  echo "backup ok: $(sha256sum "$BAK")"
  modprobe -r kunlun
fi

insmod "$KO"
echo "installed: $(sha256sum "$KO")"
echo "default state: kl1_p2p_direct=0 (P2P direct disabled)"
echo "enable direct P2P explicitly: echo 1 > /sys/module/kunlun/parameters/kl1_p2p_direct"
