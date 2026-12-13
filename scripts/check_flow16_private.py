#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""CPU-test the exact strict ioctl and engine wrapper from an authorized archive."""

from argparse import ArgumentParser
from io import BytesIO
from pathlib import Path
import subprocess
import tarfile
from tempfile import TemporaryDirectory

from prepare_flow16 import PREFIX, build


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("authorized_archive", type=Path)
    cli.add_argument("--cc", default="cc")
    args = cli.parse_args()
    candidate, _ = build(args.authorized_archive.read_bytes())
    with tarfile.open(fileobj=BytesIO(candidate), mode="r:gz") as source:
        def read(name):
            return source.extractfile(PREFIX + name).read()

        contents = read("xpu_ioctl.c")
        start = contents.index(b"static bool flow16_extent(")
        end = contents.index(b"int ioctl_host_register_kl1(", start)
        ioctl = contents[start:end]
        contents = read("xpu_dma.c")
        start = contents.index(b"int dma_device_to_device_p2p(")
        end = contents.index(b"\n/*!", start)
        dma = contents[start:end]
    local = Path(__file__).resolve().parent
    with TemporaryDirectory(prefix="flow16-strict-host-") as stage:
        directory = Path(stage)
        include = directory / "flow16_private.inc"
        include.write_bytes(dma + b"\n" + ioctl)
        binary = directory / "flow16-strict-test"
        subprocess.run([args.cc, "-std=c11", "-Wall", "-Wextra", "-Werror", "-pthread",
                        "-I", str(directory), str(local / "test_flow16_private.c"), "-o", str(binary)],
                       check=True, timeout=60)
        subprocess.run([str(binary)], check=True, timeout=15)


if __name__ == "__main__":
    main()
