#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Apply the Xiaomi R4A Gigabit (RD05) board overlay onto an openwrt + rtl819x tree.

Every replacement asserts the exact upstream anchor exists so upstream drift
fails loudly instead of silently producing a broken image.
"""
import shutil
import stat
import sys
from pathlib import Path


def replace_once(path: Path, old: str, new: str) -> None:
    txt = path.read_text(encoding="utf-8")
    count = txt.count(old)
    if count != 1:
        raise RuntimeError(f"{path}: expected anchor exactly once, found {count}:\n{old!r}")
    path.write_text(txt.replace(old, new, 1), encoding="utf-8")


def chmod_x(path: Path) -> None:
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(f"Usage: {sys.argv[0]} <repo_root> <openwrt_build_dir>")
    repo = Path(sys.argv[1]).resolve()
    owrt = Path(sys.argv[2]).resolve()
    tgt = owrt / "target/linux/rtl819x"

    # 1. Copy DTS and helper image scripts
    shutil.copy2(repo / "rd05/dts/rtl8197f_xiaomi_rd05.dts", tgt / "dts/rtl8197f_xiaomi_rd05.dts")
    for s in ("rd05_cs6c_header.py", "rd05_full_image.py"):
        dst = owrt / "scripts" / s
        shutil.copy2(repo / "rd05/scripts" / s, dst)
        chmod_x(dst)

    # 2. Copy RD05-only LED config
    leds_dir = tgt / "base-files/etc/board.d"
    leds_dir.mkdir(parents=True, exist_ok=True)
    rd05_leds = leds_dir / "01_leds"
    if not rd05_leds.exists():
        rd05_leds.write_text(
            """#!/bin/sh
. /lib/functions/uci-defaults.sh
board_config_update
case "$(board_name)" in
xiaomi,r4-rd05)
\tucidef_set_led_netdev "wan" "WAN" "blue:wan" "eth0.8" "link tx rx"
\t;;
esac
board_config_flush
exit 0
""",
            encoding="utf-8",
        )
        chmod_x(rd05_leds)

    # 3. Extend target/linux/rtl819x/image/Makefile with cs6c & rd05-full helpers
    img_mk = tgt / "image/Makefile"
    replace_once(
        img_mk,
        "LZMA_TEXT_START_MAIN\t:= 0x81000000",
        "LZMA_TEXT_START_MAIN\t:= 0x81000000\n"
        "RD05_LZMA_TEXT_START\t:= 0x80cf0000",
    )
    replace_once(
        img_mk,
        "\t\tLZMA_TEXT_START=$(if $(findstring initramfs,$(notdir $@)),$(LZMA_TEXT_START_INITRAMFS),$(LZMA_TEXT_START_MAIN)) \\\n"
        "\t\tLOADADDR=0x80000000 \\",
        "\t\tLZMA_TEXT_START=$(if $(findstring initramfs,$(notdir $@)),$(LZMA_TEXT_START_INITRAMFS),$(if $(filter xiaomi_r4_rd05,$(DEVICE_NAME)),$(RD05_LZMA_TEXT_START),$(LZMA_TEXT_START_MAIN))) \\\n"
        "\t\tLOADADDR=0x80000000 \\",
    )
    replace_once(
        img_mk,
        "include $(SUBTARGET).mk",
        """define Build/rd05-cs6c
\tpython3 $(TOPDIR)/scripts/rd05_cs6c_header.py \\
\t\t--signature cs6c \\
\t\t--start-addr $(RD05_LZMA_TEXT_START) \\
\t\t--burn-addr 0x00060000 \\
\t\t--max-size 0x2f0000 \\
\t\t$@ $@.new && mv $@.new $@ || rm -f $@.new
endef

define Build/rd05-full
\tpython3 $(TOPDIR)/scripts/rd05_full_image.py $(IMAGE_KERNEL) $(IMAGE_ROOTFS) $@
endef

include $(SUBTARGET).mk""",
    )

    # 4. Append Device/xiaomi_r4_rd05 to target/linux/rtl819x/image/rtl8197f.mk
    dev_mk = tgt / "image/rtl8197f.mk"
    dev_mk.write_text(
        dev_mk.read_text(encoding="utf-8")
        + """
