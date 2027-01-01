# Unofficial OrangeFox Recovery Builder - Realme Narzo 10 (`RMX2040`)

Automated GitHub Actions workflow that generates a recovery device tree from the stock Realme Narzo 10 (`RMX2040` / `oppo6769`) `recovery.img` using `twrpdtgen`, patches OrangeFox's installer for RMX2040's dynamic read-only partitions, and compiles an unofficial **OrangeFox Recovery (`fox_12.1`)** build.

## Device Info
- **Model:** Realme Narzo 10 (`RMX2040` / `oppo6769`)
- **SoC:** MediaTek Helio G80 (`MT6768`)
- **Partition Layout:** A-only with dynamic logical partitions inside `super`
- **Recovery Partition Size:** 64 MB (`67108864` bytes)
- **OrangeFox Branch:** `fox_12.1`
- **Key Build Flags:** `FOX_VANILLA_BUILD=0`, `OF_PATCH_AVB20=1`, `OF_SKIP_FBE_DECRYPTION=1`

## Repository Layout
- `.github/workflows/build-orangefox.yml` — CI build & release workflow (source of truth)
- `patches/patch_update_binary.py` — Patches `update-binary` for `/dev/block/mapper/*` dynamic mounts, detects read-only `ext4 shared_blocks`, and automatically invokes `/FFiles/OF_avb20/OF_avb20.sh` (guarded by `vbmeta` flag check)
- `scripts/patch-boot-avb20.ps1` — Manual Windows helper to run `OF_avb20.sh` over ADB and verify `pReAVBf`
- `scripts/verify-device.ps1` — Read-only Windows ADB diagnostic script (`vbmeta`, `boot`, `recovery`, `shared_blocks`, overwrite service scan)
- `run_dtgen.py` — `twrpdtgen` wrapper supplying fallback props missing from stock `recovery.img`
- `recovery.img` — Stock RMX2040 recovery image used to generate the device tree

## Downloads
Grab the latest build from the **[Releases](../../releases)** tab:
- `OrangeFox-*.img` / `recovery.img` — Flashable recovery image
- `OrangeFox-*.zip` — Full OrangeFox installer archive
- `SHA256SUMS.txt` — Checksums to verify downloads
- `README.md` — Offline copy of these instructions

## Prerequisites
- Bootloader unlocked (`seccfg` unlocked via MTKClient or official unlock)
- Full backup of stock `preloader.bin`, `seccfg.bin`, `boot.img`, `vbmeta.img`, and `recovery.img`
- `adb` / `fastboot` (and/or MTKClient + UsbDk for BROM mode)

