#!/bin/bash
# Tests for rocola-music-import (what /music has at boot), without root: the folders are
# temporary (ROCOLA_MUSIC_DIR, ROCOLA_PRELOAD_DIR). What a USB stick brings is copied by
# app/rocola/importer.py, with its own tests. Needs bash, rsync and python3. Run: make os-test
set -euo pipefail

REPO="$(cd "$(dirname "$0")/../.." && pwd)"
SCRIPT="$REPO/os/rootfs-overlay/usr/local/bin/rocola-music-import"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
FAILS=0

fail() { echo "FAIL: $*"; FAILS=$((FAILS + 1)); }
has() { [ -e "$1" ] || fail "missing $1"; }
lacks() { [ ! -e "$1" ] || fail "should not exist: $1"; }
same_file() { [ "$1" -ef "$2" ] || cmp -s "$1" "$2" || fail "$1 is not $2"; }
content() { [ "$(cat "$1" 2>/dev/null)" = "$2" ] || fail "$1 is «$(cat "$1" 2>/dev/null)», expected «$2»"; }

# Fresh /music and preloaded library for each case.
setup() {
    rm -rf "$WORK/music" "$WORK/preload"
    mkdir -p "$WORK/music" "$WORK/preload"
}

file() { mkdir -p "$(dirname "$1")"; printf '%s' "${2:-x}" >"$1"; }

run_import() {
    ROCOLA_MUSIC_DIR="$WORK/music" ROCOLA_PRELOAD_DIR="$WORK/preload" \
        ROCOLA_SAMPLES_DIR="$WORK/samples" ROCOLA_LIVE_MEDIUM="$WORK/live" \
        ROCOLA_OWNER="$(id -un):$(id -gn)" PYTHONPATH="$REPO/app" PYTHONDONTWRITEBYTECODE=1 \
        ROCOLA_IMPORTER="python3 -m rocola.importer" \
        bash "$SCRIPT" >/dev/null
}

# --- the preloaded library goes in only while /music is empty
setup
file "$WORK/preload/Demo/01.ogg"
run_import
has "$WORK/music/Demo/01.ogg"

setup
file "$WORK/preload/Demo/01.ogg"
file "$WORK/music/Mine/a.mp3"
run_import
lacks "$WORK/music/Demo"

# --- a fresh partition (only lost+found) counts as empty; .gitkeep is not music
setup
mkdir "$WORK/music/lost+found"
file "$WORK/preload/.gitkeep" ""
file "$WORK/preload/Demo/01.ogg"
run_import
has "$WORK/music/Demo/01.ogg"
lacks "$WORK/music/.gitkeep"

# --- the sample songs are only for the USB stick: never copied to a disk
setup
file "$WORK/samples/muestra.ogg"
run_import
lacks "$WORK/music/Muestra"

# --- covers with the name MPD finds, for music that was there already
setup
file "$WORK/music/Old/a.mp3"
file "$WORK/music/Old/folder.webp" "webpOld"
run_import
content "$WORK/music/Old/cover.webp" "webpOld"
same_file "$WORK/music/Old/cover.webp" "$WORK/music/Old/folder.webp"

if [ "$FAILS" -gt 0 ]; then
    echo "$FAILS check(s) failed"
    exit 1
fi
echo "music-import: all checks passed"
