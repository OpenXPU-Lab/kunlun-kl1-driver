# kunlun-kl1-driver

[简体中文](README.zh-CN.md)

Linux patches for Kunlun KL1 devices. On a K200, the driver can copy data between two physical domains (PDs) using the on-card SSE-DMA engine. [K2RT](https://github.com/OpenXPU-Lab/K2RT) plans transfers above this interface. The driver builds independently.

[v0.1.1](https://github.com/OpenXPU-Lab/kunlun-kl1-driver/releases/tag/v0.1.1) · [Architecture](docs/architecture.md) · [Reproduction](REPRODUCE.md) · [Research](docs/research/README.md)

## Copy paths

```mermaid
flowchart LR
  A[Peer copy] --> B{Direct enabled and eligible?}
  B -->|Yes| C[On-card SSE-DMA]
  B -->|Default| D[Host staging]
```

The [three release patches](patch) keep host staging as the default. Direct copies require valid peer mappings and aligned, positive transfers in multiples of 4 KiB. On main, [bounded polling](SSE14.md) and [strict completion receipts](FLOW16.md) are separate opt-in experiments.

## Build and install

Prepare a clean KL1 4.33.0-derived source tree with the S4/S6/S9 DMA interfaces. The reference build used Ubuntu 22.04 x86-64, kernel headers for `6.8.0-138-generic` and GCC 12. Set `KL1_SOURCE_COPY` to the copy and check the [input hashes](REPRODUCE.md).

```bash
git -C "$KL1_SOURCE_COPY" apply --check -p1 "$PWD"/patch/*.diff
./scripts/apply.sh "$KL1_SOURCE_COPY"
./scripts/build.sh "$KL1_SOURCE_COPY"
find "$KL1_SOURCE_COPY" -name kunlun.ko
```

Set `KL1_MODULE` to the resulting module. In a maintenance window, close device sessions, retain a recovery module and run `sudo ./scripts/install.sh "$KL1_MODULE"`. [Installation and rollback](docs/install.md)

## Check the loaded policy

```bash
cat /sys/module/kunlun/parameters/kl1_p2p_direct
```

The default is off. To compare routes, record the selected path, completion and destination data using the [peer-copy procedure](REPRODUCE.md).

## License and contributions

Project patches and scripts use [MIT](LICENSE) unless marked [Apache-2.0](LICENSES/Apache-2.0.txt). The base driver and SDK have separate terms.

[NOTICE](NOTICE) · [Third-party notices](THIRD_PARTY_NOTICES.md) · [Contributing](CONTRIBUTING.md) · [OpenXPU-Lab](https://github.com/OpenXPU-Lab)
