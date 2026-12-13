# kunlun-kl1-driver

[English](README.md)

本项目为昆仑 KL1 的 Linux 驱动提供可选的板内 SSE-DMA 扩展。开发者可以通过同一个对端复制接口，对比 K200 两个物理域（PD）之间经主机内存中转与板内直接传输的行为。

[v0.1.1](https://github.com/OpenXPU-Lab/kunlun-kl1-driver/releases/tag/v0.1.1) · [架构](docs/architecture.md) · [构建与安装](docs/install.md) · [复现](REPRODUCE.md)

## 补丁的作用位置

原厂驱动与 XRE 提供设备访问能力，[K2RT](https://github.com/OpenXPU-Lab/K2RT) 可以直接使用这套环境。需要研究或使用本项目的对端复制路径时，再安装这组补丁。适用的基础源码是已包含 S4/S6/S9 DMA 接口的 KL1 4.33.0 衍生版本。

```mermaid
flowchart TD
  A[已通过检查的对端复制请求] --> B{已开启直传且长度符合要求？}
  B -->|否| C[主机中转]
  B -->|是| D[尝试板内 SSE-DMA]
  D -->|底层函数返回错误| C
  D -->|成功| E[返回直传结果]
```

v0.1.1 默认使用主机中转。开启直传后，长度为 4 KiB 正整数倍的请求通过长度检查，SSE 底层函数再校验设备地址。两种路径都可能返回成功，因此[复现指南](REPRODUCE.md)要求逐笔关联驱动记录和数据校验结果。

## 选择起点

- **仅使用 CPU。** 在仓库根目录用 Python 3 复算[已记录的传输](docs/research/README.md)。以下命令读取随仓库提供的证据。
- **构建 Linux 模块。** 参考环境为 Ubuntu 22.04 x86-64、`6.8.0-138-generic` 内核头文件和 GCC 12。[安装指南](docs/install.md)涵盖源码核对、编译、维护窗口和回退。

```sh
python3 -B scripts/replay_sse15.py evidence/sse15-pilot.json
python3 -IB scripts/replay_flow16_tail.py evidence/flow16-tail.json --self-test
```

## 查看已打补丁的系统

```sh
cat /sys/module/kunlun/parameters/kl1_p2p_direct
```

`0` 使用中转，`1` 允许尝试直传。主线的 [SSE14](SSE14.md) 研究完成轮询，[Flow16](FLOW16.md) 为严格传输增加逐引擎完成记录。两项实验各有独立的构建步骤与对照条件。

## 许可与贡献

项目采用 [MIT](LICENSE)，标有 [Apache-2.0](LICENSES/Apache-2.0.txt) 的文件按各自声明执行。原厂基础源码与 SDK 适用各自条款。参见 [NOTICE](NOTICE)、[第三方声明](THIRD_PARTY_NOTICES.md)和[贡献指南](CONTRIBUTING.md)。
