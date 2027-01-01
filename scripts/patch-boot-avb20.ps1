<#
.SYNOPSIS
  Patch boot's AVB 2.0 footer (AVBf -> pReAVBf) on RMX2040 while in OrangeFox recovery.

.DESCRIPTION
  On Realme Narzo 10 (RMX2040 / oppo6769, Android 11), /vendor is read-only ext4
  (shared_blocks), so /vendor/bin/install-recovery.sh cannot be deleted directly.
  Instead, running OrangeFox's built-in /FFiles/OF_avb20/OF_avb20.sh flips 3 padding
  bytes before AVBf in /dev/block/by-name/boot. That changes boot's SHA-1 so
  install-recovery.sh's applypatch check fails and OrangeFox stays installed.

  Prerequisites:
    - Device booted into OrangeFox recovery with `adb devices` showing `recovery`
      (if empty, toggle Menu -> Mount -> Disable MTP on the phone)
    - vbmeta verification disabled (flags 0x02 or 0x03 via MTKClient `da vbmeta 3`
      or `fastboot --disable-verity --disable-verification flash vbmeta vbmeta.img`)
    - Stock backup of boot.img saved on PC before running
#>

[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"

$StockBootSha1 = "694fbd8be7dc827e4968ed27234e3f616c240834"
$StockRecoverySha1 = "a656a6595a9bbe2851ec0e6dc791bfd262cab0da"

$adbOut = & adb devices
$recLine = $adbOut | Where-Object { $_ -match '\trecovery$' }
if (-not $recLine) {
    Write-Error "No device detected in ADB recovery mode. Boot into OrangeFox (toggle Menu -> Mount -> Disable MTP if needed) and retry."
    exit 1
}

Write-Host "Device detected in recovery mode:" -ForegroundColor Cyan
Write-Host "  $recLine"

$remoteScript = @'
set -e
VBM_HEX=$(dd if=/dev/block/by-name/vbmeta bs=1 skip=120 count=4 2>/dev/null | od -tx1 -An | tr -d ' \t\r\n')
VBM_BYTE=$(echo "$VBM_HEX" | cut -c7-8)
echo "VBMETA_FLAGS=0x$VBM_HEX"
case "$VBM_BYTE" in
  02|03) ;;
  *)
    echo "ABORT: vbmeta verification appears enabled (flags 0x$VBM_HEX). Run 'da vbmeta 3' or 'fastboot --disable-verity --disable-verification flash vbmeta vbmeta.img' first."
    exit 2
    ;;
esac

REC_SHA=$(sha1sum /dev/block/by-name/recovery | awk '{print $1}')
echo "RECOVERY_SHA1=$REC_SHA"
if [ "$REC_SHA" = "STOCK_REC_PLACEHOLDER" ]; then
  echo "ABORT: recovery partition still matches stock recovery. Flash OrangeFox recovery.img first."
  exit 3
fi

BOOT_BEFORE=$(sha1sum /dev/block/by-name/boot | awk '{print $1}')
echo "BOOT_SHA1_BEFORE=$BOOT_BEFORE"

if [ ! -f /FFiles/OF_avb20/OF_avb20.sh ]; then
  echo "ABORT: /FFiles/OF_avb20/OF_avb20.sh not found in this recovery image."
  exit 4
fi

if tail -c 2048 /dev/block/by-name/boot | strings | grep -q "pReAVBf"; then
  echo "ALREADY_PATCHED: pReAVBf already present in boot footer."
  exit 0
fi

AVB_REPORT_PROGRESS=1 sh /FFiles/OF_avb20/OF_avb20.sh
sync

BOOT_AFTER=$(sha1sum /dev/block/by-name/boot | awk '{print $1}')
echo "BOOT_SHA1_AFTER=$BOOT_AFTER"
echo "BOOT_SIZE=$(blockdev --getsize64 /dev/block/by-name/boot)"
if tail -c 2048 /dev/block/by-name/boot | strings | grep -q "pReAVBf"; then
  echo "VERIFY=OK (pReAVBf present)"
else
  echo "VERIFY=FAILED (pReAVBf not found)"
  exit 5
fi
if [ "$BOOT_AFTER" = "STOCK_BOOT_PLACEHOLDER" ]; then
  echo "VERIFY=FAILED (boot SHA-1 still matches stock)"
  exit 6
fi
echo "DONE"
'@

$remoteScript = $remoteScript.Replace("STOCK_REC_PLACEHOLDER", $StockRecoverySha1)
$remoteScript = $remoteScript.Replace("STOCK_BOOT_PLACEHOLDER", $StockBootSha1)
$remoteScript = $remoteScript -replace "`r`n", "`n"

$remoteScript | & adb shell sh -s
if ($LASTEXITCODE -ne 0) {
    Write-Error "Patch script aborted or failed (exit code $LASTEXITCODE)."
    exit $LASTEXITCODE
}

Write-Host ""
Write-Host "Next: reboot to Android once, then power off and hold Volume Down + Power to verify OrangeFox persists." -ForegroundColor Green
Write-Host "Undo (if ever needed): fastboot flash boot C:\Realme_narzo_10\backup\boot.img" -ForegroundColor Yellow
