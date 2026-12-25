#!/bin/bash
# Tests for rocola-live-disks on a fake /sys (ROCOLA_SYS) and mount table (ROCOLA_MOUNTINFO).
# Needs bash, coreutils and awk. Run: make os-test
set -euo pipefail

SCRIPT="$(cd "$(dirname "$0")/../.." && pwd)/os/rootfs-overlay/usr/local/bin/rocola-live-disks"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
SYS="$WORK/sys"
FAILS=0

# block <path under devices> <major:minor> [partition]
block() {
    mkdir -p "$SYS/devices/$1" "$SYS/dev/block"
    echo "$2" >"$SYS/devices/$1/dev"
    ln -s "../../devices/$1" "$SYS/dev/block/$2"
    if [ "${3:-}" = partition ]; then echo 1 >"$SYS/devices/$1/partition"; fi
}
block usb/sdb 8:16
block usb/sdb/sdb1 8:17 partition
block ata/sda 8:0
block ata/sda/sda1 8:1 partition
block raid/cciss!c0d0 104:0
block virtual/dm-0 254:0
mkdir "$SYS/devices/virtual/dm-0/slaves"
ln -s ../../../usb/sdb/sdb1 "$SYS/devices/virtual/dm-0/slaves/sdb1"
block virtual/loop1 7:1

# check <case> <expected disks> <major:minor mountpoint>...
check() {
    local name="$1" want="$2" got m
    shift 2
    echo "20 1 8:1 / / rw - ext4 /dev/sda1 rw" >"$WORK/mounts"
    for m in "$@"; do echo "30 20 ${m% *} / ${m#* } ro - iso9660 /dev/x ro" >>"$WORK/mounts"; done
    got="$(ROCOLA_SYS="$SYS" ROCOLA_MOUNTINFO="$WORK/mounts" bash "$SCRIPT" | paste -sd' ')"
    [ "$got" = "$want" ] || { echo "FAIL: $name: expected «$want», got «$got»"; FAILS=$((FAILS + 1)); }
}
check "whole stick (dd)" /dev/sdb "8:16 /run/live/medium"
check "partition" /dev/sdb "8:17 /run/live/medium"
check "Ventoy (device-mapper on a partition)" /dev/sdb "254:0 /run/live/medium"
check "ISO file on a disk (findiso)" "/dev/loop1 /dev/sda" "7:1 /run/live/medium" "8:1 /run/live/findiso"
check "name with a slash" /dev/cciss/c0d0 "104:0 /run/live/medium"
check "installed system" ""

[ "$FAILS" -eq 0 ] || { echo "$FAILS failure(s)"; exit 1; }
echo "rocola-live-disks: OK"
