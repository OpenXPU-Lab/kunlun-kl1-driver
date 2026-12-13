#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Rebuild the strict KL1 batch-receipt delta from an independently authorized source archive."""

from argparse import ArgumentParser
import gzip
from io import BytesIO
import json
from pathlib import Path
import tarfile

from prepare_sse14 import ARCHIVE_SHA, build as previous, digest, splice


PREFIX = "source/kunlun_module/kunlun/kl1/"
TAR_SHA = "5a48eedcb84645a395ddf83b21621960884376f07cbdae872f46b22794f5be6a"
PINS = {
    "xpu_drv.h": "c7f53abde46a99d13583187025fb70f6f14c573ce28aa56d5a89a31151a9e81e",
    "xpu_drv.c": "aa55f94278a17715561182b1997506539e9df6fb62803aba81f504845be9bfb9",
    "xpu_dma.c": "fecf901fba6890056505680f4d11554a9b4aefbdf5a8d1cec61e977b8d2a3730",
    "xpu_ioctl.c": "6bab8dc62dfa419e522232b20369b759d06e2d7575e79b2151075856374e43b8",
    "xpu_proc.c": "942229dbeabf6c6e1f285e0938b5fc70ae4c893ed85a9dfa65c8edef4fa93a6b",
}

PROC = b'''

static int xpu_proc_sse_peer16_show(struct seq_file *m, void *unused)
{
    struct xpu_pd *pd = m->private;
    struct xpu_ssedma *engine = &pd->ssedma;
    struct flow16_receipt result;
    bool unknown;

    if (!mutex_trylock(&engine->lock))
        return -EBUSY;
    result = engine->peer16;
    unknown = engine->completion_unknown;
    mutex_unlock(&engine->lock);
    seq_printf(m, "flow16 1 %u %u %u %llu %llu %llu %016llx\\n",
               pd->devfile_id, kl1_p2p_strict16, unknown,
               (unsigned long long)result.attempted, (unsigned long long)result.completed,
               (unsigned long long)result.bytes, (unsigned long long)result.digest);
    return 0;
}
DEFINE_SEQ_OPEN(sse_peer16);
'''

START = b'''
    if (kl1_p2p_strict16 &&
        (src_xpd->ssedma.completion_unknown || !flow16_start(&src_xpd->ssedma.peer16, sz))) {
        mutex_unlock(&src_xpd->ssedma.lock);
        return -EIO;
    }'''

FINISH = b'''    if (kl1_p2p_strict16 && !ret)
        flow16_finish(&src_xpd->ssedma.peer16, src_addr, dst_addr, sz);
'''

PARAM = b'''#include <linux/moduleparam.h>
'''

# Restrict the opt-in study to the existing, qualified two-domain aperture.
# The width bound keeps the established 4 KiB to 128 KiB shape contract.
ELIGIBILITY = b'''static bool flow16_extent(u64 address, u64 size, unsigned int domain)
{
    u64 base = (2ULL + 4ULL * domain) << 32;
    return !(address & 4095) && address >= base && address - base < (1ULL << 32) &&
           size <= (1ULL << 32) - (address - base);
}

'''


def edit(name, raw):
    if digest(raw) != PINS[name]:
        raise ValueError("unreviewed Flow16 predecessor: " + name)
    if name == "xpu_drv.h":
        changes = ((1509, 1509, b'#include "k2rt_flow16_receipt.h"\n'),
                   (7419, 7419, b"extern bool kl1_p2p_strict16;\n\n"),
                   (7553, 7553, b"    struct flow16_receipt peer16;\n"))
    elif name == "xpu_drv.c":
        # In the predecessor proc entries become visible before SSE initialization.
        changes = ((8751, 8751, raw[9042:9249] + b"    flow16_init(&xpd->ssedma.peer16);\n\n"),
                   (9042, 9249, b""))
    elif name == "xpu_dma.c":
        changes = ((33862, 33862, START), (33949, 33949, FINISH))
    elif name == "xpu_proc.c":
        changes = ((11509, 11509, PROC), (12159, 12159, b"\n    XPU_RO_PROC_ENTRY(sse_peer16),"),
                   (12656, 12660, b'!strcmp(entry->name, "sse_peer16") ? 0400 : 0666'))
    else:
        log = b"\n".join(b"    " + line for line in raw[39140:39312].split(b"\n") if line) + b"\n"
        changes = (
            (1394, 1394, PARAM),
            (36740, 36740, b'''bool kl1_p2p_strict16;
module_param(kl1_p2p_strict16, bool, 0444);
MODULE_PARM_DESC(kl1_p2p_strict16, "Use strict registered KL1 SSE peer completion (default off)");

''' + ELIGIBILITY),
            (37193, 37193, b'''    const bool strict = kl1_p2p_strict16;
    const bool direct = READ_ONCE(kl1_p2p_direct);
    const bool stub = READ_ONCE(kl1_p2p_stub);

'''),
            (38280, 38300, b'''    if (strict &&
        (!direct || stub || src_devid > 1 || dst_devid > 1 ||
         args.size < 4096 || args.size > 131072 || (args.size & 4095) ||
         !flow16_extent(args.src, args.size, src_devid) ||
         !flow16_extent(args.dest, args.size, dst_devid)))
        return -EINVAL;
    if (stub'''),
            (38705, 38719, b"direct"),
            (39140, 39312, b"            if (!strict)\n" + log),
        )
    return splice(raw, changes)


def build(authorized):
    source = previous(authorized)
    if digest(source) != ARCHIVE_SHA:
        raise ValueError("Flow16 predecessor archive identity")
    output = BytesIO()
    sources = {}
    header = Path(__file__).with_name("flow16_receipt.h").read_bytes()
    with tarfile.open(fileobj=BytesIO(source), mode="r:gz") as initial, \
         tarfile.open(fileobj=output, mode="w", format=tarfile.PAX_FORMAT) as candidate:
        for entry in initial:
            leaf = entry.name.removeprefix(PREFIX)
            body = initial.extractfile(entry).read()
            if leaf in PINS:
                old = digest(body)
                body = edit(leaf, body)
                sources[leaf] = [old, digest(body)]
                entry.size = len(body)
            candidate.addfile(entry, BytesIO(body))
        if set(sources) != set(PINS):
            raise ValueError("Flow16 source file inventory")
        entry = tarfile.TarInfo(PREFIX + "k2rt_flow16_receipt.h")
        entry.mode = 0o644
        entry.size = len(header)
        candidate.addfile(entry, BytesIO(header))
    unpacked = output.getvalue()
    if digest(unpacked) != TAR_SHA:
        raise ValueError("Flow16 reconstructed source and metadata differ")
    sealed = gzip.compress(unpacked, compresslevel=9, mtime=0)
    identity = dict(predecessor_archive_sha256=ARCHIVE_SHA, archive_sha256=digest(sealed),
                    tar_sha256=TAR_SHA, receipt_header_sha256=digest(header), files=sources)
    return sealed, identity


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("authorized_archive", type=Path)
    cli.add_argument("--output", type=Path, help="write a fresh private staging archive")
    args = cli.parse_args()
    sealed, identity = build(args.authorized_archive.read_bytes())
    if args.output:
        with args.output.open("xb") as stream:
            stream.write(sealed)
    print(json.dumps(identity, indent=2))


if __name__ == "__main__":
    main()
