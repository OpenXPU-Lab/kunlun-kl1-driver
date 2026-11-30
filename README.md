# kunlun-kl1-driver

P2P direct-connect patches for the **Kunlun KL1 (K200, first-generation XPU-K)** vendor driver (kunlun 4.33.0).

This repository preserves the **8bf1673a P2P Direct driver route** (module SHA-256 `8bf1673a…`). Only our patch diff, apply/build/install scripts and documentation are published; the vendor driver source is not redistributed.

> **Default state is conservative: `kl1_p2p_direct=0`.** P2P direct is **off** unless explicitly enabled (`echo 1 > /sys/module/kunlun/parameters/kl1_p2p_direct`). Never enable it by default in production.

## Supported hardware / software

| Item | Requirement |
|---|---|
| Device | K200 KL1, 2 PDs (single card dev0/dev1 or two cards; PCIe-reachable P2P topology) |
| Driver | Vendor kunlun 4.33.0 source package |
| Kernel | 6.8.0-138-generic (Ubuntu 22.04 tested) |
| Toolchain | gcc, make, kernel headers; dkms optional |

## Patch content (3 files)

| File | Change |
|---|---|
| `patch/kl_main.c.diff` | Adds module parameter `kl1_p2p_direct` (default **0**) and its sysfs control; selects direct vs staging path |
| `patch/xpu_drv.h.diff` | Declares the `kl1_dma_peer_to_peer(...)` direct-DMA entry |
| `patch/xpu_ioctl.c.diff` | Implements P2P direct DMA (peer mapping validation, address/length checks, DMA submission and completion wait) |

Patches are path-normalized (`patch -p1` applies from the vendor source root).

## Build and install

```bash
# 1) Obtain the vendor driver source package and extract it
tar xf kunlun-driver-4.33.0.tar.gz -C /path/to/vendor-driver-src

# 2) Apply our patches
./scripts/apply.sh /path/to/vendor-driver-src

# 3) Build the module (vendor make/dkms flow; script is the common path)
./scripts/build.sh /path/to/vendor-driver-src

# 4) Install (backs up the currently installed module first)
sudo ./scripts/install.sh /path/to/vendor-driver-src/kunlun_module/kunlun.ko
```

## Enable / rollback

```bash
# Enable P2P direct (explicit opt-in; never default)
echo 1 > /sys/module/kunlun/parameters/kl1_p2p_direct
cat /sys/module/kunlun/parameters/kl1_p2p_direct     # expect 1
# Direct path is only attempted for transfer lengths that are a multiple of 4 KiB;
# other lengths use staging (see Known limitations / Measured performance).

# Roll back to the default staging path
echo 0 > /sys/module/kunlun/parameters/kl1_p2p_direct
# or restore the original module:
./scripts/uninstall.sh        # modprobe -r kunlun
sudo insmod /path/to/kunlun.ko.orig   # original module, sha256 2d89c361…
```

Notes: after a driver reload the device can report a false-healthy state (health check passes but kernels time out) → full reboot required; stop processes holding the device before unload/load.

## Measured performance (historical acceptance; re-measure with 4 KiB-multiple transfers)

Test conditions: K200 KL1 single card, dual-PD; P2P direct path enabled with
`kl1_p2p_direct=1`; **transfer length a multiple of 4 KiB**; comparison against the default
staging path; module build `8bf1673a…`; measurement from the historical acceptance runs.
Other lengths and 2 KiB-aligned addresses fall back to staging, so staging results must not be
used to judge direct bandwidth.

| Metric | P2P direct | staging (default) |
|---|---:|---:|
| Read bandwidth (4 KiB-multiple transfers) | **84.18 GB/s** (historical) | 3.18 GB/s (historical) |
| Write bandwidth (4 KiB-multiple transfers) | 41.52 GB/s (historical) | — |
| Module SHA-256 | `8bf1673a…` | original `2d89c361…` |

Benefits apply to multi-PD/multi-card communication (TP, chained fusion). Single-card single-PD workloads are unaffected. The vLLM delivery keeps `kl1_p2p_direct=0` by default.

## Real-machine verification (2026-11-30)

On the K200 host (kernel 6.8.0-138, gcc-12), with the legacy 8080 service stopped for a short
maintenance window and restored afterwards:

- the module was rebuilt from a pristine vendor 4.33.0 source copy + `patch/*.diff`
  (`kunlun.ko` SHA-256 `4db180f7…`; build env differs from the historical `8bf1673a…` binary);
- `scripts/install.sh` verified: `lsmod` state query → backup of the loaded module
  (`8bf1673a…`, non-empty + `cmp` ok) → `modprobe -r` → `insmod`; `lsmod` showed `kunlun`,
  `/sys/module/kunlun/parameters/kl1_p2p_direct` exists and defaults to `0`; dev0/dev1 RUNNING;
- `scripts/uninstall.sh` verified: `modprobe -r` succeeded, `lsmod` showed no `kunlun`;
- the pre-window module (`8bf1673a…`) was restored via `insmod`, the 8080 service came back
  (health 200), and dev0/dev1 were RUNNING/no error. (The stock `2d89c361…` ko was not the
  loaded pre-window module; it remains untouched.)

## Known limitations

- Validated only for K200 KL1 single-card dual-PD; other topologies/SKUs are untested.
- **Direct path is attempted only when `kl1_p2p_direct=1` AND the transfer length is a multiple of 4 KiB**
  (`(args.size & 0xfff) == 0` in `patch/xpu_ioctl.c.diff`). Other lengths (and 2 KiB-aligned addresses)
  fall back to the staging path — **P2P-direct bandwidth must be measured with 4 KiB-multiple transfers;
  do not infer direct performance from staging results**.
- The direct call additionally requires valid peer mappings and DMA-aligned addresses/lengths (≥32 B);
  any direct-path failure falls back to staging.
- Error handling (EEH/reset behavior) differs from staging after enabling P2P; fault-injection validation is required before production use.

## License and source

- **Driver body**: vendor Kunlun K200 driver (kunlun 4.33.0) with no explicit LICENSE (some files carry MIT tags). This repository does **not** redistribute vendor sources.
- **Community reference**: `mobius/kunlun_k200`; patches/new code retain their upstream copyright notices.
- **Our parts** (`patch/`, `scripts/`, docs): **MIT** (`LICENSE`); this does not re-license vendor code. See `NOTICE` for the vendor-source disclaimer. Users must legally obtain the vendor driver source package and comply with its terms.
- Vendor XRE/XDNN/XTDK binaries are not included.

## Contributing / Organization

[OpenXPU-Lab](https://github.com/OpenXPU-Lab) — open XPU compute research and community-driven software. Issues/PRs welcome: new driver version ports, P2P fault injection/recovery, multi-card topology validation; include driver version, kernel version, ko SHA-256, topology and repro steps.

> Recommended visibility: **Private** (driver ecosystem is license-sensitive).

---

### 中文摘要

Kunlun KL1（K200）驱动 **8bf1673a P2P Direct 路线**补丁仓库：只发布补丁 diff + 应用/构建/安装/卸载脚本 + 说明，不重分发厂商驱动源码。**默认保守：`kl1_p2p_direct=0`（不开启 P2P）**；启用 `echo 1 > /sys/module/kunlun/parameters/kl1_p2p_direct`；回滚 `echo 0` 或恢复原版 ko（`2d89c361…`）。实测 84.18 GB/s vs staging 3.18 GB/s；建议 Private。
