#!/bin/bash
# Tests for display/rocola-display-setup on a fake root (ROCOLA_ROOT): the kernel command line,
# /dev/dri, the framebuffer depth and display.conf are made up here, and a fake udevadm stands
# in for udev (ROCOLA_UDEVADM). Needs bash and coreutils. Run: make os-test
set -euo pipefail

REPO="$(cd "$(dirname "$0")/../.." && pwd)"
SCRIPT="$REPO/display/rocola-display-setup"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
ROOT="$WORK/root"
FAILS=0

fail() { echo "FAIL: $*"; FAILS=$((FAILS + 1)); }

# The fake udevadm logs each call. With $WORK/late-driver present it plays a GPU driver that
# finishes loading while udev settles: it creates /dev/dri/card0.
cat >"$WORK/udevadm" <<EOF
#!/bin/bash
echo "\$*" >>"$WORK/udevadm.log"
if [ -e "$WORK/late-driver" ]; then : >"$ROOT/dev/dri/card0"; fi
EOF
chmod +x "$WORK/udevadm"

# new_root <kernel command line> [framebuffer bpp]: a clean fake root with the real modelines
# and EDID reader, no GPU node and no display.conf.
new_root() {
    rm -rf "$ROOT" "$WORK/late-driver"
    mkdir -p "$ROOT/proc" "$ROOT/dev/dri" "$ROOT/etc/rocola" "$ROOT/sys/class/drm" \
        "$ROOT/sys/class/graphics/fb0" "$ROOT/opt/rocola-display"
    echo "$1" >"$ROOT/proc/cmdline"
    echo "${2:-32}" >"$ROOT/sys/class/graphics/fb0/bits_per_pixel"
    ln -s "$REPO/display/modelines" "$ROOT/opt/rocola-display/modelines"
    ln -s "$REPO/display/rocola-edid" "$ROOT/opt/rocola-display/rocola-edid"
    : >"$WORK/udevadm.log"
}

# run_setup <case> [--try]: runs the script and leaves the generated config in CONFIG and the number
# of times it waited for udev in SETTLES.
run_setup() {
    local name="$1"
    shift
    ROCOLA_ROOT="$ROOT" ROCOLA_UDEVADM="$WORK/udevadm" ROCOLA_SWITCHRES="$WORK/switchres" \
        bash "$SCRIPT" "$@" >"$WORK/log" 2>&1 ||
        fail "$name: exit status $?"
    STATE="$(cat "$ROOT/run/rocola-system/display.json" 2>/dev/null || true)"
    CONFIG="$(cat "$ROOT/etc/X11/xorg.conf.d/10-rocola-display.conf" 2>/dev/null || true)"
    SETTLES="$(grep -c '^settle' "$WORK/udevadm.log" || true)"
}

# expect <case> <driver> <udev waits>
expect() {
    grep -qF "Driver \"$2\"" <<<"$CONFIG" || fail "$1: expected driver $2, got «$CONFIG»"
    [ "$SETTLES" -eq "$3" ] || fail "$1: waited for udev $SETTLES time(s), expected $3"
}

KMS_CMDLINE="boot=live components quiet loglevel=3"

# --- default entry (nomodeset): fbdev at once, without waiting for udev
new_root "$KMS_CMDLINE nomodeset"
run_setup nomodeset
expect nomodeset fbdev 0
grep -qF 'Option "fbdev" "/dev/fb0"' <<<"$CONFIG" || fail "nomodeset: no fbdev device option"
if grep -q DefaultDepth <<<"$CONFIG"; then fail "nomodeset at 32 bpp: unexpected DefaultDepth"; fi
grep -qF 'sin KMS no hay EDID' "$WORK/log" || fail "nomodeset: no note about the missing EDID"

# --- a 16 bpp firmware framebuffer: Xorg has to use its depth
new_root "$KMS_CMDLINE nomodeset" 16
run_setup "16 bpp"
grep -q 'DefaultDepth 16' <<<"$CONFIG" || fail "16 bpp: no DefaultDepth 16"

# --- BIOS with a framebuffer Xorg's fbdev cannot use (24 bpp) or none at all: vesa
new_root "$KMS_CMDLINE nomodeset" 24
run_setup "BIOS, 24 bpp"
expect "BIOS, 24 bpp" vesa 0
new_root "$KMS_CMDLINE nomodeset"
rm -r "$ROOT/sys/class/graphics/fb0"
run_setup "BIOS, no framebuffer"
expect "BIOS, no framebuffer" vesa 0

