# 06 · Arcade controls

*English · [Español](06-arcade-controls.md)*

The jukebox is operated with **arcade controls** (joystick + buttons), with no keyboard or mouse in
day-to-day use.

## Typical hardware

Arcade cabinets use a **USB encoder** that wires up the joystick/button microswitches and presents
them to the PC as an input device. The most common ones:

- **Keyboard mode** (iPAC, and many "zero-delay" boards): each button = one key.
- **Joystick/gamepad mode** (Xin-Mo, "zero-delay" in gamepad mode): axes + buttons.

Some encoders can work in either mode.

## Approach: autodetection (keyboard **and** joystick)

The app uses **SDL2**, which already abstracts keyboard and joystick. On startup it:

1. Enumerates and initializes **all** connected joysticks (and enumerates them again whenever one
   is plugged in or unplugged).
2. Also keeps the **keyboard** mapping always active.
3. Needs no choice: joystick and keyboard work at the same time.

## Jukebox actions

Button numbers are SDL indices (they start at 0); `jstest` or `evtest` show which one each button
on the encoder sends.

| Action | Joystick | Keyboard (default) |
|--------|----------|-------------------|
| Navigate up/down | Y axis (odd axes) / D-pad | ↑ / ↓ |
| Navigate left/right (pages, letters) | X axis (even axes) / D-pad | ← / → |
| Select / Play | button 0 | Enter |
| Back / Cancel | button 1 | Esc / Backspace |
| Play/Pause | button 2 | Space |
| Menu; held for three seconds, Settings | button 3 | F10 |
| Previous / Next | buttons 4 / 5 | P / N |
| Volume − / + | buttons 6 / 7 | − / + (or =) |
| Coin (the coin slot, wired as one more button) | chosen when setting up | 5 |
| Owner's key switch: opens Settings | chosen when setting up | — |

## How many buttons it takes

The usual is **six**: Choose, Back, Pause, Menu and the two for the volume. It works with more or with fewer, and it
all comes from how long they are held:

- **Holding the stick** up or down goes faster and faster. Holding it to a side, on a long list, jumps from letter to
  letter.
- **Holding Pause** skips the song, for boards without buttons 4 and 5.
- **With a single button**: a tap is Choose, and holding it is Back (0.7 s), Menu (2 s) and Settings (5 s). Holding
  the stick up or down while something plays changes the volume.

## Setting the buttons up on screen

Settings → **Set up the buttons**, or hold any two buttons for five seconds if none of them answers. With a stick and
a single button, as long as nobody has set them up, holding that button for eight seconds is enough. The jukebox asks
for each control and you press the one that does it; the ones you do not have are skipped. It is saved in
`/etc/rocola/controls.conf`, which rules over what follows.

## Changing them in a file

The default mappings live in `app/rocola/input.py` (`DEFAULT_KEYMAP` and `DEFAULT_BUTTONMAP`). You
can change them without touching code through the `[keys]` and `[buttons]` tables in
`/etc/rocola/rocola.toml`, which are added on top of the defaults:

```toml
[keys]          # SDL key name -> action
m = "menu"
f10 = "none"    # "none" removes a default mapping

[buttons]       # joystick button index -> action
8 = "menu"
3 = "none"
```

Actions: `up`, `down`, `left`, `right`, `select`, `back`, `playpause`, `next`, `prev`, `volup`,
`voldown` and `menu`. An unknown key or action is ignored: the configuration never keeps the app
from starting. In live mode `/etc` lives in RAM; for the file to ship in the image it goes in
`os/rootfs-overlay/etc/rocola/rocola.toml` before `make rootfs`. On the installed system you edit
it directly.

## Calibration

The app reads the joystick by **button index** (SDL's joystick API, not the GameController one), so
a mapping from SDL_GameControllerDB changes nothing. For an encoder with different numbering you
need to adjust `[buttons]`. To see which index each button sends: Settings → **Test controls**. Each
key or button shows up with the name or index that goes in `[keys]`/`[buttons]` and the action it
currently maps to. You exit with Back twice in a row or after 15 s without touching anything, so a
badly mapped encoder doesn't leave anyone stuck in there. Screenshot:
[screenshots/ui-inputtest.png](screenshots/ui-inputtest.png).

## Installing with the controls

"Install to disk" is in Settings and takes the stick and one button ([04](04-installer.en.md)). There is no direct
shortcut, so nobody opens it by accident, and the option is there only when the jukebox runs from the USB stick.

Next: [07 · The app](07-rocola-app.en.md).