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

# 7. Collect artifacts & checksums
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
say "Artifacts ready in ${OUT_DIR}"
ls -lh "${OUT_DIR}"