# --- the same under UEFI: never vesa, which refuses to run there
new_root "$KMS_CMDLINE nomodeset" 24
mkdir -p "$ROOT/sys/firmware/efi"
run_setup "UEFI, 24 bpp"
expect "UEFI, 24 bpp" fbdev 0

# --- KMS entry with the GPU driver already loaded: no wait
new_root "$KMS_CMDLINE"
: >"$ROOT/dev/dri/card0"
run_setup "KMS, driver loaded"
expect "KMS, driver loaded" modesetting 0

# --- KMS entry on a slow machine: the driver shows up while udev settles
new_root "$KMS_CMDLINE"
: >"$WORK/late-driver"
run_setup "KMS, late driver"
expect "KMS, late driver" modesetting 1
grep -qx 'settle --timeout=10' "$WORK/udevadm.log" || fail "KMS, late driver: udev settle without a 10 s limit"

# --- KMS entry, but the kernel has no driver for this GPU: fbdev after the wait
new_root "$KMS_CMDLINE"
run_setup "KMS, no driver"
expect "KMS, no driver" fbdev 1

# --- 15 kHz on a PAL set: every fixed modeline and the PAL resolution
new_root "$KMS_CMDLINE"
: >"$ROOT/dev/dri/card0"
printf 'MODE=crt15\nTV_STANDARD=pal\n' >"$ROOT/etc/rocola/display.conf"
run_setup "crt15 PAL"
expect "crt15 PAL" modesetting 0
modelines="$(grep -c '^[[:space:]]*Modeline' "$REPO/display/modelines/15khz.conf")"
[ "$(grep -c Modeline <<<"$CONFIG")" -eq "$modelines" ] || fail "crt15 PAL: not all $modelines modelines"
grep -qF 'Option "PreferredMode" "768x576i_50"' <<<"$CONFIG" || fail "crt15 PAL: preferred mode is not 768x576i_50"

grep -qF 'Identifier "rocola"' <<<"$CONFIG" || fail "crt15 PAL: no monitor name to fall back to"

# --- what is plugged in ------------------------------------------------------------
# plug <connector> [digital|<max Hz>|15k] [modes...]: a connected screen, with that EDID.
plug() {
    local dir="$ROOT/sys/class/drm/card0-$1" kind="${2:-}" i sum=0 out="" e=()
    mkdir -p "$dir"
    echo connected >"$dir/status"
    : >"$dir/edid"
    printf '%s\n' "${@:3}" >"$dir/modes"
    [ -n "$kind" ] || return 0
    for ((i = 0; i < 128; i++)); do e[i]=0; done
    for i in 1 2 3 4 5 6; do e[i]=255; done
    e[57]=253 e[60]=50 e[61]=31 e[62]=80 # ranges: up to 80 kHz
    case "$kind" in
        digital) e[20]=128 e[60]=75 ;;
        15k) e[60]=60 e[61]=15 ;;
        *) e[60]=$kind ;;
    esac
    for ((i = 0; i < 127; i++)); do sum=$((sum + e[i])); done
    e[127]=$(((256 - sum % 256) % 256))
    for i in "${e[@]}"; do out+="$(printf '\\x%02x' "$i")"; done
    printf '%b' "$out" >"$dir/edid"
}
screen() { # <case> <display.conf MODE>: a fresh root with KMS
    new_root "$KMS_CMDLINE"
    : >"$ROOT/dev/dri/card0"
    echo "MODE=$1" >"$ROOT/etc/rocola/display.conf"
}
state() { grep -qF "$2" <<<"$STATE" || fail "$1: expected «$2», got «$STATE»"; }
config() { grep -qF "$2" <<<"$CONFIG" || fail "$1: expected «$2» in «$CONFIG»"; }

screen auto
plug HDMI-A-1 digital 1920x1080 1280x720 640x480
run_setup "full HD LCD"
state "full HD LCD" '"kind": "lcd", "mode": "auto", "name": "", "confirm": false'
config "full HD LCD" 'Identifier "HDMI-1"'
config "full HD LCD" 'Option "PreferredMode" "1280x720"'

screen auto
plug VGA-1 75 1280x1024 1024x768
run_setup "small LCD on VGA"
state "small LCD on VGA" '"kind": "lcd"'
if grep -q PreferredMode <<<"$CONFIG"; then fail "small LCD on VGA: its own mode is fine"; fi

