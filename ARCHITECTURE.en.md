# Rocola Architecture

*English · [Español](ARCHITECTURE.md)*

This document describes the system design: how the image is built, how it boots, how it gets installed,
and how the subsystems fit together. For the details of each part, see [`docs/`](docs/).

## 1. Goal and constraints

A **bootable USB stick** that turns an old desktop PC into a dedicated **jukebox**.

| Constraint | Decision |
|-------------|----------|
| Old hardware (~2 GB RAM, 32-bit) | Debian **i386**, `686-pae` kernel (non-PAE `686` fallback) |
| OS base | **Container image `FROM i386/debian:bookworm`** (Podman; bookworm still ships a bootable i386 kernel; trixie dropped it) |
| Boot | **BIOS** (32- and 64-bit PCs) **+ UEFI x64** (`grub-efi-amd64` loads an i386 kernel) |
| Monitors | **31 kHz VGA + 15 kHz arcade/TV**, recognized by itself; when in doubt, it tries and asks |
| Controls | USB **keyboard and/or joystick** encoder, autodetected (SDL) |
| App | **Custom SDL2 UI** (Python + pygame-ce) on top of **MPD** |
| Installation | **Live on the USB stick + installing from the same screen** (never auto-formats), or over the network |
| Music | **From another stick**, **on the same stick** or **preloaded**; once installed, on a persistent partition |
| Privileges | The app is not root: it asks through files in `/run`, and polkit lets it start a few units |

## 2. Build pipeline (container → USB stick)

```
┌──────────────────────────────────────────────────────────────────────┐
│ os/Containerfile  (FROM i386/debian:bookworm)                          │
│   · minimal packages (Xorg, MPD, SDL2/pygame, GRUB…)                   │
│   · rootfs-overlay/  (systemd units, autologin, mpd.conf, xorg, app)   │
└───────────────┬──────────────────────────────────────────────────────┘
                │  podman build  →  podman export
                ▼
        out/rootfs.tar
                │
                │  image/Containerfile.builder (mksquashfs + xorriso + grub-mkrescue)
                ▼  build-image.sh   (REGULAR container, unprivileged; in and out via podman cp)
        out/rocola-i386.img  (hybrid ISO / isohybrid)
          · El Torito BIOS (GRUB i386-pc core) + UEFI x64 (BOOTX64.EFI)
          · /live/{vmlinuz,initrd.img,filesystem.squashfs}  (live-boot, RAM overlay)
                │  make flash  (dd / Etcher)
                ▼
        BOOTABLE USB STICK
```

The two decisions that matter most:
- **The OS is a container image.** All of the userland, the configuration and the app live in `os/`.
  The kernel, `live-boot` and GRUB are installed inside that same image so the exported rootfs is
  enough on its own.
- **Packaging into `.img`** (`mksquashfs` and `grub-mkrescue`) runs in a separate, ordinary, rootless
  container: `grub-mkrescue` builds the hybrid ISO in user space (xorriso and mtools), with no loop
  devices or privileges. The container doesn't mount the repo: the rootfs goes in and the image comes
  out via `podman cp`. That's why the build works on WSL2 and in CI, and the host needs nothing but
  Podman. Installing to disk (partitioning, `grub-install`) is done by the installer on the
  already-booted system, where there's a real `/dev/sdX`.

Details: [docs/02-build-pipeline.en.md](docs/02-build-pipeline.en.md).

## 3. Boot and "live" mode

```
Power on + USB stick
   └─► GRUB (BIOS or UEFI x64)
         └─► i386 kernel + initrd (live-boot)
               └─► mounts filesystem.squashfs with an overlay in RAM/tmpfs  (doesn't write to the USB)
                     └─► systemd: rocola-display-setup (recognizes the screen)
                           └─► autologin of `rocola` on tty1 → startx → rocola-session
                                 └─► PipeWire + MPD (in the session)  +  fullscreen SDL2 app
```

- **Live-boot, squashfs and overlay**: the system runs in RAM, so it barely writes to the USB
  stick or wears it out, and you can try everything before installing.
- **Direct boot, no desktop**: just `Xorg` and the app in fullscreen, which is what an i386
  machine with 2 GB can handle well.

Details: [docs/03-boot-and-live.en.md](docs/03-boot-and-live.en.md).

## 4. Installing to the disk

It is triggered by hand from the live jukebox (Settings → "Install to disk") and takes the stick and one button.

