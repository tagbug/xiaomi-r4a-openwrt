# Privacy, Security & Continuous Maintenance Model

## What Is Strictly Excluded

This public repository intentionally excludes:
- Stock firmware backups, `nvram` dumps, `bdata`, and `factory` RF calibration blobs
- Serial numbers, MAC addresses, router IDs, and device credentials
- Local filesystem paths, LAN topology, internal hostnames, and SSH keys/tokens

`./scripts/verify.sh` enforces a static privacy sanity scan before builds and CI artifacts are uploaded.

## Default Post-Flash Hardening

Fresh OpenWrt builds ship without a root password. Before connecting the router to an untrusted network:
1. Set a strong `root` password via SSH or LuCI.
2. Configure your regulatory domain (`country`), timezone, and NTP servers.
3. Configure WPA2 (or WPA3 where supported by your wireless driver) with strong unique passphrases.

## Continuous Security Sync

Because `realtek/rtl8197f` is not yet merged in official mainline OpenWrt:
- `versions.sh` pins exact commits for `openwrt/openwrt`, `feed/packages`, `project/luci`, and the `rtl819x` base overlay.
- `.github/workflows/sync-upstream.yml` checks weekly for new upstream commits (defaulting to `--feeds-only` for lower-risk userspace CVE bumps) and invokes `build-rd05.yml` once via `workflow_call`: green `--feeds-only` builds auto-merge to `main` (`[skip ci]`) and publish the new Release directly without wasting a second build, while failures, merge conflicts, or full `openwrt/openwrt` core bumps leave `main` untouched and open a PR for review.
- `.github/workflows/build-rd05.yml` rebuilds and verifies `cs6c`, SquashFS, size bounds, `fwtool` metadata, `SHA256SUMS`, and `manifest.json`, then publishes immutable GitHub Releases (no self-hosted `apk` feed or signing-key secret needed).
- Built images include `/usr/bin/rd05-update` to check, SHA-256 verify, and apply `sysupgrade.bin` directly from the latest GitHub Release.
- Out-of-tree kernel drivers (`rtl819x-eth`, `rtl8192fe`) still require manual review and hardware testing when advancing major Linux kernel versions.
