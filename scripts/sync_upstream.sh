#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# Check (or bump) pinned upstream commits in versions.sh for security updates.
#
# Usage:
#   ./scripts/sync_upstream.sh --check
#   ./scripts/sync_upstream.sh --bump [--feeds-only]

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERS="${HERE}/versions.sh"
# shellcheck source=../versions.sh
source "${VERS}"

MODE="${1:---check}"
FEEDS_ONLY=0
if [ "${2:-}" = "--feeds-only" ]; then
	FEEDS_ONLY=1
fi

latest_commit() {
	local url="$1" ref="${2:-HEAD}"
	git ls-remote "${url}" "${ref}" | awk '{print $1}' | head -n1
}

CUR_OWRT="${OPENWRT_COMMIT}"
CUR_PKG="${FEED_PACKAGES_COMMIT}"
CUR_LUCI="${FEED_LUCI_COMMIT}"
CUR_BASE="${RTL819X_BASE_COMMIT}"

NEW_OWRT="$(latest_commit "${OPENWRT_URL}" "refs/heads/main")"
NEW_PKG="$(latest_commit "${FEED_PACKAGES_URL}" "refs/heads/master")"
NEW_LUCI="$(latest_commit "${FEED_LUCI_URL}" "refs/heads/master")"
NEW_BASE="$(latest_commit "${RTL819X_BASE_URL}" "refs/heads/main")"

CHANGED=0
report() {
	local name="$1" cur="$2" new="$3"
	if [ "${cur}" = "${new}" ]; then
		printf '  %-20s %s (up-to-date)\n' "${name}" "${cur:0:12}"
	else
		printf '  %-20s %s -> %s (UPDATE)\n' "${name}" "${cur:0:12}" "${new:0:12}"
		CHANGED=1
	fi
}

echo "Checking upstream commits:"
report "openwrt/openwrt" "${CUR_OWRT}" "${NEW_OWRT}"
report "feed/packages" "${CUR_PKG}" "${NEW_PKG}"
report "project/luci" "${CUR_LUCI}" "${NEW_LUCI}"
report "rtl819x-base" "${CUR_BASE}" "${NEW_BASE}"

if [ "${MODE}" = "--check" ]; then
	if [ -n "${GITHUB_OUTPUT:-}" ]; then
		echo "has_updates=$([ "${CHANGED}" -eq 1 ] && echo true || echo false)" >> "${GITHUB_OUTPUT}"
	fi
	exit 0
fi

if [ "${MODE}" = "--bump" ]; then
	if [ "${FEEDS_ONLY}" -eq 0 ]; then
		sed -i "s/^OPENWRT_COMMIT=.*/OPENWRT_COMMIT=${NEW_OWRT}/" "${VERS}"
		sed -i "s/^RTL819X_BASE_COMMIT=.*/RTL819X_BASE_COMMIT=${NEW_BASE}/" "${VERS}"
	fi
	sed -i "s/^FEED_PACKAGES_COMMIT=.*/FEED_PACKAGES_COMMIT=${NEW_PKG}/" "${VERS}"
	sed -i "s/^FEED_LUCI_COMMIT=.*/FEED_LUCI_COMMIT=${NEW_LUCI}/" "${VERS}"
	echo "Updated ${VERS}"
fi
