# Third-party notices

The patch context is from three files of the compatible KL1 4.33.0-derived source baseline: `kunlun/kl_main.c`, `kunlun/kl1/xpu_drv.h` and `kunlun/kl1/xpu_ioctl.c`. The three source-file headers identify MIT. The ioctl file also retains its Baidu copyright line. The notices below apply to the excerpts from those files. The Linux module, full driver source tree, user-space SDK and firmware are external dependencies with their respective terms.

Copyright (c) 2021-2022 KUNLUNXIN CORPORATION & AFFILIATES. All rights reserved.
Copyright 2018 Baidu Inc. All Rights Reserved.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.

The baseline includes the staging interfaces documented by [mobius/kunlun_k200](https://github.com/mobius/kunlun_k200). The independent OpenXPU-Lab overlay adds a guarded, default-off direct branch. Full upstream and community trees are obtained separately.
