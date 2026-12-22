#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Assemble RD05 full/sysupgrade image: kernel (padded to 0x2f0000) + rootfs."""
import sys
from pathlib import Path

KERNEL_PART_SIZE = 0x2F0000  # 3,080,192 B (0x060000..0x350000)
ROOTFS_PART_SIZE = 0x530000  # 5,439,488 B (0x350000..0x880000)


def main() -> None:
    if len(sys.argv) != 4:
        raise SystemExit(f"Usage: {sys.argv[0]} <kernel-cs6c.bin> <rootfs.bin> <out.bin>")
    k = Path(sys.argv[1]).read_bytes()
    r = Path(sys.argv[2]).read_bytes()
    if k[:4] != b"cs6c":
        raise SystemExit(f"ERROR: kernel lacks cs6c magic (got {k[:4]!r})")
    if r[:4] not in (b"hsqs", b"sqsh"):
        raise SystemExit(f"ERROR: rootfs lacks SquashFS magic (got {r[:4]!r})")
    if len(k) > KERNEL_PART_SIZE:
        raise SystemExit(f"ERROR: kernel {len(k)} > {KERNEL_PART_SIZE}")
    if len(r) > ROOTFS_PART_SIZE:
        raise SystemExit(f"ERROR: rootfs {len(r)} > {ROOTFS_PART_SIZE}")
    out = k + b"\xff" * (KERNEL_PART_SIZE - len(k)) + r
    Path(sys.argv[3]).write_bytes(out)


if __name__ == "__main__":
    main()