define Device/xiaomi_r4_rd05
  SOC := rtl8197f
  DEVICE_VENDOR := Xiaomi
  DEVICE_MODEL := Mi Router 4A Gigabit (RD05)
  DEVICE_DTS := rtl8197f_xiaomi_rd05
  CMDLINE := console=ttyS0,115200n8 lpj=5000000 rootfstype=squashfs,jffs2 clk_ignore_unused
  IMAGE_SIZE := 8384k
  KERNEL_SIZE := 3080192
  ROOTFS_SIZE := 5439488
  KERNEL := kernel-bin | append-dtb | lzma | loader-cmdline-compile | rd05-cs6c
  KERNEL_INITRAMFS := kernel-bin | append-dtb | lzma | loader-cmdline-compile
  SUPPORTED_DEVICES += xiaomi,r4-rd05
  DEVICE_PACKAGES += ip-full ethtool
  IMAGES := sysupgrade.bin kernel-cs6c.bin rootfs.bin
  IMAGE/kernel-cs6c.bin := append-kernel
  IMAGE/rootfs.bin := append-rootfs | pad-rootfs
  IMAGE/sysupgrade.bin := rd05-full | append-metadata
endef
TARGET_DEVICES += xiaomi_r4_rd05
""",
        encoding="utf-8",
    )

    # 5. Add RD05 switch layout in 02_network (LAN1=P0, LAN2=P1, WAN=P2, CPU=P7)
    net_sh = tgt / "base-files/etc/board.d/02_network"
    replace_once(
        net_sh,
        'ucidef_add_switch "switch0" \\\n'
        '\t"1:lan" "2:lan" "3:lan" "4:lan" "0:wan" "6t@eth0"',
        'case "$(board_name)" in\n'
        'xiaomi,r4-rd05)\n'
        '\tucidef_add_switch "switch0" \\\n'
        '\t\t"0:lan" "1:lan" "2:wan" "7t@eth0"\n'
        '\t;;\n'
        '*)\n'
        '\tucidef_add_switch "switch0" \\\n'
        '\t\t"1:lan" "2:lan" "3:lan" "4:lan" "0:wan" "6t@eth0"\n'
        '\t;;\n'
        'esac',
    )

    # 6. Enable VLAN 9/8 renumbering and auto wifi-config on xiaomi,r4-rd05
    for rel in (
        "base-files/etc/uci-defaults/06_switch_vlan_ids",
        "base-files/etc/uci-defaults/08-wireless-config",
    ):
        replace_once(
            tgt / rel,
            "\telectra,rx23302|transerv,ts7022) ;;",
            "\telectra,rx23302|transerv,ts7022|xiaomi,r4-rd05) ;;",
        )

    # 6b. Set Ethernet LAN/WAN MAC addresses from stock nvram on xiaomi,r4-rd05
    #     (RD05's factory H601 header holds generic placeholder MACs, while the
    #     unique per-device ethaddr/ethaddr_wan values live in nvram).
    rd05_mac = tgt / "base-files/etc/uci-defaults/07_rd05_macaddr"
    rd05_mac.write_text(
        """#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
. /lib/functions.sh

[ "$(board_name)" = "xiaomi,r4-rd05" ] || exit 0

nvram_get() {
\tlocal mtd
\tmtd=$(grep -m1 '"nvram"' /proc/mtd | cut -d: -f1)
\t[ -n "$mtd" ] || return 1
\tdd if="/dev/$mtd" bs=1 skip=4 2>/dev/null | tr '\\0' '\\n' | sed -n "s/^${1}=//p" | head -n1
}

is_mac() {
\tcase "$1" in
\t\t[0-9a-fA-F][0-9a-fA-F]:[0-9a-fA-F][0-9a-fA-F]:[0-9a-fA-F][0-9a-fA-F]:[0-9a-fA-F][0-9a-fA-F]:[0-9a-fA-F][0-9a-fA-F]:[0-9a-fA-F][0-9a-fA-F]) return 0 ;;
\t\t*) return 1 ;;
\tesac
}

lan_mac=$(nvram_get ethaddr | tr 'A-F' 'a-f')
wan_mac=$(nvram_get ethaddr_wan | tr 'A-F' 'a-f')
changed=0

