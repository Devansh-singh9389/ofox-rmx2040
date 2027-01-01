#!/usr/bin/env python3
"""Patch OrangeFox fox_12.1 update-binary templates for RMX2040 (oppo6769).

Why this patch exists (verified on Realme Narzo 10 / RMX2040, Android 11):
1. Stock /system and /vendor are dynamic logical partitions (/dev/block/mapper/*)
   formatted as ext4 with the read-only `shared_blocks` feature (vendor has only
   ~2 MB free), so OrangeFox's stock MountThemAll() cannot mount or edit them.
2. Stock recovery is restored on every normal Android boot by
   /vendor/etc/init/vendor_flash_recovery.rc -> /vendor/bin/install-recovery.sh,
   which runs `applypatch` using /vendor/recovery-from-boot.p and requires the
   exact stock SHA-1 of /dev/block/by-name/boot.
3. Patching boot's AVB 2.0 footer (AVBf -> pReAVBf) via OrangeFox's bundled
   /FFiles/OF_avb20/OF_avb20.sh (only when vbmeta verification is disabled!)
   breaks applypatch's SHA-1 check cleanly without touching /vendor or super.
"""

import pathlib
import re
import subprocess
import sys


NEW_MOUNT_BLOCK = """has_shared_blocks() {
   local blk="$1"
   [ -n "$blk" ] && [ -e "$blk" ] && command -v tune2fs > /dev/null 2>&1 || return 1
   tune2fs -l "$blk" 2>/dev/null | grep -q "shared_blocks"
}

try_mount_rw() {
   local mnt="$1"
   local blk="$2"

   if [ -n "$blk" ] && [ -e "$blk" ] && has_shared_blocks "$blk"; then
      ui_print "- Note: $blk uses read-only ext4 shared_blocks (normal on Realme UI)."
      return 2
   fi

   mkdir -p "$mnt" > /dev/null 2>&1
   if [ "$(is_mounted "$mnt")" = "0" ]; then
      mount "$mnt" > /dev/null 2>&1
   fi
   if [ "$(is_mounted "$mnt")" = "0" ] && [ -n "$blk" ] && [ -e "$blk" ]; then
      blockdev --setrw "$blk" > /dev/null 2>&1
      mount -o rw -t ext4 "$blk" "$mnt" > /dev/null 2>&1
   fi
   if [ "$(is_mounted "$mnt")" = "1" ]; then
      [ -n "$blk" ] && [ -e "$blk" ] && blockdev --setrw "$blk" > /dev/null 2>&1
      mount -o remount,rw "$mnt" > /dev/null 2>&1
      return 0
   fi
   return 1
}

SYS_RW_OK="0"
VEND_RW_OK="0"

MountThemAll() {
   local sys=""
   local vend=""
   local cand=""
   local rc=0
   local sys_ro="0"
   local vend_ro="0"

   SYS_RW_OK="0"
   VEND_RW_OK="0"
   mkdir -p "$SYS_DIR" "$VEND_DIR" > /dev/null 2>&1
   SAR=$(is_SAR)

   # /system (supports dynamic logical partitions under /dev/block/mapper/)
   if has_shared_blocks "/dev/block/mapper/system"; then
      sys_ro="1"
      ui_print "- Note: system (/dev/block/mapper/system) is read-only shared_blocks; skipping /system edits."
   else
      for cand in "/system" "/system_root" "/mnt/system"; do
         if [ "$(is_mounted "$cand")" = "1" ]; then
            sys="$cand"
            break
         fi
      done
      if [ -z "$sys" ]; then
         for cand in "/system" "/system_root" "/mnt/system"; do
            try_mount_rw "$cand" "/dev/block/mapper/system"
            rc=$?
            [ "$rc" = "0" ] && { sys="$cand"; break; }
            [ "$rc" = "2" ] && { sys_ro="1"; break; }
            try_mount_rw "$cand" "$SYSTEM_PARTITION"
            rc=$?
            [ "$rc" = "0" ] && { sys="$cand"; break; }
            [ "$rc" = "2" ] && { sys_ro="1"; break; }
         done
      else
         [ -e "/dev/block/mapper/system" ] && blockdev --setrw "/dev/block/mapper/system" > /dev/null 2>&1
         mount -o remount,rw "$sys" > /dev/null 2>&1
      fi
   fi

   if [ -n "$sys" ]; then
      SYS_ROOT="$sys"
      SYS_DIR="$sys"
      [ -d "$sys/system" ] && SYS_DIR="$sys/system"
      [ -d "$SYS_DIR/etc" ] && ETC_DIR="$SYS_DIR/etc"
      SYS_RW_OK="1"
      ui_print "- System mount (rw attempt): $SYS_ROOT (dir: $SYS_DIR)"
   elif [ "$sys_ro" != "1" ]; then
      [ "$SAR" = "1" ] && SYS_ROOT="/system_root" || SYS_ROOT="/mnt/system"
      SYS_DIR="$SYS_ROOT"
      ui_print "- Note: could not mount system partition read-write"
   fi

   # /vendor (supports dynamic logical partitions under /dev/block/mapper/)
   if has_shared_blocks "/dev/block/mapper/vendor"; then
      vend_ro="1"
      ui_print "- Note: vendor (/dev/block/mapper/vendor) is read-only shared_blocks; skipping /vendor edits."
   else
      for cand in "/vendor" "/mnt/vendor"; do
         if [ "$(is_mounted "$cand")" = "1" ]; then
            vend="$cand"
            break
         fi
      done
      if [ -z "$vend" ]; then
         for cand in "/vendor" "/mnt/vendor"; do
            try_mount_rw "$cand" "/dev/block/mapper/vendor"
            rc=$?
            [ "$rc" = "0" ] && { vend="$cand"; break; }
            [ "$rc" = "2" ] && { vend_ro="1"; break; }
            try_mount_rw "$cand" "$VENDOR_PARTITION"
            rc=$?
            [ "$rc" = "0" ] && { vend="$cand"; break; }
            [ "$rc" = "2" ] && { vend_ro="1"; break; }
         done
      else
         [ -e "/dev/block/mapper/vendor" ] && blockdev --setrw "/dev/block/mapper/vendor" > /dev/null 2>&1
         mount -o remount,rw "$vend" > /dev/null 2>&1
      fi
   fi

   if [ -n "$vend" ]; then
      VEND_DIR="$vend"
      VEND_RW_OK="1"
      ui_print "- Vendor mount (rw attempt): $VEND_DIR"
   elif [ "$vend_ro" != "1" ]; then
      ui_print "- Note: could not mount vendor partition read-write"
   fi
}

run_avb20_boot_patch() {
   local avb_script="/FFiles/OF_avb20/OF_avb20.sh"
   local vbmeta_dev="$DEV_BLOCK_ROOT/vbmeta"
   local vb_hex=""
   local vb_byte=""
   local line=""

   [ "$BOOTMODE" = "true" ] && return 0
   if [ ! -f "$avb_script" ]; then
      ui_print "- Note: $avb_script not found; skipping AVB 2.0 boot patch"
      return 0
   fi

   # Safety guard: only patch boot AVBf when vbmeta verification is disabled (flags 0x02 or 0x03)
   if [ -e "$vbmeta_dev" ]; then
      vb_hex=$(dd if="$vbmeta_dev" bs=1 skip=120 count=4 2>/dev/null | od -tx1 -An | tr -d ' \t\r\n')
      vb_byte=$(echo "$vb_hex" | cut -c7-8)
      case "$vb_byte" in
         02|03)
            ui_print "- vbmeta verification disabled (flags: 0x$vb_hex); running AVB 2.0 boot patch..."
            ;;
         *)
            ui_print "- WARNING: vbmeta flags=0x$vb_hex (verification may still be enabled!)."
            ui_print "- Skipping automatic boot AVB 2.0 patch to avoid bootloop."
            ui_print "- Disable vbmeta first (MTKClient 'da vbmeta 3' or fastboot --disable-verity --disable-verification)."
            return 0
            ;;
      esac
   else
      ui_print "- WARNING: $vbmeta_dev not found; skipping automatic boot AVB 2.0 patch."
      return 0
   fi

   AVB_REPORT_PROGRESS=1 sh "$avb_script" 2>&1 | while IFS= read -r line; do
      [ -n "$line" ] && ui_print "$line"
   done
   sync
}"""

