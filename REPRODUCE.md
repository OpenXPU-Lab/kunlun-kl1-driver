# Reproduce same-card KL1 peer copies

Use this protocol to identify the route a copy took, check its contents and time the API call. For the module build, installation and recovery, follow the [installation guide](docs/install.md).

## Source baseline

The released patches target a KL1 4.33.0-derived tree with S4/S6/S9 staging and pinned-DMA interfaces. Obtain the base tree and XRE through an authorized source and check [NOTICE](NOTICE) for the file-level grants.

The following input bytes passed an offline `git apply --check` against the three released patches. A different source tree requires its own dry run and build.

| Source at the driver root | SHA-256 |
| --- | --- |
| `kunlun_module/kunlun/kl_main.c` | `46de4a7bd7c3f421e3eb80e451445439087e81b60ca9da432afd167a6e07655f` |
| `kunlun_module/kunlun/kl1/xpu_drv.h` | `e9e0a60b4b09ebd0a63a287ae7706c1e4df0c543451cc3c40b4453cbd7db7160` |
| `kunlun_module/kunlun/kl1/xpu_ioctl.c` | `a9a90f95a6a3db77b5b35643b319126c0ade58749d6cdef9b9b81e7366798404` |

The archived build used Ubuntu 22.04 x86-64, kernel headers for `6.8.0-138-generic` and GCC 12. Record the patch revision (`git rev-parse HEAD`), input hashes, compiler, headers and final module hash. The November installation exercise used a different build environment from the earlier performance test. Compare module identities and behavior separately.

## Device reproduction

Use a maintenance window with an independent recovery path. Verify that both XRE ordinals belong to one physical KL1 card, that the driver and XRE match, and that device sessions are idle. The default remains `kl1_p2p_direct=0`. Record the initial switch value and module identity for [restoration](docs/install.md#4-restore-the-original-module).

1. Allocate separate source and destination buffers in their owning PDs. Add guard regions and use different deterministic payloads in the two directions.
2. Compare default staging and opt-in direct. In the reserved window, set `/sys/module/kunlun/parameters/kl1_p2p_direct` to `0` for staging and `1` for the direct attempt. Read back each setting before measuring. Test at least 4 KiB, 64 KiB and 8 MiB, then repeat the sizes relevant to your workload. Time the same synchronous API boundary in each mode.
3. Match the exact driver path to each copy through the direction, size and completion log. For v0.1.1, look for `P2P direct ok` on success and `fallback staging` after a failed direct attempt. Check the whole destination and both buffers' guards. Test the unchanged staging path with a valid request that misses the direct length gate.
4. Record transfer count, return status, latency and wall-clock denominator. Restore the original switch and confirm the queues, buffers and driver session retire. A timeout does not prove the DMA was cancelled.

This patch targets same-card PD-to-PD copies. The direct branch requires a positive multiple of 4 KiB and a qualifying mapping, then the SSE helper applies its address constraints. The existing implementation can fall back to staging. Qualification and completion behavior need separate checks for any new topology.

## Historical observations

The December 12 qualification compared the same module, single Gen2 ×8 card and XRE 4.33.0. For one 8 MiB copy per condition, PD0→PD1 direct/staging took about 0.526/2.902 ms and PD1→PD0 about 0.629/2.916 ms. Every copy checked source/destination data and guards. The older November 64 MB acceptance used a different test boundary. These samples do not establish a universal crossover size, host-link bandwidth or safety after timeout. See [evidence](evidence/peer-20261212.csv).
