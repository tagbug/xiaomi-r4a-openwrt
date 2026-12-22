#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# Offline verification gate for RD05 OpenWrt build artifacts & repo privacy.

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_DIR="${1:-${HERE}/out}"

say() { printf '[verify] %s\n' "$*"; }

# 1. Generic privacy & secret hygiene scan (never hardcode personal values here)
say "Checking repository files for accidental paths, private keys, tokens, or MACs..."
if grep -rnE --exclude="verify.sh" --exclude-dir=__pycache__ --exclude="*.pyc" '(/home/[A-Za-z0-9_.-]+/|/Users/[A-Za-z0-9_.-]+/|BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|[0-9A-Fa-f]{2}(:[0-9A-Fa-f]{2}){5})' \
	"${HERE}/README.md" "${HERE}/versions.sh" "${HERE}/docs" "${HERE}/rd05" "${HERE}/scripts" "${HERE}/.github" 2>/dev/null; then
	echo "ERROR: privacy/secret hygiene check matched a forbidden pattern!" >&2
	exit 1
fi
say "Privacy check passed"

# 2. Verify Python syntax of helper scripts
python3 -m py_compile \
	"${HERE}/rd05/scripts/rd05_cs6c_header.py" \
	"${HERE}/rd05/scripts/rd05_full_image.py" \
	"${HERE}/scripts/apply_rd05_overlay.py"
say "Python syntax check passed"

# 3. If build artifacts exist, validate cs6c, sum16, SquashFS, size bounds, and SHA256SUMS
KBIN="${OUT_DIR}/openwrt-rtl819x-rtl8197f-xiaomi_r4_rd05-squashfs-kernel-cs6c.bin"
RBIN="${OUT_DIR}/openwrt-rtl819x-rtl8197f-xiaomi_r4_rd05-squashfs-rootfs.bin"
SBIN="${OUT_DIR}/openwrt-rtl819x-rtl8197f-xiaomi_r4_rd05-squashfs-sysupgrade.bin"

if [ ! -f "${KBIN}" ] || [ ! -f "${RBIN}" ] || [ ! -f "${SBIN}" ]; then
	say "No built images in ${OUT_DIR}; skipping binary artifact gates."
	exit 0
fi

python3 - "${KBIN}" "${RBIN}" "${SBIN}" <<'PY'
import struct, sys
from pathlib import Path

k = Path(sys.argv[1]).read_bytes()
r = Path(sys.argv[2]).read_bytes()
s = Path(sys.argv[3]).read_bytes()

assert k[:4] == b"cs6c", f"kernel bad magic: {k[:4]!r}"
sig, start, burn, length = struct.unpack(">4sIII", k[:16])
assert start == 0x80CF0000, f"bad start addr: 0x{start:08x}"
assert burn == 0x00060000, f"bad burn addr: 0x{burn:08x}"
assert length <= len(k) - 16, f"truncated payload: {length} > {len(k)-16}"
body = k[16:16 + length]
s16 = sum((body[i] << 8) | (body[i + 1] if i + 1 < len(body) else 0) for i in range(0, len(body), 2)) & 0xFFFF
assert s16 == 0, f"cs6c sum16 != 0 (got 0x{s16:04x})"
assert len(k) <= 0x2F0000, f"kernel exceeds 0x2f0000: {len(k)}"

assert r[:4] in (b"hsqs", b"sqsh"), f"rootfs bad magic: {r[:4]!r}"
assert len(r) <= 0x530000, f"rootfs exceeds 0x530000: {len(r)}"

assert s[:4] == b"cs6c", f"sysupgrade bad magic: {s[:4]!r}"
assert s[0x2F0000:0x2F0004] in (b"hsqs", b"sqsh"), "sysupgrade missing SquashFS at 0x2f0000"
assert b"xiaomi,r4-rd05" in s[-4096:] or b"xiaomi_r4_rd05" in s[-4096:], "sysupgrade missing fwtool metadata"

print(f"kernel-cs6c : {len(k):>9} B  start=0x{start:08x} burn=0x{burn:08x} sum16=0x0000 OK")
print(f"rootfs      : {len(r):>9} B  magic={r[:4]!r} OK")
print(f"sysupgrade  : {len(s):>9} B  metadata OK")
PY

if [ -f "${OUT_DIR}/SHA256SUMS" ]; then
	(cd "${OUT_DIR}" && sha256sum -c SHA256SUMS)
fi
if [ -f "${OUT_DIR}/manifest.json" ]; then
	python3 - "${OUT_DIR}" <<'PY'
import hashlib, json, sys
from pathlib import Path

out = Path(sys.argv[1])
m = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
assert m["device"] == "xiaomi,r4-rd05", f"unexpected device: {m['device']!r}"
for key in ("kernel", "rootfs", "sysupgrade"):
    item = m[key]
    p = out / item["file"]
    assert p.is_file(), f"manifest asset missing: {p}"
    data = p.read_bytes()
    assert len(data) == item["size"], f"{key} size mismatch: {len(data)} != {item['size']}"
    sha = hashlib.sha256(data).hexdigest()
    assert sha == item["sha256"], f"{key} sha256 mismatch: {sha} != {item['sha256']}"
print(f"manifest.json: OK (tag={m['release_tag']}, kernel={m['kernel_version']})")
PY
fi
say "All artifact verification gates passed"
