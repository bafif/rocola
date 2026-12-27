# 11 · Troubleshooting

*English · [Español](11-troubleshooting.md)*

## Build

**`make rootfs` fails with "exec format error" / i386 won't run**
The host can't run i386 binaries. On x86-64 CPUs they usually run natively; if not, register
binfmt once with your distribution's emulator:
```bash
sudo pacman -S qemu-user-static qemu-user-static-binfmt   # Arch
sudo apt install qemu-user-static                         # Debian / Ubuntu
```

**`make rootfs` fails with `Failed to fetch ... Unable to connect to deb.debian.org`**
A network blip while downloading packages. The Containerfile already retries (`Acquire::Retries` plus
retrying the install with `--fix-missing`); run `make rootfs` again and it usually completes.

**`make image` fails**
The build uses `grub-mkrescue` (xorriso + mtools), **with no privileges or loop devices**. If it fails,
the builder is usually missing `xorriso`/`mtools`/`grub-pc-bin`/`grub-efi-amd64-bin` (they come from
`image/Containerfile.builder`). It doesn't need `--privileged` or `/dev`.

**The image ends up huge**
It is around 650 MiB. If it is much bigger and you built it with `WITH_MUSIC=1`, it is the music in
`os/rootfs-overlay/opt/rocola/music/`.

## Boot

**The PC won't boot from the USB stick**
- Enable USB/Legacy boot in the BIOS; try the boot menu (F12/F8/Esc).
- Re-flash the USB stick (see [10](10-flashing-usb.en.md)); it may have been only partially written.
- On UEFI, turn Secure Boot off: the jukebox's boot loader isn't signed (see [13](13-rufus-windows.en.md)).
- For very old UEFI: use BIOS/CSM mode.
- If it hangs right after the kernel starts on a very old CPU (some Pentium M, VIA C3, AMD
  Geode), try "For technicians" → "Very old PC: CPU without PAE".

**It boots but stays at the console and the jukebox doesn't open**
The UI is launched by the tty1 autologin (`~rocola/.bash_profile` → `startx` → `rocola-session`).
To see the error:
```bash
journalctl -u rocola-display-setup.service -b        # video config
journalctl -b -t startx -t rocola-session
```
It's usually video (see below) or Xorg not starting.

If the UI crashes 5 times within 2 minutes, the autologin stops relaunching it and the console shows
how to proceed. To get to the console on purpose: "For technicians" →
"Recovery console" on the USB stick; on the disk, Esc as soon as it turns on.
The `rocola` user is in the `systemd-journal` group, so `journalctl` there shows logs for the whole
system without root.

## Entering over the network

The jukebox lets nobody in over the network while it has no key. With one, you can enter over SSH as root, with no
passwords.

**Giving it a key.** The easiest is the [program](15-programa-pc.en.md), which puts it on the stick. By hand: on any
stick, a folder called `keys` with your computer's `.pub` file. When it is plugged in, the jukebox shows whose it is
and what it allows, and Choose has to be held for five seconds to accept it. The ones on the very stick it starts from
are accepted by themselves: whoever made that stick already decides what runs.

**Seeing and removing keys.** Settings → Information shows "Network access: ON" with the names, or OFF. They are
removed from there. With no keys, SSH goes off.

```bash
ssh root@<ip>        # the IP is in Information
```

From the stick, the jukebox has a new identity at each boot and `ssh` will complain:
`-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null` avoids that. The official image carries no key.

## Video

**The screen stays black**
- From the stick: in the menu, "If the screen stays black".
- From the disk: turn it off and on twice. The third time it starts in safe mode by itself.
- On an AMD processor with the video inside (an APU), the driver that fails on 32 bits is left out and the picture the PC
  leaves is used. If it still stays black, choose "If the screen stays black" too.

**Arcade monitor or tube TV: "out of range" or stripes**
- Settings → "Type of screen", with another monitor plugged in if needed. If the new signal shows nothing, the previous
  one comes back after 15 seconds.
- Not every card gives 15 kHz (see [05](05-display-crt-15khz.en.md)).

**The picture is off to a side on a tube**
It is adjusted with the monitor's width and position controls. If that is not enough, try another kind of tube with
`MONITOR`, in `/etc/rocola/display.conf` (see [05](05-display-crt-15khz.en.md)).

**A modern monitor looks blurry**
That is safe mode, which uses the resolution the firmware leaves. To try the normal one again on the disk:
Settings → **Type of screen** → **Automatic**, and then turn it off and on.

## Audio

**No sound at all**
- `mpc status` to see whether MPD is playing and `mpc outputs` to see its outputs.
- Check the mixer (`alsamixer`): it may be muted or have the volume at 0.
- On PCs with several outputs, pick the right one from Settings ("Audio output") or set it in
  `/etc/rocola/audio.conf`. The commands to check it over SSH are in [14](14-audio.en.md).

## Controls

**The buttons don't respond / do something else**
- Check whether the encoder is in keyboard or joystick mode; both should work (see
  [06](06-arcade-controls.en.md)).
- Hold any two buttons for five seconds, or eight if there is only one: "Set up the buttons" opens and asks for them one by one.

## Music

**Imported songs don't show up**
- The jukebox says on screen how the copy ended. If it said nothing, the stick could not be read.
- Force a rescan with `mpc update`.
- Check that they were copied to `/music` and that MPD supports the formats.

## Installation

**The installer doesn't list my disk**
- Some uncommon NVMe or RAID disks may need extra modules; if that happens to you, open an issue
  with the model.
- The installation USB stick itself is excluded on purpose.

Something not covered? Open an issue in the repo with the output of `journalctl -b` and the hardware model.