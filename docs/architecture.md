# KL1 peer-copy architecture

The K200 exposes two physical domains on one board. Each owns its allocations and execution queues. A peer copy takes a source buffer owned by one domain and a destination owned by the other. The caller keeps both allocations live through completion.

## The boundary between software layers

| Layer | Responsibility |
|---|---|
| Application or [K2RT transport](https://github.com/OpenXPU-Lab/K2RT/tree/main/runtime/transport) | Choose placement, establish the data dependency and decide when the consumer may run. |
| Vendor XRE and Linux driver | Resolve the device pair and submit the peer request. The driver owns the hardware transfer. XDNN supplies higher-level operators on paths that use it. |
| Optional v0.1.1 overlay | Add a policy switch and try the existing SSE-DMA helper for eligible requests in the peer ioctl. |

The driver routes copies. A domain-local compute kernel still needs a local view of its input. A successful peer transfer establishes the contents of a destination buffer, without granting the consumer a general pointer into peer memory.

## Follow one copy through v0.1.1

1. [kl_main.c.diff](../patch/kl_main.c.diff) defines the integer module parameter `kl1_p2p_direct`, initially zero. [xpu_drv.h.diff](../patch/xpu_drv.h.diff) exposes it to the handler. The separate `kl1_dma_direct` parameter governs a host DMA path.
2. [xpu_ioctl.c.diff](../patch/xpu_ioctl.c.diff) adds a branch before the existing staging call. After the base driver's peer checks, a request with Direct enabled, positive size and length divisible by 4096 enters this branch. The debug stub must be off for real measurements.
3. The handler calls `dma_device_to_device_p2p` with the original device addresses. The destination already carries the domain offset. The helper applies its address constraints.
4. On helper success the driver logs the direct route and returns the result to userspace. On helper error it logs the failure and continues to `kl1_dma_peer_to_peer`. An ineligible request takes that staged path immediately.

For example, a valid 8 MiB request passes the length test. The switch alone cannot tell which engine completed it. Use the [measurement protocol](../REPRODUCE.md) to match the driver record with source, destination and guard checks. For elapsed time use the measured API interval. The direct branch assigns the helper's `direct_cycles` value to `args.time_ns`.

## Completion policies on main

| Build | Behavior after a direct attempt | Evidence |
|---|---|---|
| [Released overlay](../RELEASE.md) | A helper error allows staging. | [Direct and staged copies](../evidence/peer-20261212.csv) |
| [SSE14](../SSE14.md) | Bounds the initial polling phase. An uncertain completion latches the engine and the direct ioctl returns an error. | [Polling comparison](../evidence/sse15-pilot.json) |
| [Flow16](../FLOW16.md) | A strict transfer must meet the 4–128 KiB profile. Each source engine records attempts, completions, bytes and an ordered fingerprint. | [Bidirectional tail study](../evidence/flow16-tail.json) |

The experimental builds start from an already patched source baseline. Use the matching generator and verification procedure from each study. A timeout leaves the transfer state uncertain. Preserve the affected resources until recovery confirms the engine is idle.

[Installation](install.md) · [Research index](research/README.md) · [Project overview](../README.md)
