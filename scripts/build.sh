#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# Reproducible OpenWrt (Linux 6.18 / apk) builder for Xiaomi R4A Gigabit (RD05).
#
# Usage:
#   ./scripts/build.sh [build_dir]
#
# Environment overrides:
#   JOBS=<n>             parallel build jobs (default: nproc)
#   SKIP_BUILD=1         stop after config/overlay preparation (fast dry check)
#   OPENWRT_CACHE_DIR    optional persistent dl/ cache dir

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=../versions.sh
source "${HERE}/versions.sh"

BUILD_DIR="${1:-${HERE}/build/openwrt}"
BASE_DIR="${HERE}/build/rtl819x-base"
OUT_DIR="${HERE}/out"
JOBS="${JOBS:-$(nproc 2>/dev/null || echo 2)}"

say() { printf '\n=== %s ===\n' "$*"; }

mkdir -p "${HERE}/build" "${OUT_DIR}"

# 1. Fetch pinned OpenWrt upstream tree
if [ ! -d "${BUILD_DIR}/.git" ]; then
	say "Cloning OpenWrt (${OPENWRT_COMMIT})"
	git clone --filter=blob:none "${OPENWRT_URL}" "${BUILD_DIR}"
fi
git -C "${BUILD_DIR}" fetch --depth=1 origin "${OPENWRT_COMMIT}" 2>/dev/null || git -C "${BUILD_DIR}" fetch origin "${OPENWRT_COMMIT}"
git -C "${BUILD_DIR}" checkout -q "${OPENWRT_COMMIT}"

# 2. Fetch pinned rtl819x (Linux 6.18) base overlay
if [ ! -d "${BASE_DIR}/.git" ]; then
	say "Cloning rtl819x base overlay (${RTL819X_BASE_COMMIT})"
	git clone --filter=blob:none "${RTL819X_BASE_URL}" "${BASE_DIR}"
fi
git -C "${BASE_DIR}" fetch --depth=1 origin "${RTL819X_BASE_COMMIT}" 2>/dev/null || git -C "${BASE_DIR}" fetch origin "${RTL819X_BASE_COMMIT}"
git -C "${BASE_DIR}" checkout -q "${RTL819X_BASE_COMMIT}"

# 3. Compute overlay fingerprint so updates re-apply cleanly while preserving build cache
STAMP="$( (
	find "${HERE}/rd05" -type f -print0 | sort -z | xargs -0 sha256sum
	sha256sum "${HERE}/versions.sh" "${HERE}/scripts/apply_rd05_overlay.py"
) | sha256sum | awk '{print $1}' )"

STAMP_FILE="${BUILD_DIR}/.rd05-applied"
if [ ! -f "${STAMP_FILE}" ] || [ "$(cat "${STAMP_FILE}")" != "${OPENWRT_COMMIT}:${RTL819X_BASE_COMMIT}:${STAMP}" ]; then
	say "Applying rtl819x base overlay + RD05 board overlay"
	git -C "${BUILD_DIR}" reset --hard -q HEAD
	git -C "${BUILD_DIR}" clean -fdq
	cp -a "${BASE_DIR}/openwrt/." "${BUILD_DIR}/"
	git -C "${BUILD_DIR}" apply "${BASE_DIR}/openwrt-upstream.patch"
	python3 "${HERE}/scripts/apply_rd05_overlay.py" "${HERE}" "${BUILD_DIR}"
	echo "${OPENWRT_COMMIT}:${RTL819X_BASE_COMMIT}:${STAMP}" > "${STAMP_FILE}"
else
	say "Overlay unchanged — keeping cached build state"
fi

# 4. Reuse persistent dl/ cache if provided
if [ -n "${OPENWRT_CACHE_DIR:-}" ]; then
	mkdir -p "${OPENWRT_CACHE_DIR}"
	if [ ! -L "${BUILD_DIR}/dl" ]; then
		rm -rf "${BUILD_DIR}/dl"
		ln -s "${OPENWRT_CACHE_DIR}" "${BUILD_DIR}/dl"
	fi
fi

# 5. Pin feeds & configure
cd "${BUILD_DIR}"
cat > feeds.conf <<EOF
src-git packages ${FEED_PACKAGES_URL}^${FEED_PACKAGES_COMMIT}
src-git luci ${FEED_LUCI_URL}^${FEED_LUCI_COMMIT}
EOF
./scripts/feeds update -a
./scripts/feeds install -a

cp "${HERE}/rd05/config/rd05.diffconfig" .config
make defconfig

# 5b. Stamp immutable build identity (and optional GitHub Release update repo)
SOURCE_COMMIT="${SOURCE_COMMIT:-$(git -C "${HERE}" rev-parse --short=12 HEAD 2>/dev/null || echo local)}"
BUILT_AT="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
RELEASE_TAG="${RELEASE_TAG:-r$(date -u +%Y%m%d)-${SOURCE_COMMIT:0:7}}"
UPDATE_REPO="${UPDATE_REPO:-}"

