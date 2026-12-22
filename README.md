# OpenWrt (Linux 6.18 / apk) for Xiaomi Mi Router 4A Gigabit Edition (RD05)

Reproducible OpenWrt build overlay, verification gates, and GitHub Actions CI for the **Xiaomi Mi Router 4A Gigabit Edition — Hardware Revision `RD05`** (`Realtek RTL8197FH-VG`, `RTL8367D` gigabit switch, `RTL8812FE` 5 GHz Wi-Fi, 128 MiB RAM, 16 MiB SPI NOR).

> **CRITICAL WARNING:** This repository is for the **Realtek `RD05` revision ONLY**. Do **not** flash `ramips/mt7621` images (`mi-router-4a-gigabit` v1/v2) or MT7621 Breed bootloaders onto `RD05`, and do **not** flash `RD05` images onto MT7621 units.

## Status

- **Architecture:** Clean overlay on pinned upstream `openwrt/openwrt` (Linux `6.18.41`, `apk 3.0.5` ecosystem), `feed/packages`, `project/luci`, and the `rtl819x` target from [`rastral-null/openwrt-ts7022`](https://github.com/rastral-null/openwrt-ts7022) / [`Elengal/openwrt-rx23302`](https://github.com/Elengal/openwrt-rx23302).
- **Hardware Verification Status (verified on `RD05`):**
  - Cold boot & UART console (`115200 8N1`), `RTL8367D` switch (`VLAN 9` LAN / `VLAN 8` WAN FID 1), `eth0` / `br-lan` (`192.168.1.1`) / `eth0.8` with unique factory MACs read from `nvram` (`ethaddr`, `ethaddr_wan`).
  - Dual-band Wi-Fi (`wlan0` 2.4 GHz `RTL8197G` & `wlan1` 5 GHz `RTL8812FE` PCIe `10ec:f812`) with factory MACs read from `nvram` (`wl1_macaddr`, `wl0_macaddr`) and safe first-boot defaults (`disabled=1`, `encryption=none`, no hardcoded weak PSK).
  - Persistent `JFFS2` overlay (`7.5 MiB` total / `~7.1 MiB` free) verified across reboots, `zram0` swap (~60 MiB), LuCI web UI, SSH, and full end-to-end `sysupgrade -v -n` flashing.
  - Always keep a full verified backup of your stock partitions (`boot`, `nvram`, `bdata`, `factory`, `crash`) and UART recovery access (`115200 8N1`) before modifying flash.
- **Why not official mainline OpenWrt?** As of late 2026, `openwrt/openwrt` does not include the `realtek/rtl8197f` target. Pinning upstream OpenWrt & feeds in `versions.sh` lets userspace packages (e.g., `dropbear`, `dnsmasq`, `uhttpd`, `ubusd`, `mbedtls`, `luci`) track security fixes continuously while keeping the board delta minimal and auditable.

## Quick Start (Build Locally)

```bash
./scripts/sync_upstream.sh --check   # Check for newer upstream commits
./scripts/build.sh                   # Build images into out/
./scripts/verify.sh out              # Run privacy, syntax, cs6c, SquashFS & SHA-256 checks
```

Environment overrides:
- `JOBS=<n>`: parallel make jobs (default: `nproc`)
- `SKIP_BUILD=1`: apply overlays and run `make defconfig` only
- `OPENWRT_CACHE_DIR=/path/to/dl`: reuse a persistent OpenWrt download cache

## Output Artifacts (`out/`)

| File | Partition / Offset | Notes |
|---|---|---|
| `openwrt-rtl819x-rtl8197f-xiaomi_r4_rd05-squashfs-kernel-cs6c.bin` | `kernel` (`0x060000`, max `0x2f0000`) | Self-extracting LZMA kernel loader (`0x80cf0000`) with 16-byte `cs6c` header (`sum16=0x0000`) |
| `openwrt-rtl819x-rtl8197f-xiaomi_r4_rd05-squashfs-rootfs.bin` | `rootfs` (`0x350000`, max `0x530000`) | SquashFS image |
| `openwrt-rtl819x-rtl8197f-xiaomi_r4_rd05-squashfs-sysupgrade.bin` | `sysupgrade` (`0x060000+`) | Combined image (`kernel` padded to `0x2f0000` + `rootfs` + `fwtool` metadata) |
| `SHA256SUMS` / `manifest.json` | Release metadata | Checksums and machine-readable index for `rd05-update` |

## Updating From GitHub Releases (Immutable Firmware Model)

This repository intentionally publishes **immutable firmware Releases** (`sysupgrade.bin` + `SHA256SUMS` + `manifest.json`) instead of a custom `apk` package feed — eliminating signing-key secret management, GitHub Pages hosting, kernel/ABI mismatches, and `/overlay` fragmentation on 16 MiB flash.

Merging to `main` (or pushing a `v*` tag) triggers `.github/workflows/build-rd05.yml`, verifies all images, and updates the `latest` GitHub Release. `.github/workflows/sync-upstream.yml` checks weekly for upstream `packages`/`luci` updates, compiles & verifies them once via `workflow_call`, **auto-merges to `main` (`[skip ci]`) and publishes the new Release if green**, and only opens a PR for manual review when a build fails, conflicts, or bumps `openwrt/openwrt` core.

On a router built from CI (or configured with `/etc/rd05-update.conf`):

```sh
rd05-update --check       # Compare /etc/rd05-build-info against releases/latest/download/manifest.json
rd05-update --download    # Download and verify SHA-256 into /tmp/rd05-update/
rd05-update --apply       # Download, verify SHA-256, and run sysupgrade (keeping config)
```

## Repository Layout

```text
versions.sh                    Pinned upstream OpenWrt, feeds, and rtl819x base commits
rd05/dts/                      Board Device Tree (128 MiB RAM, LEDs, RTL8367D, 16 MiB partitions)
rd05/config/                   OpenWrt diffconfig (LuCI, apk feeds, ZRAM, optional VPN kmods)
rd05/scripts/                  cs6c header wrapper and full/sysupgrade image assembler
scripts/build.sh               Reproducible fetch, overlay, config, and build runner
scripts/apply_rd05_overlay.py  Deterministic overlay patcher (fails closed on upstream drift)
scripts/verify.sh              Offline privacy, syntax, cs6c/SquashFS, and checksum gate
scripts/sync_upstream.sh       Upstream commit checker / bumper for continuous security sync
.github/workflows/             GitHub Actions cloud build and weekly upstream sync workflows
docs/                          Hardware, flashing, and privacy/security documentation
```

## Documentation

- [Hardware & Partition Layout](docs/hardware.md)
- [Safe Flashing & Recovery Notes](docs/flashing.md)
- [Privacy, Security & Maintenance Model](docs/privacy-and-security.md)

## Credits

- [`tobyw121/Openwrt_RTL`](https://github.com/tobyw121/Openwrt_RTL) — foundational `rtl8197f` / `RD05` reverse engineering and DTS
- [`Elengal/openwrt-rx23302`](https://github.com/Elengal/openwrt-rx23302) — Linux `6.18` `rtl819x` port, `RTL8367D` `init-regs`, and `rtl8192fe` A-MSDU performance work
- [`rastral-null/openwrt-ts7022`](https://github.com/rastral-null/openwrt-ts7022) — `apk` feeds integration, ZRAM, and package modularization
- [`Et3rix/OpenWRT_RD05_Source`](https://github.com/Et3rix/OpenWRT_RD05_Source) — `RD05` OpenWrt 24.10 reference and silicon stability notes
- [`openwrt-xiaomi/xmir-patcher`](https://github.com/openwrt-xiaomi/xmir-patcher) — solderless stock SSH unlock tooling

## License

`GPL-2.0-only` — see [LICENSE](LICENSE).
