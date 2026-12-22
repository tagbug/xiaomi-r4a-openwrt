# Xiaomi Mi Router 4A Gigabit Edition (`RD05`) — Hardware Notes

This document summarizes **generic** hardware facts for the `RD05` revision. No unit-specific serial numbers, MAC addresses, or dumps are stored in this repository.

## Identifying `RD05` vs MediaTek `R4A`

Always verify the live hardware/model before flashing:
- Stock web API `/cgi-bin/luci/api/xqsystem/init_info` reports `"hardware":"RD05"` and `"model":"xiaomi.router.rd05"`.
- Serial console (`ttyS0 @ 0x18147000`, `115200 8N1`) reports `MIPS 24Kc` (Realtek `RTL8197FH-VG`), PCIe `10ec:f812` (`RTL8812FE`), and stock kernel `Linux 4.4.176`.
- MediaTek `MT7621` units (`R4A` Gigabit v1/v2) use `ramips/mt7621` official OpenWrt releases instead.

## Components

| Subsystem | Hardware |
|---|---|
| SoC | Realtek `RTL8197FH-VG` (MIPS 24Kc, 1 GHz, integrated 2.4 GHz `RTL8197G` 2×2 802.11n) |
| 5 GHz Wi-Fi | Realtek `RTL8812FE` (PCIe `10ec:f812`, 2×2 802.11ac) |
| Switch | Realtek `RTL8367D` (`0x6642` / `0x0030`, SMI: `SCK=H0/56`, `SDA=G7/55`, `RST=H2/58`) |
| RAM | 128 MiB |
| Flash | 16 MiB SPI NOR |
| LEDs (active-low) | `amber:wan` (GPIO 33/E1), `blue:wan` (GPIO 34/E2), `amber:status` (GPIO 35/E3), `blue:status` (GPIO 36/E4) |
| Reset button | GPIO 54 (G6, active-low) |
| UART | `115200 8N1` (stock firmware ships with `uart_en=0`) |

## Switch Port Mapping (`RTL8367D`)

| Switch Port | Logical Role |
|---|---|
| Port `0` | `LAN1` |
| Port `1` | `LAN2` |
| Port `2` | `WAN` |
| Port `7` | CPU (`EXT1` RGMII to SoC P0, internal VLANs `9`=LAN / `8`=WAN FID 1) |

## Flash Partition Layout (16 MiB SPI NOR)

| Offset | Size | Name | Access | Contents |
|---|---|---|---|---|
| `0x000000` | `0x020000` | `boot` | `read-only` | Stock `bootmiwifi` bootloader |
| `0x020000` | `0x010000` | `nvram` | `read-only` | CRC32 U-Boot environment (device MACs, boot flags) |
| `0x030000` | `0x010000` | `bdata` | `read-only` | Board metadata |
| `0x040000` | `0x010000` | `factory` | `read-only` | `H601` RF calibration (64 KiB) |
| `0x050000` | `0x010000` | `crash` | `read-only` | Crash log area |
| `0x060000` | `0x2f0000` | `kernel` | writable | `cs6c` 16-byte header + LZMA self-extracting kernel (`0x80cf0000`) |
| `0x350000` | `0x530000` | `rootfs` | writable | SquashFS root filesystem |
| `0x880000` | `0x780000` | `rootfs_data` | writable | JFFS2 overlay (`7.5 MiB`) |
