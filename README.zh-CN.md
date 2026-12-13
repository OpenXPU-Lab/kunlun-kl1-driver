# kunlun-kl1-driver

[English](README.md)

昆仑 KL1 的 Linux 驱动补丁。K200 可通过板内 SSE-DMA 在两个物理域（PD）之间搬移数据。[K2RT](https://github.com/OpenXPU-Lab/K2RT) 在此接口之上规划传输，驱动可独立构建。

[v0.1.1](https://github.com/OpenXPU-Lab/kunlun-kl1-driver/releases/tag/v0.1.1) · [架构](docs/architecture.md) · [复现](REPRODUCE.md) · [研究](docs/research/README.md)

## 传输路径

```mermaid
flowchart LR
  A[Peer copy] --> B{Direct enabled and eligible?}
  B -->|Yes| C[On-card SSE-DMA]
  B -->|Default| D[Host staging]
```

[三个发布补丁](patch)默认使用主机中转。直传要求有效的对端映射，传输长度为 4 KiB 的正整数倍且满足对齐要求。主线的[有界轮询](SSE14.md)和[严格完成记录](FLOW16.md)是独立可选的实验路径。

## 构建与安装

准备一份含 S4/S6/S9 DMA 接口的 KL1 4.33.0 衍生源码副本。参考环境为 Ubuntu 22.04 x86-64、`6.8.0-138-generic` 内核头文件和 GCC 12。将 `KL1_SOURCE_COPY` 指向干净副本，核对[输入哈希](REPRODUCE.md)。

```bash
git -C "$KL1_SOURCE_COPY" apply --check -p1 "$PWD"/patch/*.diff
./scripts/apply.sh "$KL1_SOURCE_COPY"
./scripts/build.sh "$KL1_SOURCE_COPY"
find "$KL1_SOURCE_COPY" -name kunlun.ko
```

将 `KL1_MODULE` 指向构建出的模块。在维护窗口内关闭设备会话、保留回退模块后，运行 `sudo ./scripts/install.sh "$KL1_MODULE"`。[安装与回退](docs/install.md)

## 查看已加载策略

```bash
cat /sys/module/kunlun/parameters/kl1_p2p_direct
```

默认关闭直传。对比路径时，按[对端复制流程](REPRODUCE.md)记录实际路径、完成状态和目标数据。

## 许可与贡献

项目补丁与脚本使用 [MIT](LICENSE)，标注 [Apache-2.0](LICENSES/Apache-2.0.txt) 的文件按其声明执行。基础驱动与 SDK 各有独立条款。

[NOTICE](NOTICE) · [第三方声明](THIRD_PARTY_NOTICES.md) · [贡献指南](CONTRIBUTING.md) · [OpenXPU-Lab](https://github.com/OpenXPU-Lab)
