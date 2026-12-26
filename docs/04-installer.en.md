# 04 · Installing to the disk

*English · [Español](04-installer.md)*

Copies the jukebox from the stick to the PC's disk, which starts it on its own from then on. It **never**
formats a disk nobody chose: it is chosen on screen and confirmed by holding a button for five seconds.

## From the jukebox

The stick and one button are enough; no keyboard is needed.

1. Settings (hold Menu for three seconds) → **Install to disk**. The option is there only when the jukebox runs from the USB
   stick.
2. **The disk.** The list gives the brand, the size and what is inside ("Windows, Photos · 212 GB used"). The
   USB stick is not listed, and disks under 14 GB are shown as "too small".
3. **If there is a jukebox on that disk already**, it offers two things: "Update this jukebox", which replaces the
   program and keeps everything, or "Install from scratch".
4. **If music was loaded while trying it**, it asks whether to take it to the disk. The sample music is never
   copied.
5. **Confirming.** With the disk and its contents in sight, Choose has to be held for five seconds; three if it is
   empty or it is an update, where nothing is lost. Letting go before does nothing.
6. The screen shows how far it is and how long is left. When it ends, take the USB stick out and press Choose to
   restart.

The language and the type of screen are the ones the jukebox has at that moment; both can be changed later from the
menu.

## From another computer

The [program for Windows and Linux](15-programa-pc.en.md) does the same over the network on a PC that already
started from the USB stick, if that stick carries the computer's key. The jukebox says so on its screen: "Another
computer is installing me. DO NOT TURN IT OFF".

Preparing several identical jukeboxes at once is not done: they are installed one by one.

## From a console

`systemctl start rocola-installer-console` opens the same installer in text mode (`whiptail`), with a keyboard, on
tty8. There the confirmation is typed: ERASE.

## How it works

The app runs as the `rocola` user, with no permission over the disks. It leaves the answers in a file and asks
systemd to start a unit; polkit lets it start only these:

| Unit | What it does |
|------|--------------|
| `rocola-disk-probe.service` | looks at each disk by mounting it read-only and writes what is there to `/run/rocola-system/disks.json` |
| `rocola-installer.service` | reads `/run/rocola/install.conf`, checks each answer and runs `rocola-install --answers` |

The installer checks again that the disk is the one that was chosen (by its serial number or, without one, by its
size and model): if somebody moved a cable in between, it does not write. The progress goes to
`/run/rocola-system/install.json`, which is what the screen and the program show.

Then it partitions, clones the live system with `rsync`, installs GRUB for BIOS and for UEFI x64 and writes
`/etc/fstab` by UUID. If the USB stick started in safe mode, so does the disk ([03](03-boot-and-live.en.md)); with
the non-PAE kernel, only that kernel stays.

## Partition layout and why

| Part | Type | Reason |
|------|------|--------|
| BIOSBOOT | `ef02` (2 MiB, no FS) | **required to boot via BIOS from GPT**: GRUB embeds its `core.img` there (GPT has no post-MBR gap like MBR does). Without it, `grub-install --target=i386-pc` fails. |
| ESP | FAT32 (`ef00`) | required to boot via UEFI x64 (`/EFI/BOOT/BOOTX64.EFI`) |
| ROOT | ext4 | system; it's **rewritten** on every (re)install |
| `/music` | ext4 | the music; **persists** across reinstalls |

With `/music` on its own partition you can update the OS without losing the music. And the GPT layout with the BIOS
Boot Partition plus the ESP lets the same disk boot via BIOS and via UEFI x64. When installing from a BIOS boot, the
protective MBR is marked active, because many old BIOSes won't boot a disk without that flag.

A jukebox gets switched off at the wall, so a damaged disk must not keep it from opening: the check at boot repairs
on its own (`fsck.repair=yes`), and `/music` and the ESP are `nofail` in `/etc/fstab`.

The full install (partitioning, cloning, GRUB) is tested in QEMU, and the resulting disk boots to the UI via BIOS
and via UEFI (see [12 · Verification](12-verificacion.en.md)).

## Updating

It is the same installation on a disk that already has a jukebox. It rewrites the system and keeps the `/music`
partition and the settings: buttons, speakers (paired Bluetooth ones too), type of screen, language, theme, name,
access keys and the use with coins. If it is cut half way, the music is still there and the installer finds it the
next time ("there is a half updated jukebox").

## Unattended mode (test / CI)

To validate the installer without intervention (QEMU/CI), `rocola-install` accepts environment variables that
replace the TUI prompts:

```bash
ROCOLA_UNATTENDED=1 ROCOLA_TARGET=/dev/sdX \
  ROCOLA_KEEP_MUSIC=no ROCOLA_DISPLAY=auto  rocola-install
```

`ROCOLA_LANG=en` (or `es`) also sets the language of the installed jukebox; without it, the jukebox
follows its locale.

It's not used in normal operation: the jukebox menu always launches the interactive flow with confirmation. It's used
by the test harness (`rocola-selftest.service`, which is only activated with `rocola.selftest` on the kernel command
line); see [12 · Verification](12-verificacion.en.md).

Next: [05 · VGA and 15 kHz video](05-display-crt-15khz.en.md).