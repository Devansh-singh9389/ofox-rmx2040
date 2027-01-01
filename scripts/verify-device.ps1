<#
.SYNOPSIS
  Read-only diagnostic check for RMX2040 OrangeFox persistence while in recovery.

.DESCRIPTION
  Connects over ADB (requires OrangeFox `recovery` mode) and prints:
    - vbmeta flags at offset 0x78 (expects 0x00000003)
    - boot partition SHA-1 and AVBf / pReAVBf footer status
    - recovery partition SHA-1 (custom vs stock)
    - ext4 shared_blocks / free blocks on system (dm-0) and vendor (dm-1)
    - read-only scan of logical partitions for install-recovery / flash_recovery services
#>

[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"

$adbOut = & adb devices
$recLine = $adbOut | Where-Object { $_ -match '\trecovery$' }
if (-not $recLine) {
    Write-Error "No device detected in ADB recovery mode. Boot into OrangeFox (toggle Menu -> Mount -> Disable MTP if needed) and retry."
    exit 1
}

$remoteScript = @'
echo "=== vbmeta flags (offset 0x78) ==="
VBM=$(dd if=/dev/block/by-name/vbmeta bs=1 skip=120 count=4 2>/dev/null | od -tx1 -An | tr -d ' \t\r\n')
echo "0x$VBM (expect 0x00000003 for verity+verification disabled)"

echo ""
echo "=== boot partition ==="
echo "size: $(blockdev --getsize64 /dev/block/by-name/boot) bytes"
sha1sum /dev/block/by-name/boot
echo -n "footer: "
tail -c 2048 /dev/block/by-name/boot | strings | grep -E "pReAVBf|AVBf" || echo "(none)"
echo "(stock RMX2040 boot SHA-1: 694fbd8be7dc827e4968ed27234e3f616c240834)"

echo ""
echo "=== recovery partition ==="
echo "size: $(blockdev --getsize64 /dev/block/by-name/recovery) bytes"
sha1sum /dev/block/by-name/recovery
echo "(stock RMX2040 recovery SHA-1: a656a6595a9bbe2851ec0e6dc791bfd262cab0da)"

echo ""
echo "=== dynamic partition ext4 features ==="
for p in /dev/block/dm-0 /dev/block/dm-1; do
  if [ -e "$p" ]; then
    echo "--- $p ---"
    tune2fs -l "$p" 2>&1 | grep -iE "volume name|features|block count|free blocks"
  fi
done

echo ""
echo "=== read-only scan for stock recovery overwrite services ==="
for pair in "0:system" "1:vendor" "2:product" "3:odm" "4:my_engineering" "5:my_product" "6:my_heytap" "7:my_stock" "8:my_region" "9:my_carrier" "10:my_preload" "11:my_company" "12:my_manifest"; do
  num="${pair%:*}"
  name="${pair#*:}"
  if [ ! -e "/dev/block/dm-$num" ]; then
    continue
  fi
  d="/tmp/chk_$name"
  mkdir -p "$d"
  if mount -r -t ext4 "/dev/block/dm-$num" "$d" 2>/dev/null; then
    hits=$(grep -rEn "install-recovery|recovery-from-boot|flash_recovery|applypatch.*recovery" "$d/etc/init" "$d/system/etc/init" 2>/dev/null)
    if [ -n "$hits" ]; then
      echo "[$name / dm-$num]"
      echo "$hits"
    fi
    umount "$d" 2>/dev/null
  fi
  rmdir "$d" 2>/dev/null
done
echo "=== done ==="
'@

$remoteScript = $remoteScript -replace "`r`n", "`n"
$remoteScript | & adb shell sh -s
