# v0.1.1 · KL1 driver patch and reproducibility

This is the source release of the existing three-patch, default-off KL1 SSE-DMA overlay. It adds an exact input manifest, installation and recovery guidance, four direction-and-path measurements and the file-level third-party license notices. The patch and script bytes match v0.1.0.

The validated device is one two-domain KL1 K200. The December 12 reference uses one 8 MiB observation per direction and copy path. Cross-card transfer and recovery after every possible fault remain outside this release. Supply a compatible KL1 4.33.0-derived driver tree and SDK under their own terms. See [REPRODUCE.md](REPRODUCE.md).

中文：本次保留原三份驱动补丁和默认关闭的 SSE-DMA 开关，补充输入身份、复现、回退和授权说明。发布面为同卡双 PD，另行研究的板内多流与 L3 路径按各自实验记录。
