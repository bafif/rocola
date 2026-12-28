# What comes next

*English · [Español](ROADMAP.md)*

Rocola is in beta. This is the order of what follows, and why. What is already out is in the
[notes of each version](https://github.com/bafif/rocola/releases), and what has been tested, in
[Verification](docs/12-verificacion.en.md).

## Next

Things that make it better to use. Each one comes out as soon as it is done: what you download is always the latest of
`main`.

In the jukebox:

- [x] Everything with a stick and a single button, from the first time it is plugged in and when
      installing too.
- [x] Coins that always count, even when the jukebox is idle.
- [ ] More button boards. The ones that act as a keyboard should also be able to write in “Search”, and
      the hints should always show the cabinet's button.
- [ ] Large libraries. Copying whole collections over an old USB port, comparing the music with the room
      on the disk before installing, and a better idea of how long is left.
- [ ] The audio engine, watched: it should come back by itself if it stops, and the screen should say so.

In the program for the PC:

- [x] Looking after the music and the ISO that are on the very stick about to be written.
- [ ] Saying before writing how many songs fit on the chosen stick, and reading the music back at the end.
- [ ] Telling external disks apart better, and those over 2 TB.
- [ ] Being able to cancel at any time, also while the jukebox downloads.
- [ ] Access keys from several computers on the same stick.

## 1.0: tested on a real PC

Almost everything so far was tested on a simulated PC. 1.0 comes out when an old PC, from end to end:

- [ ] boots from the stick and shows the picture well;
- [ ] plays through its speakers and through a Bluetooth one;
- [ ] copies the music from a second stick;
- [ ] installs to the disk and boots from it on its own;
- [ ] updates and keeps the music, the theme and the keys;
- [ ] turns off with its button.

The program lacks the same on Windows: writing a real stick.

**You can help.** If you try it, tell in [Issues](https://github.com/bafif/rocola/issues) which PC it is,
which video card it has and what you saw. What worked is as useful as what did not.

## 15 kHz tubes and arcade controls

The 15 kHz signal and reading a button board are already there. They still have to be tried with an arcade
monitor, a tube TV and a real board. With those at hand, two things follow:

- [ ] Placing the picture from the test card, with the stick. Today it is done on the monitor.
- [ ] Choosing a TV's color standard: PAL-N, NTSC, PAL or PAL-M. Today the choice is between 50 and 60 Hz.

## Later

- [ ] Moving from Debian to Alpine. Debian stopped publishing new versions for 32-bit PCs and Alpine goes
      on. Debian 12 gets fixes until June 2028, so the change can wait until 1.0 is tested. The cost is
      still to be settled: Alpine needs a Pentium 4 or later, and today's kernel also covers older
      processors.
