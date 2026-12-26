# 12 · Verification (what's tested and what isn't)

*English · [Español](12-verificacion.md)*

How the jukebox is tested and what is tested today. What still depends on physical hardware is at the
end.

## Automated tests

```bash
make app-test      # the app with pytest, no display or audio (SDL's dummy driver and a fake MPD)
make app-lint      # ruff
make os-test       # the OS scripts that run without root (the music import and the EDID reader)
make pc-test       # the program for Windows and Linux
make theme-check   # contrast, accented letters and files of every theme
```

The app's tests also check that every on-screen text is in both languages, that every document has
its pair in the other language and that there are no broken links. CI (`.github/workflows/ci.yml`)
runs ruff, pytest, shellcheck on the scripts and the import test on every push to `main` and every
pull request. The image isn't built in CI: it's heavy, and it's built by hand.

## Trying the image in QEMU

```bash
make rootfs && make image
file out/rocola-i386.img                          # ISO 9660 with a boot sector
podman run --rm -i rocola-builder \
  sh -c 'cat > /tmp/r.img && xorriso -indev /tmp/r.img -report_el_torito plain' < out/rocola-i386.img
                                                  # one BIOS entry and one UEFI entry
qemu-system-i386 -enable-kvm -m 2048 -cdrom out/rocola-i386.img          # BIOS
qemu-system-x86_64 -enable-kvm -m 2048 \
  -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE.fd \
  -drive if=pflash,format=raw,file=/tmp/vars.fd -cdrom out/rocola-i386.img   # UEFI x64
```

`/tmp/vars.fd` is a copy of `OVMF_VARS.fd`; the OVMF paths change from one distribution to another.
With the default entry, the jukebox comes up full screen with MPD connected; with no music, it says so
and points to the menu to import songs.

To avoid doing it by hand, `image/qemu-test.py` boots the image, waits for the jukebox to open and answer a key, and
leaves the pictures in `out/qemu/`:

```bash
make qemu-test                                   # the image, via BIOS and UEFI, and installing on an empty disk
image/qemu-test.py live --firmware uefi          # just one thing; with --key safe, the safe mode
image/qemu-test.py install --firmware bios       # installs and boots from that disk alone
```

It does not replace looking at the pictures, and it does not cover the sound, sticks with music or updating.

## The installer, unattended

`rocola-selftest.service` runs the installer in unattended mode when the kernel boots with
`rocola.selftest`; on any other boot it exits without doing anything. To try it:

1. Boot the ISO in QEMU with a second, empty disk of 14 GB or more.
2. In the GRUB menu, edit the entry (`e` key) and add `rocola.selftest` and
   `rocola.selftest.target=/dev/sdX` with the empty disk (`/dev/sdb` by default) to the `linux` line.
   With `rocola.selftest.keep_music=yes` it reinstalls keeping `/music`.
3. The console shows the partition table, the end of the installer's log and `SELFTEST_RESULT: OK`
   (or `FAIL(<code>)`), and the machine powers off.
4. Boot from that disk alone: the jukebox opens on its own, via BIOS and via UEFI.

## What is tested

In QEMU/KVM, with the ISO of version 0.2.0 built from the repository:

- **Booting from a stick** made with the program, via BIOS, and with the plain ISO, via UEFI x64: the short menu, the
  logo and the library, with the music of the same stick or the sample music.
- **Installing from the screen** to an empty disk, with the songs loaded while trying it, and **over the network** with
  the program's functions. The disk boots on its own, via BIOS and via UEFI x64.
- **Updating**: the music, the theme and the access keys are kept, and no song is duplicated.
- **A second stick** with 41 songs: the notices of the copy, `TEMA01.MP3`, the cover, the photos that stay out and an
  unknown key, which asks for permission on the screen.
- **Screen type**: switching to 15 kHz shows the test card and, with nothing pressed, goes back to the previous one.
- **Safe mode**: after two starts cut short before it opened, the third goes in by itself and stays that way.
- **Sound**: the greeting at the start and a song, measured on QEMU's recording.
- **When the stick cannot be read**, the plain message instead of the logo.

In QEMU, UEFI places USB 3 where a 32-bit kernel cannot reach: try it with `-device usb-ehci`.

The program for Windows and Linux has its own tests (`make pc-test`): the stick it makes is checked with `fsck.vfat`. It
has not been tried on Windows yet, nor writing a real stick.

From earlier versions, also in QEMU, and not repeated on this one:

- **Changing the theme** from the menu, live via BIOS and via UEFI; on the installed disk the chosen theme is still
  there after a restart.
- **Live boot** to the full-screen jukebox with MPD connected, with the default entry: via BIOS
  (800×600 through VBE, at 32 and at 16 bits of color) and via UEFI x64 (OVMF's GOP, 1280×800).
  Screenshots: [BIOS](screenshots/qemu-boot-ui.png) and [UEFI](screenshots/qemu-uefi-boot-ui.png).
- **From a Ventoy stick** (1.1.19, normal mode), via BIOS and via UEFI x64: the jukebox opens, the
  installer opens from the menu and doesn't offer the stick as a target, and the disk boots on its own.
  In QEMU via UEFI, use `-device bochs-display`: with `-vga std`, Ventoy leaves the emulated card in an
  unusable mode before it loads the ISO.
- **Sound**: the song picked on screen comes out of the emulated sound card (measured on QEMU's
  recording), live and from the disk.
- **Without KMS or a framebuffer** via BIOS: the jukebox opens with the `vesa` driver. With the KMS entry
  it opens with `modesetting`.
- **Non-PAE kernel**: live, installed and booting from the disk, which keeps only that kernel.
- **With the music partition damaged**, the installed disk still opens and says there is no music.
- **Installing** to an empty disk or to an old one with an MBR and partitions: it partitions, clones, installs GRUB for BIOS and UEFI, and the
  disk boots on its own to the jukebox via BIOS and via UEFI, several times in a row
  ([BIOS](screenshots/installed-bios-boot-ui.png), [UEFI](screenshots/installed-uefi-boot-ui.png)).
  A disk under 14 GB is rejected with a message that says so.
- **Reinstalling while keeping the music**: the songs imported on the disk are still in the library.
- **Importing from a second USB stick**, plugged in at boot or while the jukebox is running: the audio
  gets in whatever its case (`TEMA01.MP3`) and with its covers (a `cover.jpg` appears next to a
  `Folder.jpg`), and photos and folders with no audio stay out
  ([screenshot](screenshots/qemu-bios-usb-import.png)).
- **Preloaded library**: with files in `os/rootfs-overlay/opt/rocola/music/`, the live system shows
  them without plugging anything in.
- **The app on the image**: browsing by artist and album, "Now playing" with the cover, picking a song
  with the queue finished (the chosen one plays), a `[keys]` mapping in `rocola.toml` and
  "Test controls".

## On real hardware

The live system boots on a real PC from a Ventoy stick. Still to be tried:

- 15 kHz video on an arcade monitor or a TV: it depends on the video card and the driver, and QEMU
  can't check it.
- A real USB arcade encoder (the keyboard mapping is tested in QEMU).
- Importing from a second stick, the preloaded library and reinstalling while keeping `/music`.
- What the project is for: an old desktop with a CRT and arcade controls.

Next: [13 · Writing with Rufus](13-rufus-windows.en.md).
