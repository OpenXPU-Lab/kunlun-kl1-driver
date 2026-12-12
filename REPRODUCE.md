# Reproduce the KL1 driver patch and same-card peer copy

The source baseline requires a KL1 4.33.0-derived tree with the earlier S4/S6/S9 staging and pinned-DMA interfaces. The patch context names those interfaces. Check all hunks against a clean copy before applying them. Check [NOTICE](NOTICE) for the scope of the file-level grants, and obtain the base tree and XRE through an authorized source.

The following input bytes passed an offline `git apply --check` against the three released patches. A different source tree requires its own dry run and build.

| Source at the driver root | SHA-256 |
| --- | --- |
| `kunlun_module/kunlun/kl_main.c` | `46de4a7bd7c3f421e3eb80e451445439087e81b60ca9da432afd167a6e07655f` |
| `kunlun_module/kunlun/kl1/xpu_drv.h` | `e9e0a60b4b09ebd0a63a287ae7706c1e4df0c543451cc3c40b4453cbd7db7160` |
| `kunlun_module/kunlun/kl1/xpu_ioctl.c` | `a9a90f95a6a3db77b5b35643b319126c0ade58749d6cdef9b9b81e7366798404` |

## Build without changing the loaded module

Use an x86-64 Linux build environment. The archived build used Ubuntu 22.04, kernel headers for `6.8.0-138-generic` and GCC 12. The following steps prepare a module in a disposable source copy.

```bash
git rev-parse HEAD
git -C "$KL1_SOURCE_COPY" apply --check -p1 "$PWD"/patch/*.diff
./scripts/apply.sh "$KL1_SOURCE_COPY"
./scripts/build.sh "$KL1_SOURCE_COPY"
find "$KL1_SOURCE_COPY" -name kunlun.ko -exec sha256sum {} \;
modinfo "$KL1_MODULE"
```

Record the patch worktree SHA, input source hashes, compiler and headers. The November install exercise rebuilt a working module with an environment different from the earlier performance build. Compare fingerprints and behavior independently.

## Device reproduction

Use a maintenance window with an independent recovery path. Verify that both XRE ordinals belong to one physical KL1 card, that the driver and XRE match, and that device sessions are idle. The default remains `kl1_p2p_direct=0`. The [README](README.md) documents installation and rollback.

1. Allocate separate source and destination buffers in their owning PDs. Add guard regions and use different deterministic payloads in the two directions.
2. Compare default staging and opt-in direct. Test at least 4 KiB, 64 KiB and 8 MiB, then repeat the sizes relevant to your workload. Time the same synchronous API boundary in each mode.
3. Match the exact driver path to each copy through the direction, size and completion log. Check the whole destination and both buffers' guards. Test the unchanged staging path with a valid request that misses the direct length gate.
4. Record transfer count, return status, latency and wall-clock denominator. Restore the original switch and confirm the queues, buffers and driver session retire. A timeout does not prove the DMA was cancelled.

This patch targets same-card PD-to-PD copies. The direct branch requires a positive multiple of 4 KiB and a qualifying mapping, then the SSE helper applies its address constraints. The existing implementation can fall back to staging. Qualification and completion behavior need separate checks for any new topology.

## Historical observations

The December 12 qualification compared the same module, single Gen2 ×8 card and XRE 4.33.0. For one 8 MiB copy per condition, PD0→PD1 direct/staging took about 0.526/2.902 ms and PD1→PD0 about 0.629/2.916 ms. Every copy checked source/destination data and guards. The older November 64 MB acceptance used a different test boundary. These samples do not establish a universal crossover size, host-link bandwidth or safety after timeout. See [evidence](evidence/peer-20261212.csv).
