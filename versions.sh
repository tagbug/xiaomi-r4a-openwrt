# SPDX-License-Identifier: GPL-2.0-only
# Pinned upstream revisions for reproducible builds and continuous security sync.
# Run ./scripts/sync_upstream.sh --check to check for newer upstream commits.

# OpenWrt upstream (mainline Linux 6.18 + apk package ecosystem)
OPENWRT_URL=https://github.com/openwrt/openwrt.git
OPENWRT_COMMIT=82e2e4f492d58b5b6afaf5b55d8286c58da9c224

# Official OpenWrt feeds
FEED_PACKAGES_URL=https://git.openwrt.org/feed/packages.git
FEED_PACKAGES_COMMIT=712ee13a837449fd91b5279048303d3a790d691b

FEED_LUCI_URL=https://git.openwrt.org/project/luci.git
FEED_LUCI_COMMIT=4c0a4eda5ea17f9e81fc860366d7d04ce3c21b8e

# Base rtl819x (Linux 6.18) target overlay with RTL8367D + RTL8812FE + apk feeds
RTL819X_BASE_URL=https://github.com/rastral-null/openwrt-ts7022.git
RTL819X_BASE_COMMIT=ac3debffc148f6e986d90aa6bb17bd9c53ac6fe9
