# SPDX-License-Identifier: GPL-2.0-only
# Pinned upstream revisions for reproducible builds and continuous security sync.
# Run ./scripts/sync_upstream.sh --check to check for newer upstream commits.

# OpenWrt upstream (mainline Linux 6.18 + apk package ecosystem)
OPENWRT_URL=https://github.com/openwrt/openwrt.git
OPENWRT_COMMIT=82e2e4f492d58b5b6afaf5b55d8286c58da9c224

# Official OpenWrt feeds
FEED_PACKAGES_URL=https://git.openwrt.org/feed/packages.git
FEED_PACKAGES_COMMIT=c003b32df9bd8b07305c74d234fab8ff9dad65a8

FEED_LUCI_URL=https://git.openwrt.org/project/luci.git
FEED_LUCI_COMMIT=e9b02e5a1ff68d3b64c14e07bf5ab9f177a3418a

# Base rtl819x (Linux 6.18) target overlay with RTL8367D + RTL8812FE + apk feeds
RTL819X_BASE_URL=https://github.com/rastral-null/openwrt-ts7022.git
RTL819X_BASE_COMMIT=ac3debffc148f6e986d90aa6bb17bd9c53ac6fe9