if is_mac "$lan_mac"; then
\tuci -q set network.dev_eth0=device
\tuci -q set network.dev_eth0.name='eth0'
\tuci -q set network.dev_eth0.macaddr="$lan_mac"
\tfor sec in $(uci -q show network | sed -n 's/^network\\.\\([^.=]*\\)=device$/\\1/p'); do
\t\t[ "$(uci -q get network."$sec".name)" = "br-lan" ] || continue
\t\tuci -q set network."$sec".macaddr="$lan_mac"
\tdone
\tchanged=1
fi

if is_mac "$wan_mac"; then
\tuci -q set network.dev_wan=device
\tuci -q set network.dev_wan.name='eth0.8'
\tuci -q set network.dev_wan.macaddr="$wan_mac"
\tchanged=1
fi

[ "$changed" = "1" ] && uci commit network
exit 0
""",
        encoding="utf-8",
    )
    chmod_x(rd05_mac)

    # 6c. Use safe OpenWrt Wi-Fi defaults on xiaomi,r4-rd05 (disabled, no weak
    #     hardcoded PSK or foreign country/SSID inherited from TS-7022).
    wifi_detect = tgt / "base-files/lib/wifi/rtl8192cd.sh"
    replace_once(
        wifi_detect,
        "\t\tif rtl8192cd_is_5g \"$dev\"; then\n"
        "\t\t\tband=5g; channel=36; htmode=VHT80; ssid=TS-7022-5G\n"
        "\t\telse\n"
        "\t\t\tband=2g; channel=1; htmode=HT20; ssid=TS-7022\n"
        "\t\tfi\n\n"
        "\t\tuci -q batch <<-EOF\n"
        "\t\t\tset wireless.radio${devidx}=wifi-device\n"
        "\t\t\tset wireless.radio${devidx}.type=rtl8192cd\n"
        "\t\t\tset wireless.radio${devidx}.ifname=${dev}\n"
        "\t\t\tset wireless.radio${devidx}.band=${band}\n"
        "\t\t\tset wireless.radio${devidx}.channel=${channel}\n"
        "\t\t\tset wireless.radio${devidx}.htmode=${htmode}\n"
        "\t\t\tset wireless.radio${devidx}.country=RU\n"
        "\t\t\tset wireless.radio${devidx}.disabled=0\n"
        "\t\t\tset wireless.default_radio${devidx}=wifi-iface\n"
        "\t\t\tset wireless.default_radio${devidx}.device=radio${devidx}\n"
        "\t\t\tset wireless.default_radio${devidx}.network=lan\n"
        "\t\t\tset wireless.default_radio${devidx}.mode=ap\n"
        "\t\t\tset wireless.default_radio${devidx}.ssid=${ssid}\n"
        "\t\t\tset wireless.default_radio${devidx}.encryption=psk2+ccmp\n"
        "\t\t\tset wireless.default_radio${devidx}.key=1234567890\n"
        "EOF",
        "\t\tif [ \"$(board_name 2>/dev/null)\" = \"xiaomi,r4-rd05\" ]; then\n"
        "\t\t\tif rtl8192cd_is_5g \"$dev\"; then\n"
        "\t\t\t\tband=5g; channel=36; htmode=VHT80; ssid=OpenWrt-5G\n"
        "\t\t\telse\n"
        "\t\t\t\tband=2g; channel=1; htmode=HT20; ssid=OpenWrt\n"
        "\t\t\tfi\n"
        "\t\t\tuci -q batch <<-EOF\n"
        "\t\t\t\tset wireless.radio${devidx}=wifi-device\n"
        "\t\t\t\tset wireless.radio${devidx}.type=rtl8192cd\n"
        "\t\t\t\tset wireless.radio${devidx}.ifname=${dev}\n"
        "\t\t\t\tset wireless.radio${devidx}.band=${band}\n"
        "\t\t\t\tset wireless.radio${devidx}.channel=${channel}\n"
        "\t\t\t\tset wireless.radio${devidx}.htmode=${htmode}\n"
        "\t\t\t\tset wireless.radio${devidx}.disabled=1\n"
        "\t\t\t\tset wireless.default_radio${devidx}=wifi-iface\n"
        "\t\t\t\tset wireless.default_radio${devidx}.device=radio${devidx}\n"
        "\t\t\t\tset wireless.default_radio${devidx}.network=lan\n"
        "\t\t\t\tset wireless.default_radio${devidx}.mode=ap\n"
        "\t\t\t\tset wireless.default_radio${devidx}.ssid=${ssid}\n"
        "\t\t\t\tset wireless.default_radio${devidx}.encryption=none\n"
        "EOF\n"
        "\t\telse\n"
        "\t\t\tif rtl8192cd_is_5g \"$dev\"; then\n"
        "\t\t\t\tband=5g; channel=36; htmode=VHT80; ssid=TS-7022-5G\n"
        "\t\t\telse\n"
        "\t\t\t\tband=2g; channel=1; htmode=HT20; ssid=TS-7022\n"
        "\t\t\tfi\n"
        "\t\t\tuci -q batch <<-EOF\n"
        "\t\t\t\tset wireless.radio${devidx}=wifi-device\n"
        "\t\t\t\tset wireless.radio${devidx}.type=rtl8192cd\n"
        "\t\t\t\tset wireless.radio${devidx}.ifname=${dev}\n"
        "\t\t\t\tset wireless.radio${devidx}.band=${band}\n"
        "\t\t\t\tset wireless.radio${devidx}.channel=${channel}\n"
        "\t\t\t\tset wireless.radio${devidx}.htmode=${htmode}\n"
        "\t\t\t\tset wireless.radio${devidx}.country=RU\n"
        "\t\t\t\tset wireless.radio${devidx}.disabled=0\n"
        "\t\t\t\tset wireless.default_radio${devidx}=wifi-iface\n"
        "\t\t\t\tset wireless.default_radio${devidx}.device=radio${devidx}\n"
        "\t\t\t\tset wireless.default_radio${devidx}.network=lan\n"
        "\t\t\t\tset wireless.default_radio${devidx}.mode=ap\n"
        "\t\t\t\tset wireless.default_radio${devidx}.ssid=${ssid}\n"
        "\t\t\t\tset wireless.default_radio${devidx}.encryption=psk2+ccmp\n"
        "\t\t\t\tset wireless.default_radio${devidx}.key=1234567890\n"
        "EOF\n"
        "\t\tfi",
    )

    # 6d. Install lightweight GitHub Release updater (rd05-update)
    upd_bin = tgt / "base-files/usr/bin/rd05-update"
    upd_bin.parent.mkdir(parents=True, exist_ok=True)
    upd_bin.write_text(
        """#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# Check, verify, and apply Xiaomi R4A Gigabit (RD05) OpenWrt sysupgrade releases.
