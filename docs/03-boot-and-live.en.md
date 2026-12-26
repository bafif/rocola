# 03 · Boot and live mode

*English · [Español](03-boot-and-live.md)*

## Boot chain

```
Firmware (BIOS or UEFI x64)
  └─ GRUB
      └─ i386 kernel (686-pae) + initrd with live-boot
          └─ mounts filesystem.squashfs + overlay (tmpfs)   ← runs in RAM, doesn't write to the USB
              └─ systemd
                  ├─ rocola-display-setup.service   (video driver and mode: VGA / 15 kHz)
                  └─ getty@tty1 with autologin for `rocola`
                      └─ ~/.bash_profile → startx → rocola-session
                          ├─ PipeWire + WirePlumber + MPD   (audio, in the session)
                          └─ fullscreen SDL2 app
```

## live-boot + squashfs + overlay

The root filesystem is **read-only** (`filesystem.squashfs`); `live-boot` mounts an **overlay** in RAM
on top of it. Advantages:

- **Doesn't wear out the USB stick** (writes go to tmpfs).
- Lets you **try the jukebox before installing**.
- Consistent boots: every boot starts from the same state.

The flip side is that **live changes don't persist** (on purpose). Real persistence comes when you
**install** to disk, where the root is read-write and `/music` is a separate partition.

## Autologin + autostart (no desktop)

There's no desktop environment. To keep it light on i386/2 GB:

- `getty@tty1` with **autologin** for the `rocola` user.
- Its `~/.bash_profile` launches `startx` with `rocola-session` as the only client: **minimal Xorg** and
  the **fullscreen SDL2 app**, no window manager. If X or the app exits, the login session ends, getty
  logs back in on its own, and the UI starts again (kiosk).
- Audio lives in that same session: `rocola-session` starts PipeWire, WirePlumber and **MPD** (MPD
  isn't a system service; `mpd.service` is masked) and the app connects to MPD.

Relevant files (in `os/rootfs-overlay/`):

```
etc/systemd/system/getty@tty1.service.d/autologin.conf
etc/systemd/system/rocola-display-setup.service
home/rocola/.bash_profile        (autologin → startx)
opt/rocola/                      (the app)
usr/local/bin/rocola-session     (audio + MPD + app, inside X)
```

If the UI exits 5 times within 2 minutes, autologin stops relaunching it: tty1 stays on the console
showing the reason and how to retry, instead of a loop that takes over the screen.

## Boot menu

The USB stick shows a short menu for five seconds and goes on with the first entry:

| Entry | What it does |
|-------|--------------|
| "Rocola" | the jukebox in Spanish; the kernel drives the video card and recognizes which screen is there |
| "Rocola in English" | the same, in English (`rocola.lang=en`) |
| "Si la pantalla queda negra · If the screen stays black" | safe mode (`nomodeset`): the picture the firmware leaves, without touching the card. Works on almost any PC, with no 15 kHz |
| "Opciones para técnicos · For technicians" | recovery console (`rocola.noui`) and the non-PAE kernel, for some Pentium M, VIA C3 and AMD Geode |

The live system keeps nothing between boots, so on the stick the language is chosen here; later it is changed in
Settings ("Language / Idioma") and, once installed, it is saved in `/etc/rocola/language.conf`.

**The installed disk shows no menu.** To see it, press Esc as soon as it turns on: the recovery console is there
and, under "Advanced options", the non-PAE kernel. Debian's "recovery mode" entries are off: they ask for the root
password, and root is locked.

In both cases, the logo with "Starting…" shows while it boots (Plymouth, in
`usr/share/plymouth/themes/rocola`) and stays until the jukebox opens: `rocola-logo-off.path` closes it once the app is
drawn. On the disk it shows earlier, from GRUB (`/etc/grub.d/06_rocola`), because reading the kernel and the initramfs
is what takes longest on an old PC. That is also why the initramfs leaves out the drivers it has no use for
(`etc/initramfs-tools/hooks/rocola`).

If the stick or the disk cannot be read, after some two minutes the screen says so in plain words and leaves the
initramfs console below (`etc/initramfs-tools/scripts/panic/rocola`).

## If there is no picture, it tries safe mode by itself

On the disk, GRUB counts each boot (`/etc/grub.d/06_rocola`) and, when the jukebox has been on screen for eight
seconds, `rocola-boot-ok` clears the count. If two boots in a row did not get there, because the screen stayed black
and somebody turned it off and on, the third one goes in safe mode. If that works, it stays that way. To try the
other one again: Settings → **Type of screen** → **Automatic**, and then turn it off and on.

## BIOS and UEFI x64

- **BIOS**: GRUB-PC from the MBR. Works on both 32- and 64-bit PCs.
- **UEFI x64**: GRUB-EFI amd64 from the ESP, which loads the **i386 kernel**. (Pure 32-bit UEFI isn't
  supported.)

## Services

These start on their own: `rocola-hostname` (gives the PC a name of its own, `rocola-7f`, taken from its network
card), `rocola-display-setup`, `rocola-music-import` (brings into view the music that travels in the image),
`systemd-networkd` and `bluetooth`. `rocola-ssh` turns network access on only if there is an accepted key (see
[11](11-troubleshooting.en.md)). `mpd.service` and `mpd.socket` are masked: `rocola-session` launches MPD.

Other units are started by the app when needed, and polkit lets it start only those: the installer and the look at
the disks ([04](04-installer.en.md)), the change of screen ([05](05-display-crt-15khz.en.md)) and the keys. The app
and root talk through files in `/run/rocola` (what the app asks) and `/run/rocola-system` (what root answers).
`rocola-usb-music@.service` is started by udev when a stick is plugged in.

## Debugging

To see why the UI didn't start: `journalctl -b -t startx -t rocola-session` and
`/var/log/Xorg.0.log`. `rocola` is in the `systemd-journal` group, so from the console `journalctl`
shows logs for the whole system without root. More in [11](11-troubleshooting.en.md).

Next: [04 · Installer](04-installer.en.md).