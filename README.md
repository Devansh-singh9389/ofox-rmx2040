# Unofficial OrangeFox Recovery Builder - Realme Narzo 10 (`RMX2040`)

Automated GitHub Actions workflow that generates a recovery device tree from the stock Realme Narzo 10 (`RMX2040` / `oppo6769`) `recovery.img` using `twrpdtgen`, converts it for the TWRP/OrangeFox 12.1 manifest, and compiles an unofficial **OrangeFox Recovery (`fox_12.1`)** build.

## Device Info
- **Model:** Realme Narzo 10 (`RMX2040` / `oppo6769`)
- **SoC:** MediaTek Helio G80 (`MT6768`)
- **Recovery Partition Size:** 64 MB (`67108864` bytes)
- **OrangeFox Branch:** `fox_12.1`

## Downloads
Grab the latest build from the **[Releases](../../releases)** tab:
- `OrangeFox-*.img` / `recovery.img` - Flashable recovery image
- `OrangeFox-*.zip` - Full OrangeFox installer archive
- `SHA256SUMS.txt` - Checksums to verify downloads
- `README.md` - Offline copy of these instructions

## Prerequisites
- Bootloader unlocked via MTKClient (`seccfg` unlocked)
- Full backup of stock `preloader.bin`, `seccfg.bin`, `boot.img`, `vbmeta.img`, and `recovery.img`
- MTKClient + UsbDk working on PC

## Flashing Instructions (MTKClient BROM Mode)
Because Realme's stock bootloader often keeps `fastboot` blocked after an MTKClient unlock, flash directly via BROM mode:

1. Copy `OrangeFox-*.zip` onto your phone's internal storage or SD card.
2. Save the downloaded `.img` file as `ofox_recovery.img` inside your `mtkclient` directory.
3. Power off the phone completely, unplug USB, and run in an **Administrator PowerShell**:
```powershell
python mtk.py --preloader preloader.bin multi "w recovery ofox_recovery.img;da vbmeta 3;reset"
```
4. Hold **Volume Up + Volume Down** and connect the USB cable until flashing finishes.
5. Unplug immediately and hold **Volume Down + Power** to boot straight into OrangeFox (tap **Power** once if an Orange State / `dm-verity` prompt pauses).
6. Inside OrangeFox, tap **Install**, select `OrangeFox-*.zip`, and swipe to flash so OrangeFox persists across reboots.

## Restore Stock Recovery (Emergency Undo)
If the test build fails to boot or touch does not respond, connect in BROM mode and restore your stock backups:
```powershell
python mtk.py --preloader preloader.bin multi "w recovery,vbmeta C:\Realme_narzo_10\backup\recovery.img,C:\Realme_narzo_10\backup\vbmeta.img;reset"
```

## Disclaimer
This is an unofficial, experimental build generated from a stock recovery image. Flash at your own risk and always keep your stock partition backups safe.