#
# Usage:
#   rd05-update [--repo OWNER/REPO] [--check|--download|--apply [-n]]

set -eu

CONF="/etc/rd05-update.conf"
INFO="/etc/rd05-build-info"
[ -f "$CONF" ] && . "$CONF"
[ -f "$INFO" ] && . "$INFO"

REPO="${UPDATE_REPO:-}"
MODE="check"
SYSUPGRADE_ARGS=""
TMPDIR="/tmp/rd05-update"

while [ $# -gt 0 ]; do
\tcase "$1" in
\t\t--repo)
\t\t\tREPO="$2"
\t\t\tshift 2
\t\t\t;;
\t\t--check)
\t\t\tMODE="check"
\t\t\tshift
\t\t\t;;
\t\t--download)
\t\t\tMODE="download"
\t\t\tshift
\t\t\t;;
\t\t--apply)
\t\t\tMODE="apply"
\t\t\tshift
\t\t\t;;
\t\t-n)
\t\t\tSYSUPGRADE_ARGS="$SYSUPGRADE_ARGS -n"
\t\t\tshift
\t\t\t;;
\t\t-h|--help)
\t\t\techo "Usage: rd05-update [--repo OWNER/REPO] [--check|--download|--apply [-n]]"
\t\t\texit 0
\t\t\t;;
\t\t*)
\t\t\techo "Unknown option: $1" >&2
\t\t\texit 2
\t\t\t;;
\tesac
done

