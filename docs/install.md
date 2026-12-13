# Build and install the KL1 driver patches

Use this procedure for the [v0.1.1 overlay](../RELEASE.md). Compiling prepares a module in a separate source tree. Loading the result changes the running kernel. If you only need the recorded CPU checks, use the [research guide](research/README.md).

## 1. Prepare the source and toolchain

Start from the patch repository root. Use a clean, disposable copy of the authorized KL1 4.33.0-derived source with S4/S6/S9 already present. The [three input hashes](../REPRODUCE.md#source-baseline) identify the tested pre-overlay revision. For the separate post-overlay builds follow [SSE14](../SSE14.md) or [Flow16](../FLOW16.md).

The reference system used Ubuntu 22.04 x86-64, GCC 12 and kernel headers for `6.8.0-138-generic`. Install Git, GNU patch, make, kmod and the headers for your target kernel. On the target host, check the kernel and build directory.

```bash
uname -r
test -d "/lib/modules/$(uname -r)/build"
gcc-12 --version
export KL1_SOURCE_COPY=/path/to/clean/kl1-source
sha256sum "$KL1_SOURCE_COPY"/kunlun_module/kunlun/{kl_main.c,kl1/xpu_drv.h,kl1/xpu_ioctl.c}
```

## 2. Build without loading

Compare all three hashes. Check that every patch applies before running [apply.sh](../scripts/apply.sh), which edits the copy in place. Start again with a fresh copy if a patch only partially applies.

```bash
git -C "$KL1_SOURCE_COPY" apply --check -p1 "$PWD"/patch/*.diff &&
  bash scripts/apply.sh "$KL1_SOURCE_COPY" &&
  CC=gcc-12 bash scripts/build.sh "$KL1_SOURCE_COPY"
```

[build.sh](../scripts/build.sh) invokes the vendor makefile and prints the module location. Set `KL1_MODULE` to that file. The common location is shown below. Confirm that the module's version magic matches the intended kernel and its parameter list includes `kl1_p2p_direct`.

```bash
export KL1_MODULE="$KL1_SOURCE_COPY/kunlun_module/kunlun.ko"
sha256sum "$KL1_MODULE"
modinfo -F vermagic "$KL1_MODULE"
modinfo -p "$KL1_MODULE"
```

## 3. Load during a maintenance window

Reserve both domains and drain all device sessions. Establish an independent recovery path. Record the current module file, its hash and the original load options. Verify the on-disk module matches the one you intend to restore. Keep a separate known-good copy even if no module is currently loaded.

```bash
sudo bash scripts/install.sh "$KL1_MODULE"
lsmod | grep '^kunlun '
cat /sys/module/kunlun/parameters/kl1_p2p_direct
```

When `kunlun` is loaded, [install.sh](../scripts/install.sh) locates the installed file, copies it to a timestamped backup under `/var/tmp`, verifies the copy, unloads the module and calls `insmod` on the selected build. Save the printed backup path and hash. If the final load fails, follow the recovery steps below. This is a live module replacement for the current boot.

Expect `0` after a normal load. Verify that XRE enumerates the expected pair on one card before following the [peer-copy test](../REPRODUCE.md#device-reproduction).

## 4. Restore the original module

After all requests have retired and both domains are idle, run `sudo bash scripts/uninstall.sh`. The [script](../scripts/uninstall.sh) unloads the module and checks that it is gone. For an original module installed in the kernel module tree, verify its path and hash against the saved record, then reload it with `sudo modprobe kunlun` and the original options. For a separately managed uncompressed module, use the verified original file and its recorded load options with `insmod`.

Confirm the original parameters and XRE device enumeration before reopening sessions. For uncertain DMA completion use the recovery conditions in the corresponding [completion policy](architecture.md#completion-policies-on-main) before unloading.