```
app (user rocola)                             root
  "Install to disk" ────► rocola-disk-probe ──► what is on each disk
  choose disk, update or from scratch, music
  hold Choose 5 s ──────► install.conf ──► rocola-install --answers
        ▲                                         1. checks that the disk is the chosen one
        └────────── progress (install.json) ◄──── 2. partitions (GPT): BIOSBOOT · ESP · ROOT · /music
                                                  3. clones the live system with rsync
                                                  4. adds the music and the settings
                                                  5. GRUB for BIOS and UEFI x64, fstab
```

The same answers can come over the network, from the program for Windows and Linux. The installer never formats a disk
unless someone has chosen it and confirmed. Updating keeps the music and the settings.

Details: [docs/04-installer.en.md](docs/04-installer.en.md) and [docs/15-programa-pc.en.md](docs/15-programa-pc.en.md).

## 5. Video subsystem (VGA + 15 kHz)

Both kinds of monitor work without configuring anything:

- The kernel drives the card (KMS), so it can be read which screen is there. A monitor that introduces itself uses its
  modes.
- Something on the VGA output that does not say what it is, is almost always a 15 kHz tube: it gets that signal,
  worked out by switchres, with a **test card**. If nobody presses a button in 15 seconds, the signal of a monitor
  comes back.
- "Type of screen" lets you choose it by hand, with the same way back.
- If two boots from the disk do not reach the screen, the third one goes in safe mode, without touching the card.
- 15 kHz depends on the card and the driver accepting it.

Details: [docs/05-display-crt-15khz.en.md](docs/05-display-crt-15khz.en.md).

## 6. Arcade controls

- Typical USB encoders (iPAC/Xin-Mo/zero-delay) show up as a **keyboard** and/or **joystick**.
- The app uses **SDL2** to read both and **autodetects** whichever device is present.
- Action mapping (up/down, select, back, volume, etc.) with defaults in
  `app/rocola/input.py`, adjustable via `[keys]` and `[buttons]` in `rocola.toml`.

Details: [docs/06-arcade-controls.en.md](docs/06-arcade-controls.en.md).

## 7. The app (UI + audio)

```
┌────────────────────────────┐        IPC (MPD socket)        ┌─────────────┐
│  app/rocola  (SDL2)         │  ───────────────────────────► │   MPD       │
│   · render fullscreen       │  play/pause/next/seek/queue    │  (audio     │
│   · navigation + branding   │  ◄───────────────────────────  │   engine)   │
│   · keyboard/joystick input │        status / library        └─────┬───────┘
└────────────────────────────┘                                      │
                                                            /music (library)
```

- **MPD** handles the library, the queue and playback (lightweight, ideal for i386).
- **The UI** is an MPD client: it shows covers/lists and "now playing", and sends commands.
- It renders at the monitor's native resolution (320×240/640×480 on a CRT, or higher on VGA/modern).
- It speaks Spanish or English: it starts in the system's language (or the one from the "Rocola in
  English" GRUB entry), and "Language / Idioma", in Settings, switches it and saves it in
  `/etc/rocola/language.conf`.

Details: [docs/07-rocola-app.en.md](docs/07-rocola-app.en.md).

## 8. Data and persistence

| Partition | FS | Role | When updating |
|-----------|----|-----|--------------------|
| BIOSBOOT | none | BIOS boot from a GPT disk | rewritten |
| ESP | FAT32 | UEFI boot | rewritten |
| ROOT | ext4 | system (OS clone) | rewritten |
| MUSIC `/music` | ext4 | the music | **stays** |

Reinstalling or updating the OS doesn't erase the music.

Details: [docs/08-music-management.en.md](docs/08-music-management.en.md).

## 9. Repository layout

```
os/         the OS: Containerfile (FROM i386/debian:bookworm) + files overlaid on the root filesystem
image/      packaging: rootfs -> bootable hybrid ISO (squashfs + GRUB BIOS/UEFI)
app/        the jukebox UI (Python + pygame/SDL2), MPD client, input, themes, tests
installer/  what copies the system to the disk; driven by the app, the network or a console
desktop/    the program for Windows and Linux: makes the stick and installs over the network
samples/    the sample music, with where each recording comes from
display/    15 kHz modelines and the VGA/CRT video setup
docs/       one document per subsystem
landing/    the page at bafif.github.io/rocola/ (static, in Spanish and English)
```

Each top-level folder maps to a subsystem of this architecture and has its matching document in
[`docs/`](docs/).
