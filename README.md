<div align="center">

<img src="docs/logo/rocola-icono.svg" width="96" alt="">

# Rocola

**Turn an old desktop PC into a jukebox with a single USB stick.**<br>
[Español](README.es.md) · [Site](https://bafif.github.io/rocola/en/) · [Download](https://github.com/bafif/rocola/releases/latest) · [Install](#install) ·
[How to use it](#how-to-use-it)

</div>

Boot an old PC from the stick and a full-screen jukebox comes up, ready to play. When you decide to, a guided
installer copies it to the internal disk: from then on the PC starts straight into the jukebox, driven with arcade
controls, on a modern monitor or a CRT. It plays through analog, HDMI, USB or Bluetooth speakers and speaks English
and Spanish.

<table align="center">
<tr><td align="center"><img src="landing/en/video/ambar.webp" width="400" alt="The jukebox in the Ámbar theme: a song is picked in the library and starts playing."><br><b>Ámbar</b> · Late 1940s</td>
<td align="center"><img src="landing/en/video/cromo.webp" width="400" alt="The jukebox in the Cromo theme: a song is picked in the library and starts playing."><br><b>Cromo</b> · Mid 1950s</td></tr>
<tr><td align="center"><img src="landing/en/video/neon.webp" width="400" alt="The jukebox in the Neón theme: a song is picked in the library and starts playing."><br><b>Neón</b> · 1960s and 70s</td>
<td align="center"><img src="landing/en/video/display.webp" width="400" alt="The jukebox in the Display theme: a song is picked in the library and starts playing."><br><b>Display</b> · 1980s</td></tr>
</table>

## Why Rocola

- **Four themes, four eras.** Ámbar (late 1940s), Cromo (mid 1950s), Neón (1960s and 70s) and Display (1980s) change
  everything on screen; «Theme», in Settings, picks it, and [you can make your own](docs/09-branding-theming.en.md).
  [Videos](https://bafif.github.io/rocola/en/#themes).
- **Try it without touching the disk.** The live system runs in RAM on top of the stick's read-only image: nothing
  is written to the PC until you install.
- **It never wipes a disk on its own.** The installer opens only by hand, from Settings, and only from the stick; it
  shows what is on each disk, and a button has to be held for five seconds. Updating keeps the music and the settings.
- **Made for old PCs.** Debian i386 with a PAE kernel and a non-PAE fallback, about 2 GB of RAM, and boot over BIOS
  (32- and 64-bit PCs) or UEFI x64.
- **A stick and one button are enough.** Arcade encoders that show up as a keyboard or as a joystick work at the same
  time, and «Set up the buttons» asks for them one by one, on the screen.
- **CRTs too.** VGA monitors and 15 kHz arcade or TV screens: the screen type is chosen in Settings and, if there is no
  picture, it goes back to the previous one by itself. 15 kHz depends on the video card and its driver.
- **For a home or for a venue.** With or without coins, and with a short menu for guests apart from the owner's.
- **Music that stays.** Preloaded in the image, or copied from a second USB stick as soon as you plug it in. Once
  installed, it lives in a `/music` partition that survives reinstalls.

## Install

You need a USB stick of 1 GB or more (**it gets erased**).

**With the program for Windows and Linux.** It downloads the jukebox, checks it, writes it and, if you want, adds your
music:

- **Windows 10 or 11:** download `Rocola.exe` from the
  [latest release](https://github.com/bafif/rocola/releases/latest) and open it.
- **Linux:** download [`rocola_pc.py`](desktop/rocola_pc.py) and run `python3 rocola_pc.py`; with `--tui`, in the
  terminal.

The guide is in [The program for Windows and Linux](docs/15-programa-pc.en.md).

**With another tool.** Download `rocola-i386-<version>.iso` and its `SHA256SUMS.txt` from the same page and write it with
[Rufus in DD mode](docs/13-rufus-windows.en.md), Ventoy, balenaEtcher or `dd`: the steps for each are in
[Flashing the USB stick](docs/10-flashing-usb.en.md).

On a UEFI PC, turn Secure Boot off: the boot loader isn't signed.

### Building the image

With Podman (rootless is enough) and `make`; everything else runs in containers:

```sh
git clone https://github.com/bafif/rocola && cd rocola
make rootfs                # the OS as a container image (FROM i386/debian:bookworm)
make image                 # out/rocola-i386.img: a hybrid ISO for BIOS and UEFI x64
make flash DEV=/dev/sdX    # writes it to the stick (erases it)
```

Details in [Build pipeline](docs/02-build-pipeline.en.md).

## How to use it

1. **Boot the old PC from the stick**, from its boot menu or by changing the boot order. It opens by itself in Spanish;
   for English, pick «Rocola in English».
2. **Play music.** Plug in a second stick with songs: they are copied by themselves and the screen says when to take it
   out. The arrows and Enter move and pick; F10 opens the menu. The arcade buttons are in
   [Arcade controls](docs/06-arcade-controls.en.md).
3. **Install it.** Hold F10, or the Menu button, for three seconds to open the settings and choose «Install to disk».
   Pick the disk (14 GB or more), confirm by holding the button and, when it finishes, take the stick out: from then
   on the PC starts straight into the jukebox. No keyboard needed.

## Status

- **Beta.** In QEMU/KVM it works end to end: it boots over BIOS and UEFI x64, installs from the screen or over the
  network to a disk that then boots on its own, takes the music from a second stick and, when updating, keeps the
  music, the theme and the keys.
- **On real hardware**, the live system of an earlier version booted from a Ventoy stick. Not tried there yet: 15 kHz
  on a CRT, an arcade encoder and installing. The program has not been tried on Windows yet.
- **What comes next** is in the [roadmap](ROADMAP.en.md).

## More documentation

- [Architecture](ARCHITECTURE.en.md): how the pieces fit together, the main decisions and the repository layout.
- [Overview](docs/01-overview.en.md): goals, non-goals and glossary.
- [Build pipeline](docs/02-build-pipeline.en.md): from the container to the image, and the release files.
- [Boot and live mode](docs/03-boot-and-live.en.md): the boot chain, the boot menu and recovery.
- [Installer](docs/04-installer.en.md): its steps, the partitions, updating and the unattended mode.
- [Video](docs/05-display-crt-15khz.en.md): VGA, 15 kHz CRTs and the video driver.
- [Arcade controls](docs/06-arcade-controls.en.md): the buttons, remapping them and testing them.
- [The app](docs/07-rocola-app.en.md): the screens, the language, the settings and local development.
- [Music](docs/08-music-management.en.md): preloading it, importing it from a stick and organizing it.
- [Themes](docs/09-branding-theming.en.md): the theme format, kinds of display, effects and tools.
- [Flashing the USB stick](docs/10-flashing-usb.en.md): every tool, checking the stick and trying it in QEMU.
- [Troubleshooting](docs/11-troubleshooting.en.md): build, boot, video, audio, controls and SSH for debugging.
- [Verification](docs/12-verificacion.en.md): the tests, and what is tested in QEMU and on real hardware.
- [Rufus on Windows](docs/13-rufus-windows.en.md): DD mode and what each option means.
- [Audio](docs/14-audio.en.md): PipeWire, choosing the output and Bluetooth.
- [The program for Windows and Linux](docs/15-programa-pc.en.md): preparing the stick and installing over the network.

## License

[MIT](LICENSE) © 2026 Bautista D. Fiori
