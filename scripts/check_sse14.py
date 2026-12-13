#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compile the pinned, locally reconstructed SSE routines against a CPU MMIO model."""

from argparse import ArgumentParser
from io import BytesIO
from pathlib import Path
import os
import subprocess
import tarfile
from tempfile import TemporaryDirectory

import prepare_sse14 as source


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def reject(call, message):
    try:
        call()
    except ValueError as error:
        check(message in str(error), f"unexpected failure: {error}")
        return
    raise ValueError("an invalid input was accepted")


def fixture(raw):
    check(len(raw) > 32, "source archive is truncated")
    reject(lambda: source.build(raw[:-1]), "separately authorized source archive")
    regular = source.inputs(raw)
    for name in source.PINS:
        _, original = regular[source.KL1 + name]
        mutated = bytes([original[0] ^ 1]) + original[1:]
        reject(lambda: source.rewrite(name, mutated), "original source digest")

    with tarfile.open(fileobj=BytesIO(source.build(raw)), mode="r:gz") as archive:
        def read(name):
            return archive.extractfile("source/" + source.KL1 + name).read()

        ioctl = read("xpu_ioctl.c")
        entered = ioctl.index(b"/* An error after entering SSE")
        hold = ioctl.index(b"return direct_ret;", entered)
        staging = ioctl.index(b"kl1_dma_peer_to_peer(", hold)
        check(entered < hold < staging, "uncertain direct must return before staging")
        owner = read("xpu_drv.c")
        reset = b"completion_unknown = false;"
        check(owner.count(reset) == 1, "hold latch clears outside owner initialization")
        check(owner.rindex(b"mutex_init(", 0, owner.index(reset)) < owner.index(reset),
              "missing owner lock initialization")
        hw = read("xpu_hw.c")
        start = hw.index(b"#define DMA_KT_GM2GM")
        end = hw.index(b"static inline u32 __read_xpu_token", start)
        return hw[start:end]


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("authorized_archive", type=Path)
    cli.add_argument("--cc", default=os.environ.get("CC", "cc"))
    args = cli.parse_args()
    local_routines = fixture(args.authorized_archive.read_bytes())
    test_source = Path(__file__).resolve().with_name("sse14_host.c")
    with TemporaryDirectory(prefix="kl1-sse14-host-") as temporary:
        directory = Path(temporary)
        (directory / "reviewed_sse14.inc").write_bytes(local_routines)
        binary = directory / "completion-model"
        subprocess.run([args.cc, "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-pthread", "-I", str(directory), str(test_source), "-o", str(binary)],
                       check=True, timeout=45)
        subprocess.run([str(binary)], check=True, timeout=15)
    print("PASS source pins, seven rejection controls and no staging after a Direct fault")


if __name__ == "__main__":
    main()
