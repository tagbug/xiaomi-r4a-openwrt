# Safe Flashing & Recovery Guide (`RD05`)

> Never write to `0x000000..0x05ffff` (`boot`, `nvram`, `bdata`, `factory`, `crash`). Always back up every stock partition offline before making any flash modification.

## 1. Back Up Stock Partitions

After unlocking temporary root SSH on stock firmware (e.g., using `openwrt-xiaomi/xmir-patcher` `connect6.py`), dump and checksum every partition (`mtd0..mtd7`):

```sh
for i in 0 1 2 3 4 5 6 7; do
  md5sum /dev/mtd${i}ro
  dd if=/dev/mtd${i}ro bs=65536 > "mtd${i}.bin"
done
```

Keep these backups **offline and private** (they contain unique device MACs and RF calibration).

## 2. Enable Recovery Flags Before First Flash

On stock firmware, enable UART and boot wait before touching `kernel`/`rootfs`:

```sh
nvram set uart_en=1
nvram set boot_wait=on
nvram set bootdelay=3
nvram set flag_boot_success=1
nvram set flag_try_sys1_failed=0
nvram set flag_try_sys2_failed=0
nvram commit
```

## 3. Initial Install From Stock (`kernel` + `rootfs` via RAM chroot)

1. Upload `kernel-cs6c.bin` and `rootfs.bin` to `/tmp` and verify SHA-256/MD5 checksums.
2. Stage a minimal RAM chroot (`/tmp/ramroot`) containing `/bin/busybox`, `/sbin/mtd`, shared libraries, and `rootfs.bin`, and smoke-test `/sbin/mtd` inside the chroot before touching flash.
3. Erase stock `overlay`, write `kernel` (`mtd5`), and run `mtd verify` (abort before touching `rootfs` if verify fails).
4. Stop background services directly via `killall` (**do not rely on `/etc/init.d/dnsmasq stop`** after erasing `overlay`: stock `uci -P /var/state -S -n export dhcp` can spin indefinitely in `R` state!).
5. From `/tmp/ramroot`, write and `mtd verify` `rootfs` (`mtd6`), sync, and run `reboot -f`.

## 4. Subsequent Upgrades (`sysupgrade`)

Once running OpenWrt with `xiaomi,r4-rd05`, upgrade with:

```sh
sysupgrade -v openwrt-rtl819x-rtl8197f-xiaomi_r4_rd05-squashfs-sysupgrade.bin
```

`platform.sh` verifies `cs6c` magic, burn address `0x00060000`, SquashFS offset `0x2f0000`, and `fwtool` metadata before flashing `rootfs` and `kernel` in power-fail-safe order.
