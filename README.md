# kunlun-kl1-driver

**Linux driver patches for Kunlun KL1, with opt-in on-card SSE-DMA between physical domains.**
[中文](#中文)

[OpenXPU-Lab](https://github.com/OpenXPU-Lab) · [K2RT](https://github.com/OpenXPU-Lab/K2RT) · [Research status / 研究状态](https://github.com/OpenXPU-Lab/.github/blob/main/research/k2rt-status.md) · [KL1 driver](https://github.com/OpenXPU-Lab/kunlun-kl1-driver) · [llama.cpp adapter](https://github.com/OpenXPU-Lab/llama.cpp-k200) · [vLLM adapter](https://github.com/OpenXPU-Lab/vllm-k200)

## Role and maintenance

This repository maintains the Linux integration and the driver-side copy path. K2RT owns device resources and scheduling above the driver. The llama.cpp and vLLM adapters can use their documented driver and SDK independently. The driver patch remains a standalone maintenance line. A wider K2RT transport integration will need its own correctness, completion and recovery contract.

## Released scope

The three patches add a default-off `kl1_p2p_direct` switch and select the existing SSE GM-to-GM helper for eligible same-card transfers. Requests must have valid peer mappings and a positive length divisible by 4 KiB. The helper also enforces its own alignment constraints. Driver staging is the default. Cross-card and later Kunlun generations have no release validation.

The input is a compatible **KL1 4.33.0-derived driver tree** with the S-series staged DMA interfaces. Use the exact baseline checks in [REPRODUCE.md](REPRODUCE.md). Ubuntu 22.04, kernel `6.8.0-138-generic`, kernel headers and GCC 12 were used for the archived rebuild.

## Build, use and reproduce

The [bounded Direct SSE experiment](SSE14.md) provides an optional, source-pinned implementation, an offline CPU check, and a separate Direct-only crossover dataset. The base build and install commands below continue to use the three released patches.

[Flow16](FLOW16.md) adds an opt-in strict completion and batch-receipt contract for the graph provider.

In a clean copy of the authorized base source, run the patch check and module build.

```bash
git -C "$KL1_SOURCE_COPY" apply --check -p1 "$PWD"/patch/*.diff
./scripts/apply.sh "$KL1_SOURCE_COPY"
./scripts/build.sh "$KL1_SOURCE_COPY"
```

For an authorized maintenance window, check device sessions and retain a recovery module before running `sudo ./scripts/install.sh "$KL1_MODULE"`. The module starts with `kl1_p2p_direct=0`. [REPRODUCE.md](REPRODUCE.md) covers the direct-versus-staging comparison, rollback and the data checks needed to establish an actual direct transfer.

**Archived same-card measurement.** For 8 MiB per call on the tested Gen2 ×8 platform, direct measured 15.95 and 13.34 GB/s in the two directions, versus about 2.9 GB/s with staging. Each condition has one API-wall observation with verified placement and guards. The organization [research status](https://github.com/OpenXPU-Lab/.github/blob/main/research/k2rt-status.md) tracks separate interconnect and L3 experiments. [Individual samples](evidence/peer-20261212.csv)

**Separate fabric research.** A later three-round experiment at 128 MiB per direction measured median HBM-to-HBM payload rates of 62.85 GB/s PD0→PD1, 80.69 GB/s PD1→PD0, and 107.53 GB/s aggregate duplex. It verified completion and both guards. Smaller HBM/L3 and L3/L3 samples established the tested paths under separate conditions. These observations are tracked independently of the released 8 MiB comparison and its default-off driver mode. [Fabric data and boundaries](https://github.com/OpenXPU-Lab/.github/blob/main/research/k2rt-status.md#december-12-interconnect-observations)

## Licensing

The project uses the [MIT License](LICENSE) except for files explicitly marked [Apache-2.0](LICENSES/Apache-2.0.txt). [NOTICE](NOTICE) and [third-party notices](THIRD_PARTY_NOTICES.md) identify the file-level terms for patch context. Obtain the compatible driver base and SDK separately.

## 中文

本仓库维护昆仑 KL1 的 Linux 驱动补丁。驱动负责模块装载及可验证的设备间拷贝，K2RT 在其上管理执行、所有权和多域放置。llama.cpp、vLLM 适配器仍可独立使用匹配的驱动与 SDK。本仓库继续单独维护，今后由 K2RT 通过明确的传输合同接入经验证的板内能力。

- **已发布路径**为同一物理卡内两 PD 的可选 SSE-DMA。默认使用 staging。直连要求长度为 4 KiB 的正整数倍，还须通过地址和映射检查。跨卡及其他代际尚无本发布验证。
- **安装与复现**使用合法取得的 4.33.0 派生驱动基线、对应内核 headers 和 GCC。先在隔离副本执行上面的只构建流程。安装、启停、回退和全量数据核对见 [复现说明](REPRODUCE.md)。
- **实测口径**为上表的 8 MiB 同卡双方向数据。近期板内互连与 L3 实验在 [K2RT 研究状态](https://github.com/OpenXPU-Lab/.github/blob/main/research/k2rt-status.md) 单独登记。
- **许可**默认 [MIT](LICENSE)，部分文件显式标注 [Apache-2.0](LICENSES/Apache-2.0.txt)。另见 [NOTICE](NOTICE) 与 [第三方声明](THIRD_PARTY_NOTICES.md)。
- **短轮询实验**提供独立的增量生成器、CPU 并发和故障测试、脱敏真机对照及回放脚本。见 [SSE14 实验](SSE14.md)。
