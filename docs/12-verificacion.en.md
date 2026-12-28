# 12 · Verification (what's tested and what isn't)

*English · [Español](12-verificacion.md)*

How the jukebox is tested and what is tested today. What still depends on physical hardware is at the
end.

## Automated tests

```bash
make app-test      # the app with pytest, no display or audio (SDL's dummy driver and a fake MPD)
make app-lint      # ruff
make os-test       # the OS scripts that run without root (music import, video and disks)
make pc-test       # the program for Windows and Linux
make theme-check   # contrast, accented letters and files of every theme
```

The app's tests also check that every on-screen text is in both languages, that every document has
its pair in the other language and that there are no broken links. CI (`.github/workflows/ci.yml`)
runs all of that but `make theme-check`, plus shellcheck on the scripts, on every push to `main` and every pull
request; the program is tested on Linux and on Windows. On `main`, the image is also built and tried in QEMU before it is
published ([02](02-build-pipeline.en.md)).

## Trying the image in QEMU

```bash
make rootfs && make image
make qemu-test                                   # everything: BIOS, UEFI and safe mode, and installing on an empty disk
image/qemu-test.py live --firmware uefi          # just one thing; with --key safe, the safe mode
image/qemu-test.py install --firmware bios       # installs and boots from that disk alone
```

The test boots the image, waits for the jukebox to open and answer a key, and leaves the pictures in `out/qemu/`. It does
not replace looking at them, and it does not cover the sound, sticks with music or updating.

`make qemu-test` runs in a container that brings QEMU and mounts nothing. On a slow or very busy PC, raise the wait with
`QEMU_TIMEOUT=420`. `image/qemu-test.py` runs on its own and uses your system's QEMU.

If something fails, the log has the reason, the last picture in base64 (paste it into `base64 -d > picture.png`) and the
last messages of the console. With `QEMU_FALLBACK=1`, what fails with KVM is tried again with the machine's own
processor and then without KVM, which is slower: that tells a problem of the image from one of the machine that tries it.
That is how GitHub runs it.

To look at something by hand:

```bash
file out/rocola-i386.img                          # ISO 9660 with a boot sector
podman run --rm -i rocola-builder \
  sh -c 'cat > /tmp/r.img && xorriso -indev /tmp/r.img -report_el_torito plain' < out/rocola-i386.img
                                                  # one BIOS entry and one UEFI entry
qemu-system-i386 -enable-kvm -m 2048 -cdrom out/rocola-i386.img          # BIOS
qemu-system-x86_64 -enable-kvm -m 2048 \
  -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE.fd \
  -drive if=pflash,format=raw,file=/tmp/vars.fd -cdrom out/rocola-i386.img   # UEFI x64
```

`/tmp/vars.fd` is a copy of `OVMF_VARS.fd`; the OVMF paths change from one distribution to another. The jukebox comes up
full screen and, with no music of your own, shows the sample songs.

Two cases take one more option, both via UEFI:

- **A stick over USB**: `-device usb-ehci`. USB 3 ends up where a 32-bit kernel cannot reach.
- **A Ventoy stick**: `-device bochs-display`. With `-vga std`, Ventoy leaves the simulated card unusable before it loads
  the image.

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

In QEMU with KVM, on the 0.2.0 image:

| What | What was checked |
|------|------------------|
| Booting from the stick | short menu, logo and library: via BIOS, with a stick made with the program and its music; via UEFI x64, with the plain image ([BIOS](screenshots/qemu-boot-ui.png), [UEFI](screenshots/qemu-uefi-boot-ui.png)) |
| Installing from the screen | on an empty disk, with the songs loaded while trying it; the disk boots on its own via BIOS and via UEFI x64 ([BIOS](screenshots/installed-bios-boot-ui.png), [UEFI](screenshots/installed-uefi-boot-ui.png)) |
| Installing over the network | with the program's functions; the disk boots the same way |
| Updating | the music, the theme and the access keys stay, and no song is duplicated |
| Copying a second stick | 41 songs, `TEMA01.MP3` and the cover; the photos stay out and an unknown key asks for permission ([screenshot](screenshots/qemu-bios-usb-import.png)) |
| Type of screen | switching to 15 kHz shows the test card and, with nothing pressed, goes back to the previous one |
| Safe mode | after two starts cut short before it opened, the third goes in by itself and stays that way |
| Sound | the greeting at the start and a song, measured on QEMU's recording |
| A stick that cannot be read | a plain message instead of the logo |

With 0.1.3 or an earlier one, not repeated yet on 0.2.0:

| What | What was checked |
|------|------------------|
| A Ventoy stick (1.1.19, normal mode) | it opens via BIOS and via UEFI x64, is not offered as a target, and the installed disk boots on its own |
| Non-PAE kernel | live, installed and booting from the disk, which keeps only that kernel |
| An old disk with an MBR and partitions | it installs, and boots via BIOS and via UEFI x64 |
| A disk under 14 GB | it is rejected with a message that says so |
| The music partition damaged | the jukebox still opens and says there is no music |
| Without KMS or a framebuffer, via BIOS | it opens with the `vesa` driver; it also shows at 16 bits of color |
| Music preloaded in the image | it shows up without plugging anything in |
| The theme chosen on screen | it is still there after restarting the installed disk |
| A `[keys]` in `rocola.toml` and "Test controls" | the changed key does what it says |

The program for Windows and Linux has its own tests, and the stick it makes is checked with `fsck.vfat`.

## What is left to test

| What | Why QEMU is not enough |
|------|------------------------|
| A whole old PC, from the stick to the disk | the video card, the BIOS and the disks are real ones |
| A PC with integrated AMD video | the driver that fails is left out, and it has to be seen with the default video of 0.2.0 |
| An arcade monitor or a tube TV at 15 kHz | it depends on the card and its driver |
| A button board with its USB encoder | the buttons were tried with a keyboard and with tests |
| A Bluetooth speaker | QEMU has no Bluetooth |
| The program on Windows, writing a real stick | its tests run on Windows, the writing does not |

On a real PC, the live system of an earlier version was seen working from a Ventoy stick. If you try it on yours, tell us
in [Issues](https://github.com/bafif/rocola/issues) which PC it is, which video card it has and what you saw.

Next: [13 · Writing with Rufus](13-rufus-windows.en.md).
