# Bounded SSE-DMA completion polling for KL1

This optional profile adds `kl1_p2p_sse_short_poll`, initially `N`. Both pilot arms use the same module and `kl1_p2p_direct=1`. The treatment checks the SSE completion counter immediately, spins for up to 20 µs while the scheduler permits it, then requests 10–25 µs sleeps until 250 µs after polling began. It then requests the existing 10–1000 µs sleep range and preserves the 60-second overall deadline. Scheduling can overshoot sleep and deadline boundaries. The non-peer entry uses the long sleep policy. The existing Direct flag and the new short-poll flag are both default-off.

Every SSE engine retains its existing mutex during submission and observation. Counter value 1 completes the call. Timeout or another nonzero counter value latches that engine as uncertain, with subsequent operations on it rejected before MMIO. The direct IOCTL returns its error before the staging branch. A timeout provides no proof of cancellation. The faulted owner must retain the engine, its allocation leases, and both exclusive locks until an independently authorized recovery establishes that DMA has stopped. Separate engines have independent fault state.

## Reconstruct and build

Start from the separately authorized **post-overlay** KL1 4.33.0 source archive with build version `0322c392ad80ac403c6936035bf5f57019132c4c` and the SHA-256 below. This archive already contains the older same-card P2P overlay. The three legacy repository patches apply to a different, pre-overlay input.

| Artifact | SHA-256 |
| --- | --- |
| Exact authorized stock archive | `ff283e07737fee602b8e82c214699a0370f2456d758c405cbfda1a6137e49355` |
| Rebuilt candidate source tar | `52731309e5058ea5f8bd1a5af678d4598f6be65d7d16245ad8990723b049d91b` |
| Rebuilt candidate gzip archive | `c38d53278ad3a6354da1a059e574cb211e09a79ff7836c045229efe2f4c01e43` |
| Ubuntu 6.8.0-138-generic `Module.symvers` | `0f0565e9491b2bfb1fcdc13500bc9f9b706b5142d8d8311f82d7ae45809cbc12` |

The generator changes six digest-pinned files and copies 346 unchanged entries into a new private staging archive. The generator and host checks with Apache-2.0 identifiers use that license. The generator reads existing code and headers from the authorized input. The license and provenance of that input, firmware, XRE and SDK dependencies remain with their respective owners. The archive and generated module belong in the authorized local environment. [NOTICE](NOTICE)

```bash
python3 -B scripts/check_sse14.py "$AUTHORIZED_STOCK_ARCHIVE"
private_dir=$(mktemp -d)
python3 -B scripts/prepare_sse14.py "$AUTHORIZED_STOCK_ARCHIVE" --output "$private_dir/source.tar.gz"
tar -xf "$private_dir/source.tar.gz" -C "$private_dir"
make -C "$private_dir/source/kunlun_module" -j4 CC=x86_64-linux-gnu-gcc-12 \
  KERNELDIR=/usr/src/linux-headers-6.8.0-138-generic NV_KERNEL_MODULES=kunlun modules
sha256sum "$private_dir/source/kunlun_module/kunlun.ko"
modinfo "$private_dir/source/kunlun_module/kunlun.ko"
```

The CPU check compiles the exact reconstructed wait function against simulated MMIO and time, with real threads and mutexes. It exercises immediate completion, scheduler-reschedule behavior, all wait phases, disabled and non-peer entry points, invalid cost, an unexpected completion counter, timeout, repeated entry on a held engine and parallel independent engines. It rejects a tampered archive and tampering in each of the six changed files.

The physical pilot module had SHA-256 `41f64dfdf112df7edbe0f42319e7b1ea3b1f917d5f4dd322e4b6751e5ae80069` and GNU build ID `bf7521bfdf422e1f726cee740aa0842beaeedf91`. A clean offline Ubuntu 22.04 build with GCC `12.3.0-1ubuntu1~22.04.3` and the pinned headers completed linkage and produced SHA-256 `2e81a4a5fafc3e37357857ee65b4b2aa3890aa99df402ab18742a786cbf16d87` and GNU build ID `487b5a9a3e1473a3b1bda5e3f36d4a7f3aed5d08`. Both report srcversion `515CD0D10D5C95C7C693CBE` and kernel vermagic `6.8.0-138-generic SMP preempt mod_unload modversions`. The offline build emitted existing vendor warnings and skipped BTF because `vmlinux` was absent. Kernel build paths and metadata can change the ELF fingerprint. Record the generated module independently.

## Direct-only pilot on one K200

The December 13 crossover used two reversed blocks per shape, with eight warm rounds per case after discarding the first. Each arm and shape has 32 warm rounds. All 48 cases and 432 rounds passed, with 576 matched Direct ACKs, 2,304 complete allocation captures and recovery of the prior stock module and idle state. The controller used a contiguous kernel log window and matched the two address extents, direction and length. It checked both ends' guards and verified every payload.

| KiB per direction | Flow | Synchronous API p50, µs N → Y | Synchronous API p95, µs N → Y | Dispatch p95, µs N → Y |
| ---: | --- | ---: | ---: | ---: |
| 64 | PD0 → PD1 | 611.13 → 11.35 | 1042.00 → 12.43 | 1107.20 → 82.56 |
| 64 | PD1 → PD0 | 664.50 → 11.43 | 963.72 → 16.20 | 1052.79 → 92.85 |
| 64 | Duplex | 472.43 → 27.19 | 1037.06 → 37.23 | 1199.70 → 214.32 |
| 128 | PD0 → PD1 | 603.19 → 11.97 | 934.68 → 16.68 | 1020.30 → 102.16 |
| 128 | PD1 → PD0 | 504.02 → 12.19 | 902.22 → 24.39 | 982.42 → 82.81 |
| 128 | Duplex | 576.40 → 31.95 | 1026.84 → 39.94 | 1144.75 → 216.40 |

API wall time runs from the first API entry to the last return. Dispatch time runs from waking the workers through their join. Verification includes readback and controller handshakes and had medians around 56 ms. The two duplex API intervals intersected in 20/32 short-poll rounds at 64 KiB and 29/32 at 128 KiB, with median intersections of 9.75 and 2.62 µs including zeroes. The long-poll arm had 32/32 at both sizes. This measures overlap of the two host calls. It provides no hardware-level concurrency timing. The pilot covers one packet per direction, one host and the normal completion path. The CPU tests supply the fault controls.

```bash
python3 -B scripts/replay_sse15.py evidence/sse15-pilot.json
```

The exported JSON contains relative timings, fixed hardware and software identifiers, direction and payload, and the controller's counts. Its offline verifier recomputes each percentile, warm denominator, crossover pair and duplex interval. The original allocation addresses and kernel log are private. [Pilot data](evidence/sse15-pilot.json)
