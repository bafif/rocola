# 05 · Video: monitors, TVs and 15 kHz tubes

*English · [Español](05-display-crt-15khz.md)*

The jukebox recognizes by itself which screen is plugged in and gives it the signal that screen takes. When it
cannot be sure, it tries and asks: if nobody answers, it goes back to the previous signal.

## The problem

- A PC monitor says over the cable what it is and what it takes (its **EDID**).
- An arcade monitor or a tube TV says nothing and works at **15 kHz**, less than half of a PC monitor. That signal
  has to be worked out on purpose.
- A PC signal on a 15 kHz tube shows nothing, and can damage it if it lasts. The other way round, 15 kHz on a PC
  monitor only gives an "out of range" message.

## What it does at each boot

`rocola-display-setup` looks at what is connected:

| What it finds | What it does |
|---------------|--------------|
| A monitor that introduces itself | uses its modes; on one with many lines, a lighter one (1280×720 or so), so an old PC does not draw more than needed |
| A PC tube monitor | 800×600 or 640×480, with the theme's variant for tubes |
| A TV output on the card (composite, S-Video) | the TV signal, with the theme's variant for TVs |
| Something on the VGA output that does not say what it is | almost always a TV or an arcade cabinet: it tries 15 kHz and shows the **test card** |
| Nothing it can read | the signal of a PC monitor |

The **test card** has a frame at the edges, a circle that must look round and a grey scale. "Does it look right?
Press any button": with a button, that signal is kept. If nobody presses one in fifteen seconds, the signal of a PC
monitor comes back.

## Choosing it by hand

Settings → **Type of screen**: Automatic, PC monitor, Arcade or tube TV at 60 Hz (NTSC), at 50 Hz (PAL), and TV with
a VGA converter. The chosen one goes on trial with the same test card, so a mistake leaves nobody without a picture;
if the power goes out in between, the previous one comes back too.

The choice is saved in `/etc/rocola/display.conf`:

| Line | Values |
|------|--------|
| `MODE` | `auto`, `vga`, `crt15`, `tv` |
| `TV_STANDARD` | `ntsc` (640×480 interlaced at 60 Hz) or `pal` (768×576 interlaced at 50 Hz) |
| `PREFERRED_RES` | another 15 kHz resolution: `320x240_60`, `640x480i_60`, `384x288_50`, `768x576i_50` |
| `MONITOR` | the kind of tube switchres works it out for, `arcade_15` for example; `generic_15` by default |

## Where the 15 kHz signal comes from

[switchres](https://github.com/antonioginer/switchres) works it out for the resolution and the rate asked for. If it
cannot, the fixed modelines in `display/modelines/15khz.conf` are used.

Every tube shows the picture a little differently. If it is off to a side, it is adjusted with the monitor's width and
position controls, and if that is not enough, with another kind of tube in `MONITOR`.

## Video driver

- Normally the kernel drives the card (KMS) and Xorg uses `modesetting`. It is needed to recognize the screen and to
  give 15 kHz.
- The `amdgpu` driver is left out (`modprobe.blacklist=amdgpu`) because on i386 it hangs several cards. Those PCs,
  and the ones the kernel does not know, use `fbdev` on the picture the firmware leaves (800×600, for example).
- If over BIOS there is no such picture or it has 24 bits, which Xorg does not take, `vesa` is used. That driver does
  not work over UEFI.
- **Safe mode** (`nomodeset`) does not touch the card. On the stick it is an entry of the menu; on the disk it comes
  by itself after two boots with no picture ([03](03-boot-and-live.en.md)). Without KMS the screen cannot be
  recognized and there is no 15 kHz, and "Type of screen" says so.

## Components

- `display/rocola-display-setup`: decides and writes the Xorg config. It leaves in `/run/rocola-system/display.json`
  which screen it found, which is where the app takes the theme's variant from.
- `display/rocola-edid`: reads the EDID of each connector (`--kind` says whether it is flat, a tube or 15 kHz).
- `rocola-display-apply`: what runs when it is changed on screen (`try`, `confirm`, `revert`).

## The hardware limit

15 kHz does not work on every machine: it takes a card and a driver that accept that signal on the right output,
usually VGA. The ones that behave best are those documented by the arcade community (GroovyArcade, CRT_EmuDriver).
On the rest, the jukebox works just the same with a PC monitor.

15 kHz has not been tried on a real tube yet (see [12](12-verificacion.en.md)).

## The app and low resolution

The interface draws directly at 320×240 or 640×480, with no scaling, and everything stays inside the margin a tube
does not crop.

Next: [06 · Arcade controls](06-arcade-controls.en.md).