## Why Stock Recovery Kept Coming Back on RMX2040
Confirmed directly on Realme Narzo 10 (`RMX2040`, Android 11):
1. `/vendor/etc/init/vendor_flash_recovery.rc` starts `/vendor/bin/install-recovery.sh` on every normal Android boot.
2. `install-recovery.sh` runs `applypatch` using `/vendor/recovery-from-boot.p` and requires the exact stock SHA-1 of `boot` (`694fbd8be7dc827e4968ed27234e3f616c240834`).
3. Both `system` (`/dev/block/dm-0`) and `vendor` (`/dev/block/dm-1`) are deduplicated **`ext4` `shared_blocks`** partitions (`vendor` has only ~2 MB free), so `mount -o rw` fails with `Invalid argument` and `/vendor/bin/install-recovery.sh` cannot be deleted.
4. **Fix:** Keep `vbmeta` verification disabled (`0x03`), then run OrangeFox's built-in `/FFiles/OF_avb20/OF_avb20.sh` (done automatically by the updated `.zip`, or manually via `scripts/patch-boot-avb20.ps1`). That flips 3 padding bytes before `AVBf` → `pReAVBf` in `boot`, leaving the kernel and ramdisk untouched while breaking `applypatch`'s SHA-1 check cleanly. *(Rooting with Magisk has the same anti-overwrite effect because it also modifies `boot`'s SHA-1.)*

## Flashing Instructions

### Option A — MTKClient BROM Mode (recommended if `fastboot` is blocked)
1. Save the downloaded `.img` file as `ofox_recovery.img` inside your `mtkclient` folder.
2. Power off completely, unplug USB, and run in an **Administrator PowerShell**:
   ```powershell
   python mtk.py --preloader preloader.bin multi "w recovery ofox_recovery.img;da vbmeta 3;reset"
   ```
3. Hold **Volume Up + Volume Down** and connect USB until flashing finishes.
4. Unplug immediately and hold **Volume Down + Power** to boot straight into OrangeFox.

### Option B — Fastboot (if `fastboot` works on your unlocked device)
```powershell
fastboot --disable-verity --disable-verification flash vbmeta C:\Realme_narzo_10\backup\vbmeta.img
fastboot flash recovery .\OrangeFox-R12.0-Unofficial-oppo6769.img
```
Then boot **directly into recovery** (hold **Volume Down + Power**). Do **not** boot into Android before completing the next step.

*(Note: `da vbmeta 3` and `fastboot --disable-verity --disable-verification flash vbmeta` do the exact same thing — write `0x03` to offset `0x78` of `vbmeta`. You only need one of them.)*

### Finish Installation Inside OrangeFox (Prevent Overwrites)
1. In OrangeFox, open **Menu (☰) → ADB & Sideload** and swipe to start sideload (leave wipe checkboxes unchecked).
2. On your PC:
   ```powershell
   adb sideload .\OrangeFox-R12.0-Unofficial-oppo6769.zip
   ```
   The patched `update-binary` automatically detects `shared_blocks`, checks that `vbmeta` verification is disabled, and runs `/FFiles/OF_avb20/OF_avb20.sh` on `boot`.
3. **If `adb sideload` stays on `Rebooting to Recovery now ...`:** tap **Back/Cancel** (or hold **Power + Volume Down**, releasing Power at the logo) to boot back into OrangeFox.
4. Verify before booting Android (if `adb devices` is empty in OrangeFox, toggle **Menu → Mount → Disable MTP** first):
   ```powershell
   .\scripts\verify-device.ps1
   ```
   Confirm `vbmeta` is `0x00000003` and `boot` footer reports `pReAVBf`. *(If `boot` still shows `AVBf`, run `.\scripts\patch-boot-avb20.ps1`.)*
5. Reboot to **System** once, then power off and hold **Volume Down + Power** — OrangeFox should now persist permanently.

## Troubleshooting & FAQ
- **Normal restart or Factory Reset:** Both keep OrangeFox (`boot`, `recovery`, and `vbmeta` are not touched by normal reboots or wiping `/data`/`/cache`). Only a stock OTA update, reflashing stock firmware, or restoring stock `boot.img` + booting Android will bring back stock recovery. *(Prefer **Wipe → Format Data** inside OrangeFox rather than factory-resetting from Android Settings.)*
- **`adb devices` shows nothing in OrangeFox:** Because `default.prop` inherits `persist.sys.usb.config=none`, toggle **Menu → Mount → Disable MTP** on the phone to bring up ADB.
- **Internal storage is encrypted / unreadable:** `OF_SKIP_FBE_DECRYPTION=1` is intentionally enabled because `twrpdtgen` does not extract proprietary Trustonic Keymaster 4.0 / Gatekeeper decryption services from stock recovery; disabling that flag without porting those blobs risks hanging at the splash screen. Use `adb sideload`, microSD, or USB OTG to flash zips.
- **If `adb sideload` looks frozen after finishing:** `adb` remains in `sideload` mode when auto-reboot is blocked; exit sideload or force-reboot with **Power + Volume Down** back into recovery.

## Restore Stock Recovery / Boot (Emergency Undo)
- **Via Fastboot:**
  ```powershell
  fastboot flash boot C:\Realme_narzo_10\backup\boot.img
  fastboot flash recovery C:\Realme_narzo_10\backup\recovery.img
  fastboot flash vbmeta C:\Realme_narzo_10\backup\vbmeta.img
  ```
- **Via MTKClient BROM Mode:**
  ```powershell
  python mtk.py --preloader preloader.bin multi "w boot,recovery,vbmeta C:\Realme_narzo_10\backup\boot.img,C:\Realme_narzo_10\backup\recovery.img,C:\Realme_narzo_10\backup\vbmeta.img;reset"
  ```

## Disclaimer
This is an unofficial, experimental build generated from a stock recovery image. Flash at your own risk and always keep your stock partition backups safe.
