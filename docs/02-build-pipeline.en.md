# 02 · Build pipeline

*English · [Español](02-build-pipeline.md)*

From code to USB drive in three steps: **OS (container) → rootfs → bootable image**.

```
os/Containerfile ──build──► OS image ───────export──► out/rootfs.tar
                                                          │
                    image/build-image.sh (unprivileged)   │
                                                          ▼
                                               out/rocola-i386.img ──flash──► USB stick
```

## Host requirements

- **Podman** (rootless is fine) and **make**. That's it.
- On **x86-64** CPUs, `linux/386` containers run natively (no emulator needed).
  On hosts that can't, register binfmt once with your distribution's `qemu-user-static` (on Arch,
  `qemu-user-static` and `qemu-user-static-binfmt`; on Debian and Ubuntu, `qemu-user-static`).
- `make image` runs in a **regular** container: it doesn't need `--privileged`, loop devices or
  `/dev` (it uses `grub-mkrescue`). That's why it works on **WSL2** and in CI. It doesn't mount
  anything from the repo either: the rootfs goes in and the image comes out via `podman cp`.

## Step 1 — OS as a container image (`make rootfs`)

`os/Containerfile` starts from `i386/debian:bookworm` and installs the minimal set (see
`os/packages.list`): Xorg, MPD, SDL2/pygame, the `linux-image-686-pae` and `linux-image-686` kernels
(the latter as a non-PAE fallback), `live-boot`, GRUB, etc. If an initrd ends up without `live-boot`,
the build stops right there. Then it copies `os/rootfs-overlay/` (configs, systemd units, the app)
on top of the rootfs.

`make rootfs WITH_MUSIC=1` adds to the image the music in `os/rootfs-overlay/opt/rocola/music/`. Without
that option it stays out, so a song forgotten there does not end up published (see
[08](08-music-management.en.md)).

> Why bookworm: Debian 13 (trixie) dropped the i386 kernel/installer. For a **bootable** i386
> system, bookworm is the right base.

## Step 2 — Export the rootfs (`make export`)

`podman create` + `podman export` dump the image's filesystem to `out/rootfs.tar`. Since the
kernel, `live-boot` and GRUB were installed in step 1, the rootfs is **self-contained**.

## Step 3 — Build the bootable image (`make image`)

`image/Containerfile.builder` brings the tooling (`mksquashfs`, `xorriso`, `mtools`, `grub-pc-bin`,
`grub-efi-amd64-bin`). `make image` creates the container, copies `rootfs.tar` into `/work` with
`podman cp`, starts it and pulls `rocola-i386.img` out the same way. `build-image.sh`:

1. Unpacks `rootfs.tar`.
2. `mksquashfs` → `filesystem.squashfs` (includes `/boot`, so the **installed** system has
   a kernel+initrd when it's cloned from the live root).
3. Copies kernel+initrd to `/live/` and writes `boot/grub/grub.cfg` with the menu entries (see
   [03 · Boot menu](03-boot-and-live.en.md#boot-menu)).
4. **`grub-mkrescue`** assembles `rocola-i386.img`: a **hybrid ISO (isohybrid)** with El Torito for
   **BIOS** (i386-pc GRUB core) **and x64 UEFI** (EFI image + `/EFI/BOOT/BOOTX64.EFI`).

`grub-mkrescue` works in user space (xorriso and mtools), so no loop devices are needed: on WSL2
and in CI, `losetup -P` doesn't create the partition nodes.

Result: `out/rocola-i386.img`, a hybrid ISO bootable via BIOS and x64 UEFI.

`make image` reuses the OS image if it already exists, without rebuilding it. After changing anything
in `os/`, `app/`, `installer/` or `display/`, run `make rootfs` before `make image`.

## Step 4 — Flash (`make flash DEV=/dev/sdX`)

`dd` the image to the USB drive. See [10 · Flashing the USB drive](10-flashing-usb.en.md).

## Publishing a release

A GitHub release has three files: the image, `Rocola.exe` and `SHA256SUMS.txt`, with the sums of the
other two. The number lives in `app/rocola/__init__.py`, `app/pyproject.toml` and
`desktop/rocola_pc.py`, and it is changed before building the image.

1. `make release VERSION=vX.Y.Z` copies the image as `out/release/rocola-i386-<version>.iso` and writes
   its `SHA256SUMS.txt`. The `.iso` extension is so Windows, Rufus and Ventoy recognize it; the content is
   the same `.img`.
2. GitHub's `desktop` workflow (`.github/workflows/desktop.yml`) builds `Rocola.exe`. It is run by hand on
   the commit of the release.
3. Download `Rocola.exe` next to the image and redo the sums in that folder:

   ```bash
   sha256sum rocola-i386-*.iso Rocola.exe > SHA256SUMS.txt
   ```

4. Create the release on GitHub with its notes and the three files.
5. Only then push to `main` the change to `landing/` with the new link. The page publishes itself on every
   change, and its download button names the release.

## Quick check

```bash
file out/rocola-i386.img          # ISO 9660 / boot sector (isohybrid)
xorriso -indev out/rocola-i386.img -report_el_torito plain   # BIOS + UEFI entries
make qemu-test                    # boots it in QEMU via BIOS and UEFI, and tries the installation
```

The details of that test, and how to do it by hand, are in [12 · Verification](12-verificacion.en.md).

> The `.img` is a hybrid ISO: it boots just the same when written to a USB drive with `dd`
> (`dd if=…img of=/dev/sdX`).

Next: [03 · Boot and live mode](03-boot-and-live.en.md).