mkdir -p "${BUILD_DIR}/files/etc"
cat > "${BUILD_DIR}/files/etc/rd05-build-info" <<EOF
RELEASE_TAG=${RELEASE_TAG}
SOURCE_COMMIT=${SOURCE_COMMIT}
BUILT_AT=${BUILT_AT}
OPENWRT_COMMIT=${OPENWRT_COMMIT:0:12}
FEED_PACKAGES_COMMIT=${FEED_PACKAGES_COMMIT:0:12}
FEED_LUCI_COMMIT=${FEED_LUCI_COMMIT:0:12}
RTL819X_BASE_COMMIT=${RTL819X_BASE_COMMIT:0:12}
EOF
if [ -n "${UPDATE_REPO}" ]; then
	cat > "${BUILD_DIR}/files/etc/rd05-update.conf" <<EOF
UPDATE_REPO=${UPDATE_REPO}
EOF
else
	rm -f "${BUILD_DIR}/files/etc/rd05-update.conf"
fi

if [ "${SKIP_BUILD:-0}" = "1" ]; then
	say "SKIP_BUILD=1 — preparation complete"
	exit 0
fi

# 6. Download & build
say "Building with -j${JOBS}"
make -j"${JOBS}" download
if ! make -j"${JOBS}"; then
	echo "Parallel build failed; retrying single-threaded with V=s for diagnostics..." >&2
	make -j1 V=s
fi

# 7. Collect artifacts, checksums, and Release manifest.json
TARGET_OUT="${BUILD_DIR}/bin/targets/rtl819x/rtl8197f"
rm -f "${OUT_DIR}"/*
for f in \
	openwrt-rtl819x-rtl8197f-xiaomi_r4_rd05-squashfs-kernel-cs6c.bin \
	openwrt-rtl819x-rtl8197f-xiaomi_r4_rd05-squashfs-rootfs.bin \
	openwrt-rtl819x-rtl8197f-xiaomi_r4_rd05-squashfs-sysupgrade.bin; do
	if [ -f "${TARGET_OUT}/${f}" ]; then
		cp -v "${TARGET_OUT}/${f}" "${OUT_DIR}/"
	fi
done
if [ -d "${TARGET_OUT}/packages" ]; then
	mkdir -p "${OUT_DIR}/packages"
	cp -a "${TARGET_OUT}/packages/." "${OUT_DIR}/packages/"
fi
(cd "${OUT_DIR}" && sha256sum openwrt-rtl819x-rtl8197f-xiaomi_r4_rd05-*.bin > SHA256SUMS)

KVER="$(ls "${OUT_DIR}/packages"/kernel-*.apk 2>/dev/null | head -n1 | sed -n 's|.*/kernel-\([0-9.]*\).*|\1|p' || true)"
OWRT_REV="$(git -C "${BUILD_DIR}" describe --always 2>/dev/null || echo "${OPENWRT_COMMIT:0:12}")"
python3 - "${OUT_DIR}" "${RELEASE_TAG}" "${SOURCE_COMMIT}" "${BUILT_AT}" "${OWRT_REV}" "${KVER:-unknown}" \
	"${OPENWRT_COMMIT:0:12}" "${FEED_PACKAGES_COMMIT:0:12}" "${FEED_LUCI_COMMIT:0:12}" "${RTL819X_BASE_COMMIT:0:12}" <<'PY'
import hashlib, json, sys
from pathlib import Path

out = Path(sys.argv[1])
tag, src_commit, built_at, owrt_rev, kver, owrt_c, pkg_c, luci_c, base_c = sys.argv[2:11]

def entry(name: str) -> dict:
    p = out / name
    return {
        "file": name,
        "size": p.stat().st_size,
        "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
    }

manifest = {
    "device": "xiaomi,r4-rd05",
    "release_tag": tag,
    "source_commit": src_commit,
    "built_at": built_at,
    "openwrt_revision": owrt_rev,
    "kernel_version": kver,
    "openwrt_commit": owrt_c,
    "feed_packages_commit": pkg_c,
    "feed_luci_commit": luci_c,
    "rtl819x_base_commit": base_c,
    "kernel": entry("openwrt-rtl819x-rtl8197f-xiaomi_r4_rd05-squashfs-kernel-cs6c.bin"),
    "rootfs": entry("openwrt-rtl819x-rtl8197f-xiaomi_r4_rd05-squashfs-rootfs.bin"),
    "sysupgrade": entry("openwrt-rtl819x-rtl8197f-xiaomi_r4_rd05-squashfs-sysupgrade.bin"),
}
(out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
PY
say "Artifacts ready in ${OUT_DIR}"
ls -lh "${OUT_DIR}"