screen auto
plug VGA-1 120 1600x1200 800x600
run_setup "tube monitor"
state "tube monitor" '"kind": "crt"'
config "tube monitor" 'Option "PreferredMode" "800x600"'

screen auto
plug VGA-1 15k
run_setup "15 kHz by EDID"
state "15 kHz by EDID" '"kind": "crt15", "mode": "auto", "name": "", "confirm": false'
config "15 kHz by EDID" 'HorizSync 15.0-16.5'

screen auto
plug VGA-1
run_setup "something silent on VGA"
state "something silent on VGA" '"kind": "crt15", "mode": "auto", "name": "", "confirm": true'
config "something silent on VGA" 'Identifier "VGA-1"'

screen auto
plug SVIDEO-1
plug VGA-1 75
run_setup "TV output"
state "TV output" '"kind": "tv"'

screen auto
run_setup "nothing plugged in"
state "nothing plugged in" '"kind": "lcd"'

screen tv
plug VGA-1
run_setup "TV through a converter"
state "TV through a converter" '"kind": "tv", "mode": "tv", "name": "", "confirm": false'
config "TV through a converter" 'Option "PreferredMode" "640x480"'

# --- the modeline switchres works out goes first, and only if it looks like one
cat >"$WORK/switchres" <<'EOF'
#!/bin/bash
echo "$*" >"$0.args"
cat "$0.says"
EOF
chmod +x "$WORK/switchres"
screen crt15
plug VGA-1
echo 'Modeline "640x480_60 15.7KHz" 13.13 640 664 726 836 480 484 490 525 interlace -hsync -vsync' >"$WORK/switchres.says"
run_setup "switchres"
config "switchres" 'Modeline "switchres" 13.13 640 664 726 836 480 484 490 525 interlace -hsync -vsync'
config "switchres" 'Option "PreferredMode" "switchres"'
grep -qx '640 480 60 --calc --monitor generic_15' "$WORK/switchres.args" || fail "switchres: called with «$(cat "$WORK/switchres.args")»"
echo 'Error: no mode' >"$WORK/switchres.says"
run_setup "switchres without an answer"
config "switchres without an answer" 'Option "PreferredMode" "640x480i_60"'
rm "$WORK/switchres"

# --- choosing a type on the screen: on trial, kept with a button, and back without one
apply() {
    mkdir -p "$ROOT/run/rocola"
    echo "$1" >"$ROOT/run/rocola/display.request"
    ROCOLA_ROOT="$ROOT" ROCOLA_DISPLAY_SETUP="$SCRIPT" ROCOLA_UDEVADM="$WORK/udevadm" \
        bash "$REPO/os/rootfs-overlay/usr/local/bin/rocola-display-apply" >/dev/null 2>&1
}
mode() { sed -n 's/^MODE=//p' "$ROOT/etc/rocola/display.conf"; }
saved() { [ "$(mode)" = "$2" ] || fail "$1: display.conf says $(mode), expected $2"; }
after() { STATE="$(cat "$ROOT/run/rocola-system/display.json")"; }

screen auto
plug VGA-1 75 1280x1024
apply "try crt15 pal" || fail "try: exit status $?"
after
state "on trial" '"kind": "crt15", "mode": "crt15", "name": "", "confirm": true'
grep -q 'PreferredMode" "768x576i_50"' "$ROOT/etc/X11/xorg.conf.d/10-rocola-display.conf" || fail "on trial: not PAL"
saved "on trial" auto
apply revert
after
state "nobody saw it" '"kind": "lcd", "mode": "auto", "name": "", "confirm": false'
saved "nobody saw it" auto
apply "try crt15"
apply confirm
after
state "seen" '"kind": "crt15", "mode": "crt15", "name": "", "confirm": false'
saved "seen" crt15
apply "try vga"
run_setup "a power cut half way"
state "a power cut half way" '"mode": "crt15"'
[ ! -e "$ROOT/etc/rocola/display.try" ] || fail "a power cut half way: display.try is still there"

screen auto
plug VGA-1
run_setup "silent screen"
apply revert
saved "a silent screen that was not a tube" vga
for bad in "try crt15;reboot" "try" "try vga secam" "rm -rf" ""; do
    if apply "$bad"; then fail "apply took «$bad»"; fi
done

if [ "$FAILS" -gt 0 ]; then
    echo "$FAILS failure(s)"
    exit 1
fi
echo "rocola-display-setup: OK"