NEW_PROC_BLOCK = """Process_StockRecovery() {
local RF=$1
   if [ -f "$RF" ]; then
      ui_print "- Processing file: $RF"
      if cp -af "$RF" "$RF.bak" 2>/dev/null && rm -f "$RF" 2>/dev/null; then
         ui_print "- Disabled: $RF"
      else
         ui_print "- Warning: failed to disable $RF (read-only or dm-verity?)"
      fi
   fi
}"""

NEW_OVERWRITE_BRANCH = """\tif [ "$FOX_VANILLA_BUILD" = "1" ]; then
\t   ui_print "- Not disabling stock recovery overwrites!"
\telse
\t   ui_print "- Disabling stock recovery overwrites..."
\t   if [ "$SYS_RW_OK" = "1" ] || [ "$VEND_RW_OK" = "1" ]; then
\t      Disable_stock_recovery_overwrites
\t   else
\t      ui_print "- Skipping /system and /vendor file edits (read-only shared_blocks)."
\t   fi
\t   run_avb20_boot_patch
\tfi"""

MOUNT_RE = re.compile(r"^MountThemAll\(\)\s*\{.*?^\}[ \t]*$", re.MULTILINE | re.DOTALL)
PROC_RE = re.compile(r"^Process_StockRecovery\(\)\s*\{.*?^\}[ \t]*$", re.MULTILINE | re.DOTALL)
BRANCH_RE = re.compile(
    r'^[ \t]*if \[ "\$FOX_VANILLA_BUILD" = "1" \]; then\s*\n'
    r'[ \t]*ui_print "- Not disabling stock recovery overwrites!"[ \t]*\n'
    r'[ \t]*else\s*\n'
    r'[ \t]*ui_print "- Disabling stock recovery overwrites\.\.\."[ \t]*\n'
    r'[ \t]*Disable_stock_recovery_overwrites[ \t]*\n'
    r'[ \t]*fi[ \t]*$',
    re.MULTILINE,
)


