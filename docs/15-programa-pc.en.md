# 15 · The program for Windows and Linux

*English · [Español](15-programa-pc.md)*

It makes the jukebox's USB stick, puts music and keys on it, and installs over the network a jukebox that has already
started. It has a window and also a version for the terminal; both do the same.

## Opening it

| System | How |
|--------|-----|
| Windows 10 or 11 | download `Rocola.exe` from [Releases](https://github.com/bafif/rocola/releases/latest) and open it. It asks for administrator permission, because it writes disks. It is not signed: Windows says it does not know it (More info → Run anyway) |
| Linux | download [`rocola_pc.py`](../desktop/rocola_pc.py) and run `python3 rocola_pc.py` |
| The terminal, on either | `python3 rocola_pc.py --tui` |

It is a single Python file (3.9 or later) with nothing else to install. On Linux the window uses Tk (`python3-tk` on
Debian and Ubuntu, `tk` on Arch); without it, the terminal version opens.

## Making a stick

1. **The jukebox.** It downloads the latest version and checks that it is the published one, or uses an ISO you
   already have.
2. **The music.** The folders you choose, with everything inside.
3. **The keys.** Optional: they are for entering the jukebox over the network. It can make one for this computer.
4. **The stick.** Only sticks and cards are listed; the computer's own disk is never offered. Each one shows its name,
   its size and what is inside.
5. **Confirming.** If it has something, its name has to be typed to erase it. If it is empty, a button is enough.

It writes, reads back what it wrote to check it, and tells you. On Linux it asks for the password at that moment
(`pkexec` or `sudo`): only the part that writes runs with permission, and it checks again that the stick is the chosen
one.

In the end the stick has the jukebox and an ordinary partition, `ROCOLA_DATA`, with the folders `Música` and `claves`.
It looks like any stick, and songs can be added without writing it again.

## Putting music or keys on a stick

It copies them to any stick, or to the jukebox's, without erasing anything it has. With an ordinary one, the jukebox
copies the music when it is plugged in, and asks before accepting the keys.

## Installing over the network

It is for a PC that is awkward to use where it stands. It has to have started from a stick with this computer's key,
and be on the same network.

1. It lists the jukeboxes it finds ("Rocola 7F · from the stick"). **Make it sound** makes it play its sound, to tell
   which one it is. If it does not show up, type its address, which is in Information.
2. Choose the disk, seeing what it has. If there was a jukebox already, it offers to update it without losing
   anything.
3. The jukebox shows "Another computer is installing me. DO NOT TURN IT OFF", and the progress is seen on both sides.
   If the network goes down, it goes on by itself.

It uses the OpenSSH client, which Windows 10 and 11 bring. The identity of the jukebox is not checked, because from
the stick it changes at each boot: no password or secret is sent to it.

## How it works

- The ISO goes to the start of the disk as it is, and the data partition is added to its partition table. That
  partition is FAT32 and is made in one pass, without mounting it. Songs over 4 GB are left out.
- The first megabyte is written last: if something stops half way, the stick does not half start.
- Jukeboxes are found by asking the whole network over UDP (port 47377). Only those with network access on answer, and
  they say the name, the version and whether they run from a stick.
- `make pc-test` runs its tests. The `.exe` is made by GitHub Actions for every release (`desktop.yml`).

## What is tested

It is in [12 · Verification](12-verificacion.en.md).
