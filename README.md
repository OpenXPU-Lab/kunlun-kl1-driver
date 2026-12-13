# kunlun-kl1-driver

[简体中文](README.zh-CN.md)

This project extends the Linux driver for Kunlun KL1 with an optional SSE-DMA path between the two physical domains (PDs) of a K200. It lets a developer use the same peer-copy interface to compare a transfer through host memory with a direct transfer on the card.

[v0.1.1](https://github.com/OpenXPU-Lab/kunlun-kl1-driver/releases/tag/v0.1.1) · [Architecture](docs/architecture.md) · [Build and installation](docs/install.md) · [Reproduction](REPRODUCE.md)

## Where the patch fits

The vendor driver and XRE provide device access. [K2RT](https://github.com/OpenXPU-Lab/K2RT) can use that environment independently. Install this overlay when you need to study or use its peer-copy route. It applies to a compatible KL1 4.33.0-derived tree that already includes the S4/S6/S9 DMA interfaces.

```mermaid
flowchart TD
  A[Validated peer copy] --> B{Direct enabled and size eligible?}
  B -->|No| C[Host staging]
  B -->|Yes| D[Try on-card SSE-DMA]
  D -->|Helper returns an error| C
  D -->|Success| E[Return direct result]
```

In v0.1.1 the default is host staging. With Direct enabled, a positive multiple of 4 KiB passes the length gate. The SSE helper checks the device addresses. A successful API call can use either path, so the [reproduction guide](REPRODUCE.md) pairs each copy with its driver record and data checks.

## Start with the right environment

- **CPU only.** From the repository root, replay the [recorded transfers](docs/research/README.md) with Python 3. These checks use the bundled evidence.
- **Linux module.** The reference build used Ubuntu 22.04 x86-64, headers for `6.8.0-138-generic` and GCC 12. The [installation guide](docs/install.md) walks through the source check, build, maintenance window and rollback.

```sh
python3 -B scripts/replay_sse15.py evidence/sse15-pilot.json
python3 -IB scripts/replay_flow16_tail.py evidence/flow16-tail.json --self-test
```

## Inspect a patched system

```sh
cat /sys/module/kunlun/parameters/kl1_p2p_direct
```

`0` selects staging. `1` enables the direct attempt. On main, [SSE14](SSE14.md) studies completion polling and [Flow16](FLOW16.md) adds per-engine receipts for strict transfers. These experiments use separate builds and controls.

## License and contributions

The project uses [MIT](LICENSE) except for files marked [Apache-2.0](LICENSES/Apache-2.0.txt). The vendor base and SDK retain their own terms. See [NOTICE](NOTICE), [third-party notices](THIRD_PARTY_NOTICES.md) and the [contributor guide](CONTRIBUTING.md).
