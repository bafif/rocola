# 13 · Writing with Rufus (Windows)

*English · [Español](13-rufus-windows.md)*

On Windows, the shortest way is the [jukebox's program](15-programa-pc.en.md), which downloads the image, checks it and
writes it. This is for whoever prefers [Rufus](https://rufus.ie). The steps for balenaEtcher, Ventoy and `dd`, and how to
check that the download arrived whole, are in [10 · Flashing the USB drive](10-flashing-usb.en.md).

## The steps

1. **Device**: your USB drive. Double-check which one it is, because it gets completely erased.
2. **Boot selection**: *Disk or ISO image*, then **SELECT** and choose `rocola-i386-<version>.iso`.
3. **START**.
4. *ISOHybrid image detected* shows up. Choose **"Write in DD Image mode"**.
5. Confirm the erase and wait for it to finish.

## Why DD mode

The image already carries everything it takes to boot via BIOS and via UEFI x64, and DD mode copies it byte for byte. In
ISO mode, Rufus builds its own partition and installs its own boot loader on it. With an image made with GRUB, like this
one, the drive may not boot.

If Rufus does not offer DD mode, use balenaEtcher, which always writes that way.

## What each option does

In DD mode they are disabled or Rufus ignores them: none of them has to be touched.

| Rufus option | What it does |
|--------------|--------------|
| **Partition scheme: MBR / GPT** | the partition table Rufus builds; with DD the image's own stays |
| **Target system: BIOS / UEFI** | which kind of boot it prepares the drive for; the image works for both |
| **Add fixes for old BIOSes** | adds a small partition for BIOSes that refuse to boot from USB; the image brings its own boot |
| **Enable UEFI media validation** | adds a program that checks the files at every boot |
| **File system / Cluster size** | the format of the partition Rufus creates |
| **Quick format** | whether it checks for bad blocks when formatting |

## Secure Boot

On a UEFI PC, **turn Secure Boot off** in its settings before booting. It is a protection that only lets signed loaders
run, and the image's, `EFI/BOOT/BOOTX64.EFI`, is not. Over BIOS there is no need. 32-bit UEFI is out of the project's
scope (see [ARCHITECTURE.en.md](../ARCHITECTURE.en.md)).

Next: [14 · Audio](14-audio.en.md).