if [ -z "$REPO" ]; then
\techo "ERROR: update repo not configured (set UPDATE_REPO in $CONF or pass --repo OWNER/REPO)" >&2
\texit 1
fi

MANIFEST_URL="https://github.com/${REPO}/releases/latest/download/manifest.json"
mkdir -p "$TMPDIR"
MANIFEST="${TMPDIR}/manifest.json"

fetch() {
\tuclient-fetch -q -O "$2" "$1"
}

fetch "$MANIFEST_URL" "$MANIFEST"

CUR_TAG="${RELEASE_TAG:-unknown}"
CUR_OWRT="${OPENWRT_COMMIT:-unknown}"
CUR_PKG="${FEED_PACKAGES_COMMIT:-unknown}"
CUR_LUCI="${FEED_LUCI_COMMIT:-unknown}"

NEW_TAG="$(jsonfilter -i "$MANIFEST" -e '@.release_tag')"
NEW_OWRT="$(jsonfilter -i "$MANIFEST" -e '@.openwrt_commit')"
NEW_PKG="$(jsonfilter -i "$MANIFEST" -e '@.feed_packages_commit')"
NEW_LUCI="$(jsonfilter -i "$MANIFEST" -e '@.feed_luci_commit')"
NEW_KVER="$(jsonfilter -i "$MANIFEST" -e '@.kernel_version')"
ASSET="$(jsonfilter -i "$MANIFEST" -e '@.sysupgrade.file')"
EXPECT_SHA="$(jsonfilter -i "$MANIFEST" -e '@.sysupgrade.sha256')"

echo "Current: ${CUR_TAG} (openwrt=${CUR_OWRT}, pkg=${CUR_PKG}, luci=${CUR_LUCI})"
echo "Latest:  ${NEW_TAG} (kernel=${NEW_KVER}, openwrt=${NEW_OWRT}, pkg=${NEW_PKG}, luci=${NEW_LUCI})"

if [ "$MODE" = "check" ]; then
\tif [ "$CUR_TAG" = "$NEW_TAG" ] && [ "$CUR_OWRT" = "$NEW_OWRT" ] && [ "$CUR_PKG" = "$NEW_PKG" ] && [ "$CUR_LUCI" = "$NEW_LUCI" ]; then
\t\techo "Status:  up-to-date"
\telse
\t\techo "Status:  update available (${ASSET})"
\tfi
\texit 0
fi

IMG_URL="https://github.com/${REPO}/releases/download/${NEW_TAG}/${ASSET}"
IMG_PATH="${TMPDIR}/${ASSET}"

echo "Downloading ${IMG_URL} ..."
fetch "$IMG_URL" "$IMG_PATH"

GOT_SHA="$(sha256sum "$IMG_PATH" | awk '{print $1}')"
if [ "$GOT_SHA" != "$EXPECT_SHA" ]; then
\techo "ERROR: SHA-256 mismatch (got $GOT_SHA, expected $EXPECT_SHA)" >&2
\trm -f "$IMG_PATH"
\texit 1
fi
echo "SHA-256 verified: ${GOT_SHA}"

if [ "$MODE" = "download" ]; then
\techo "Saved to ${IMG_PATH}"
\texit 0
fi

