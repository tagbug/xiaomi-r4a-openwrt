#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Wrap a raw LZMA loader binary in the 16-byte Realtek/Xiaomi cs6c header.

Layout verified against stock RD05 bootmiwifi firmware images:
  offset 0..3   : 4-byte ASCII signature ("cs6c")
  offset 4..7   : big-endian load/start address (0x80cf0000)
  offset 8..11  : big-endian flash burn address (0x00060000)
  offset 12..15 : big-endian payload length (including 2-byte checksum)
  body          : payload [+ 0x00 pad if odd length] + BE16 complement checksum

The 16-bit big-endian sum over body[0:len] equals 0x0000.
"""
import argparse
import struct
from pathlib import Path


def sum16_be(data: bytes) -> int:
    total = 0
    for i in range(0, len(data), 2):
        hi = data[i]
        lo = data[i + 1] if i + 1 < len(data) else 0
        total = (total + ((hi << 8) | lo)) & 0xFFFF
    return total


def wrap_cs6c(payload: bytes, signature: bytes, start_addr: int, burn_addr: int) -> bytes:
    if len(signature) != 4:
        raise ValueError("signature must be exactly 4 bytes")
    body = bytearray(payload)
    if len(body) % 2 != 0:
        body.append(0)
    chk = (-sum16_be(bytes(body))) & 0xFFFF
    body.extend(struct.pack(">H", chk))
    assert sum16_be(bytes(body)) == 0, "checksum self-check failed"
    hdr = struct.pack(">4sIII", signature, start_addr, burn_addr, len(body))
    return hdr + bytes(body)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--signature", default="cs6c")
    ap.add_argument("--start-addr", type=lambda s: int(s, 0), default=0x80CF0000)
    ap.add_argument("--burn-addr", type=lambda s: int(s, 0), default=0x00060000)
    ap.add_argument("--max-size", type=lambda s: int(s, 0), default=0x2F0000)
    ap.add_argument("input")
    ap.add_argument("output")
    args = ap.parse_args()

    raw = Path(args.input).read_bytes()
    out = wrap_cs6c(raw, args.signature.encode("ascii"), args.start_addr, args.burn_addr)
    if len(out) > args.max_size:
        raise SystemExit(f"ERROR: cs6c kernel image {len(out)} > max {args.max_size}")
    Path(args.output).write_bytes(out)


if __name__ == "__main__":
    main()