def patch_file(path: pathlib.Path, sh_cmd: str = "sh") -> None:
    txt = path.read_text(encoding="utf-8")
    m_hits = len(MOUNT_RE.findall(txt))
    p_hits = len(PROC_RE.findall(txt))
    b_hits = len(BRANCH_RE.findall(txt))
    if m_hits != 1 or p_hits != 1 or b_hits != 1:
        raise RuntimeError(
            f"Unexpected match counts in {path}: "
            f"MountThemAll={m_hits}, Process_StockRecovery={p_hits}, "
            f"FOX_VANILLA_BUILD_branch={b_hits}"
        )

    updated = MOUNT_RE.sub(lambda _m: NEW_MOUNT_BLOCK, txt, count=1)
    updated = PROC_RE.sub(lambda _m: NEW_PROC_BLOCK, updated, count=1)
    updated = BRANCH_RE.sub(lambda _m: NEW_OVERWRITE_BRANCH, updated, count=1)

    path.write_text(updated, encoding="utf-8", newline="\n")
    subprocess.run([sh_cmd, "-n", str(path)], check=True)
    print(f"Patched and syntax-checked: {path}")


def main() -> int:
    if len(sys.argv) > 1:
        target = pathlib.Path(sys.argv[1])
        sh_cmd = sys.argv[2] if len(sys.argv) > 2 else "sh"
        patch_file(target, sh_cmd)
        return 0

    root = pathlib.Path.home() / "fox_12.1"
    candidates = []
    for sub in ("vendor/recovery", "bootable/recovery"):
        base = root / sub
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if not p.is_file() or p.stat().st_size > 200_000:
                continue
            try:
                txt = p.read_text(encoding="utf-8")
            except Exception:
                continue
            if (
                "MountThemAll()" in txt
                and "Disable_stock_recovery_overwrites()" in txt
                and "Process_StockRecovery()" in txt
            ):
                candidates.append(p)

    if not candidates:
        print(
            "ERROR: Could not find OrangeFox update-binary template with MountThemAll()",
            file=sys.stderr,
        )
        return 1

    for p in candidates:
        patch_file(p)

    print(f"Total update-binary templates patched: {len(candidates)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