echo "Running: sysupgrade ${SYSUPGRADE_ARGS} ${IMG_PATH}"
exec sysupgrade $SYSUPGRADE_ARGS "$IMG_PATH"
""",
        encoding="utf-8",
    )
    chmod_x(upd_bin)

    keep_d = tgt / "base-files/lib/upgrade/keep.d/rd05-update"
    keep_d.parent.mkdir(parents=True, exist_ok=True)
    keep_d.write_text("/etc/rd05-update.conf\n", encoding="utf-8")

    # 7. Add RD05 sysupgrade guard & partition layout in platform.sh
    plat_sh = tgt / "base-files/lib/upgrade/platform.sh"
    replace_once(
        plat_sh,
        "\ttranserv,ts7022)\n"
        "\t\tKERNEL_SIZE=$((0x240000))\n"
        "\t\tROOTFS_SIZE=$((0x390000))\n"
        '\t\tMAGIC="4b4d3730"\n'
        '\t\tSIG="KM70"\n'
        '\t\tMODEL="transerv_ts7022"\n'
        "\t\t;;",
        "\ttranserv,ts7022)\n"
        "\t\tKERNEL_SIZE=$((0x240000))\n"
        "\t\tROOTFS_SIZE=$((0x390000))\n"
        '\t\tMAGIC="4b4d3730"\n'
        '\t\tSIG="KM70"\n'
        '\t\tMODEL="transerv_ts7022"\n'
        "\t\t;;\n"
        "\txiaomi,r4-rd05)\n"
        "\t\tKERNEL_SIZE=$((0x2f0000))\n"
        "\t\tROOTFS_SIZE=$((0x530000))\n"
        '\t\tMAGIC="63733663"\n'
        '\t\tSIG="cs6c"\n'
        '\t\tMODEL="xiaomi_r4_rd05"\n'
        '\t\tBURN_ADDR="00060000"\n'
        "\t\t;;",
    )
    replace_once(
        plat_sh,
        '\tburn=$(dd if="$img" bs=1 skip=8 count=4 2>/dev/null | hexdump -v -n 4 -e \'1/1 "%02x"\')\n'
        '\t[ "$burn" = "00030000" ] || {\n'
        '\t\tv "Kernel burn address $burn is not 00030000 - wrong image."\n'
        "\t\treturn 1\n"
        "\t}",
        '\tburn=$(dd if="$img" bs=1 skip=8 count=4 2>/dev/null | hexdump -v -n 4 -e \'1/1 "%02x"\')\n'
        '\t[ "$burn" = "${BURN_ADDR:-00030000}" ] || {\n'
        '\t\tv "Kernel burn address $burn is not ${BURN_ADDR:-00030000} - wrong image."\n'
        "\t\treturn 1\n"
        "\t}",
    )

    # 8. Add RD05 factory H601 / nvram MAC lookup in rtl8192cd.sh
    wifi_sh = tgt / "base-files/lib/netifd/wireless/rtl8192cd.sh"
    replace_once(
        wifi_sh,
        'rtl_factory_mac() {\n'
        '\tlocal ifname="$1" mtd off\n'
        '\tcase "$ifname" in\n'
        '\t\twlan0) off=$((0x20013)) ;;\n'
        '\t\twlan1) off=$((0x209d6)) ;;\n'
        '\t\t*) return 1 ;;\n'
        '\tesac\n'
        '\tmtd=$(grep -m1 \'"boot"\' /proc/mtd | cut -d: -f1)\n'
        '\t[ -n "$mtd" ] || return 1\n'
        '\t[ "$(dd if="/dev/$mtd" bs=1 skip=$((0x20000)) count=4 2>/dev/null)" = "H601" ] || return 1\n'
        '\tdd if="/dev/$mtd" bs=1 skip="$off" count=6 2>/dev/null |\n'
        '\t\thexdump -v -e \'5/1 "%02x:" 1/1 "%02x"\'\n'
        '}',
        'rtl_factory_mac() {\n'
        '\tlocal ifname="$1" mtd off key mac\n'
        '\tif [ "$(board_name 2>/dev/null)" = "xiaomi,r4-rd05" ]; then\n'
        '\t\tcase "$ifname" in\n'
        '\t\t\twlan0) key="wl1_macaddr"; off=$((0x00013)) ;;\n'
        '\t\t\twlan1) key="wl0_macaddr"; off=$((0x009d6)) ;;\n'
        '\t\t\t*) return 1 ;;\n'
        '\t\tesac\n'
        '\t\tmtd=$(grep -m1 \'"nvram"\' /proc/mtd | cut -d: -f1)\n'
        '\t\tif [ -n "$mtd" ]; then\n'
        '\t\t\tmac=$(dd if="/dev/$mtd" bs=1 skip=4 2>/dev/null | tr \'\\0\' \'\\n\' | sed -n "s/^${key}=//p" | head -n1)\n'
        '\t\t\tcase "$mac" in\n'
        '\t\t\t\t??:??:??:??:??:??) echo "$mac" | tr \'A-F\' \'a-f\'; return 0 ;;\n'
        '\t\t\tesac\n'
        '\t\tfi\n'
        '\t\tmtd=$(grep -m1 \'"factory"\' /proc/mtd | cut -d: -f1)\n'
        '\t\t[ -n "$mtd" ] || return 1\n'
        '\t\t[ "$(dd if="/dev/$mtd" bs=1 count=4 2>/dev/null)" = "H601" ] || return 1\n'
        '\t\tdd if="/dev/$mtd" bs=1 skip="$off" count=6 2>/dev/null |\n'
        '\t\t\thexdump -v -e \'5/1 "%02x:" 1/1 "%02x"\'\n'
        '\t\treturn $?\n'
        '\tfi\n'
        '\tcase "$ifname" in\n'
        '\t\twlan0) off=$((0x20013)) ;;\n'
        '\t\twlan1) off=$((0x209d6)) ;;\n'
        '\t\t*) return 1 ;;\n'
        '\tesac\n'
        '\tmtd=$(grep -m1 \'"boot"\' /proc/mtd | cut -d: -f1)\n'
        '\t[ -n "$mtd" ] || return 1\n'
        '\t[ "$(dd if="/dev/$mtd" bs=1 skip=$((0x20000)) count=4 2>/dev/null)" = "H601" ] || return 1\n'
        '\tdd if="/dev/$mtd" bs=1 skip="$off" count=6 2>/dev/null |\n'
        '\t\thexdump -v -e \'5/1 "%02x:" 1/1 "%02x"\'\n'
        '}',
    )

    # 9. Patch RD05 switch port mapping in rtl819x_eth.c (LAN1=P0, LAN2=P1, WAN=P2)
    #    and encode FDB entries as (port + 1) so port 0 (LAN1) is not treated as empty.
    eth_c = tgt / "files-6.18/drivers/net/ethernet/rtl819x_eth.c"
    replace_once(
        eth_c,
        "#define RTL_WAN_GNEZDO\t\t0\t/* порт 8367 синего гнезда WAN */",
        "#define RTL_WAN_GNEZDO\t\t2\t/* RD05: RTL8367D port 2 is WAN */",
    )
    replace_once(
        eth_c,
        "#define RTL_ROUTER_WAN_DP\t0x01\t/* гнездо 0 */\n"
        "#define RTL_ROUTER_LAN_DP\t0x18\t/* гнёзда 3 и 4 (LAN1, LAN2) */",
        "#define RTL_ROUTER_WAN_DP\t0x04\t/* RD05: port 2 (WAN) */\n"
        "#define RTL_ROUTER_LAN_DP\t0x03\t/* RD05: ports 0 and 1 (LAN1, LAN2) */",
    )
    replace_once(
        eth_c,
        "\tif (e->port == port && ether_addr_equal(e->mac, mac))\n"
        "\t\treturn;\n"
        "\tether_addr_copy(e->mac, mac);\n"
        "\tWRITE_ONCE(e->port, port);",
        "\tif (e->port == port + 1 && ether_addr_equal(e->mac, mac))\n"
        "\t\treturn;\n"
        "\tether_addr_copy(e->mac, mac);\n"
        "\tWRITE_ONCE(e->port, port + 1);",
    )
    replace_once(
        eth_c,
        "\tif (port && !is_multicast_ether_addr(mac) && ether_addr_equal(e->mac, mac))\n"
        "\t\treturn BIT(port);",
        "\tif (port && !is_multicast_ether_addr(mac) && ether_addr_equal(e->mac, mac))\n"
        "\t\treturn BIT(port - 1);",
    )
    replace_once(
        eth_c,
        "\tif (port && port != RTL_WAN_GNEZDO && port <= 4 &&\n"
        "\t    ether_addr_equal(e->mac, mac))\n"
        "\t\treturn BIT(port);",
        "\tif (port && (port - 1) != RTL_WAN_GNEZDO && (port - 1) <= 4 &&\n"
        "\t    ether_addr_equal(e->mac, mac))\n"
        "\t\treturn BIT(port - 1);",
    )

    # Note: rx23302's mac_factory is already in RD05 DTS as partition@40000/nvmem-layout.
    print("RD05 overlay applied cleanly to", owrt)


if __name__ == "__main__":
    main()
