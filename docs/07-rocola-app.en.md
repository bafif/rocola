# 07 · The app (SDL2 UI + MPD)

*English · [Español](07-rocola-app.md)*

The jukebox itself: a **custom** full-screen **UI** built with **SDL2** (Python + pygame) that
uses **MPD** as its audio engine.

The image runs Debian bookworm's `python3-pygame` (pygame 2.1.2). The development environment
and CI use **pygame-ce**, which keeps the same API but is newer: anything that relies on a recent
pygame function has to be tested on the ISO.

## Why this architecture

- **MPD** handles the hard parts of audio: library, tags, queue, gapless, robust playback, and it's
  **lightweight** (ideal for i386/2 GB). It's controlled through a text protocol over a socket.
- **The UI** only draws and sends commands: full control over **branding** and **native** rendering
  at low resolution (key for 15 kHz CRTs), without the weight of a media center or a browser.

```
┌─────────────────────────────┐   socket (TCP 6600 / unix)   ┌───────────┐
│ app/rocola (SDL2)           │ ───────────────────────────► │   MPD     │
│  ui.py     render/scenes    │  play, pause, next, seek,     │  library  │
│  mpdclient.py  MPD protocol │  add, setvol, status…         │  + queue  │
│  input.py  keyboard+joystick│ ◄───────────────────────────  │  + audio  │
│  theme.py  branding/colors  │   status, list, metadata      └─────┬─────┘
│  config.py mappings/settings│                                     │
└─────────────────────────────┘                              /music (files)
```

## Modules (`app/rocola/`)

| Module | Role |
|--------|-----|
| `__main__.py` | startup: SDL init, loads config/theme, main loop |
| `app.py` | orchestrates scenes, global state, event/render loop |
| `mpdclient.py` | MPD client over socket (no external dependencies) |
| `input.py` | input layer: keyboard + joystick → jukebox actions |
| `ui.py` | widgets/scenes: library, now playing, menus |
| `library.py` | library views by artist and album (no pygame, testable on its own) |
| `theme.py` | loads the theme (`theme.toml`, pieces, fonts) with the variant for the kind of display |
| `skin.py` | draws every piece (marquee, cards, cursor, lamps, record) with what the theme says |
| `effects.py` | the effects level, and lowering it by itself on a slow PC |
| `themecheck.py` | `python -m rocola.theme check`: contrast, accented letters and files of a theme |
| `config.py` | settings (defaults + `/etc/rocola/rocola.toml` + environment variables) |
| `audio.py` | PipeWire outputs via `pactl`: list, pick and remember the output |
| `bt.py` | pair Bluetooth speakers via `bluetoothctl` |
| `panels.py` | the menus: queue, search, settings, use, music, buttons |
| `setup.py` | install to disk, type of screen with its test card, access keys |
| `system.py` | what the app asks root and what root answers, through files in `/run` |
| `importer.py` | the copy of the music on a stick |
| `jukebox.py`, `settings.py` | coins, queue and saved settings |
| `sysinfo.py` | data for the information screen (drivers, resolution, IP) |
| `i18n.py` | the on-screen texts in Spanish and English, and which language to show |

## Scenes (UI)

- **Library**: by artist and album. At the top, “All songs” and the artists (by name; tracks without
  an artist tag go at the end, under “(no artist)”), with how many songs each one has. An artist
  shows “All by …” and their albums, oldest to newest according to the `Date` tag; if they have a
  single album, that album opens directly. An album lists its tracks by disc and track number.
  Grouping is by `AlbumArtist` if present (so a compilation stays together) and otherwise by
  `Artist`. With a single artist (or none with tags) you get the flat song list. It shows as cards
  in two columns, a page at a time (10 on a flat screen, 8 on a tube monitor, 6 at 15 kHz and on a
  TV), each with its code (A1, A2…), under the marquee, which says where you are. Artists and albums
  are index cards, with how many songs they hold; songs are cards with the title and the artist. ↑/↓
  move one at a time, ←/→ a whole page (from the last one back to the first); Back goes up one level
  and, from the top, goes to “Now playing”. When the library reloads (USB stick, “Look for new songs”)
  you return to the same spot. Selecting a song → if nothing is playing (or it's paused) it plays
  it; if something else is already playing, it's added to the end of the queue. Everything comes
  from the `listallinfo` that's already loaded: browsing doesn't ask MPD for anything else.
- **Now playing**: on the left, a 45 that turns (by the clock: 45 rpm at 50 and at 60 Hz alike;
  still when paused and with `effects = "apagado"`) with the **cover art** as its label, cropped to
  the middle if it is not square; on the right, title, artist, album, lamps for how far the song has
  gone (with the time) and for the volume, the state when it is not playing, and “Up next” (the next
  song in the queue, asked for only when the queue changes). When it does not all fit, the album
  goes first and then “Up next”. The cover is the one in its folder (`cover.jpg`, `cover.png` or
  `cover.webp`, which is what MPD's `albumart` looks for) or, if not, the one embedded in the file
  (`readpicture`). It's requested once per song, in 1 MiB chunks (`binarylimit`), and ignored if
  it's larger than 8 MB. Long text gets cut off with “…”.
- **Legend**: at the bottom of the library and of “Now playing”, what each control does there, drawn
  like the cabinet's: the stick (↑↓, ←→) and each button as a round cap with its number, the same as
  in [06](06-arcade-controls.en.md) and “Test controls” (no number when no button does that action).
  What does not fit is left out; in the library, the page goes at the right.
- **At start and with nobody around**: on starting, the marquee lights up over a second and its
  lamps come on one after the other (any button skips it; with `effects = "apagado"` it starts lit).
  If nobody touches anything for 5 minutes: with music, it goes to “Now playing” by itself; without
  music, it enters the attraction mode, with the lamps running and the marquee inviting to pick a
  song. Either way, the first button goes back to the screen from before and does nothing else.
  “Test controls” and Bluetooth pairing are never left by themselves.
- **Menu** (button 3 or F10): what is for everybody. See the queue, search, the volume and whatever the board has no
  button for; from the USB stick, Settings too. The menus are
  the theme in its sober version: plain background, the text font, no artwork and no effects.
- **The queue**: what plays and what waits, with how long each one has to go. Choosing a song adds it and says after
  how many it plays; one that already waits does not go in twice.
- **Search**: with the stick on an on-screen keyboard, or with a real one.
- **Settings** (hold Menu for three seconds, or the owner's key switch): audio output, music, theme,
  language, use, buttons, type of screen, information, install to disk and turn off. It can have a code.
- **Use**: Home, free; or Venue, with coins: how many songs each coin gives, what guests can do, the limit of the
  queue, what plays when it ends, the name on the marquee and the sound when it turns on.
- **Music**: how much room it takes, and deleting artists or albums by holding Choose.
- **Install to disk**, **Type of screen** and **Network access**: see [04](04-installer.en.md),
  [05](05-display-crt-15khz.en.md) and [11](11-troubleshooting.en.md).
- **Audio output**: choose among the PipeWire outputs (analog, HDMI, USB, Bluetooth) and pair a
  Bluetooth speaker.
- **Information**: network access and its keys, audio and video drivers, resolution, display mode, machine, IP and kernel.
- **Test controls**: shows what each key or button sends (the name or index that goes in
  `[keys]`/`[buttons]`, see [06](06-arcade-controls.en.md)) and which action it maps to. Exit by
  pressing Back twice in a row or after 15 s without touching anything.

## Language

The jukebox speaks Spanish or English. At startup it uses the language saved in
`/etc/rocola/language.conf`; if there is none, the one from the GRUB entry (`rocola.lang=en` in
"Rocola in English"), and failing that, the system's: Spanish if the locale (`LANGUAGE`, `LC_ALL`,
`LC_MESSAGES`, `LANG`) prefers Spanish, English otherwise. The **"Language / Idioma"** menu option
switches between the two on the spot and saves the choice in that file (on the USB stick it lasts
until the next reboot, like everything in the live system; on the installed disk it stays). The
installed disk goes on in the language the jukebox had when installing; the console installer asks for it. The texts live in `app/rocola/i18n.py`; a test fails if
one of them is missing a language or if an on-screen text is written outside that file.

## Rendering and performance

- Native resolution of the active display (320×240 / 640×480 on CRT; higher on VGA/modern).
- What moves (the record, the lamps, the bubbles) has three levels and steps down by itself when the
  PC can't keep up (see [09 · Effects](09-branding-theming.en.md#effects)).
- Fonts and assets scaled to the active mode; layouts aware of the CRT's *title-safe area*.

## Local development

```bash
make app-deps       # environment with uv: pygame-ce, pytest, ruff (Python 3.11, like bookworm)
make app-test       # tests with no display or audio (SDL dummy, fake MPD)
make app-lint       # ruff (lint and format)
make app-run        # the UI in a window; needs a local MPD (127.0.0.1:6600 by default)
```

Settings: `/etc/rocola/rocola.toml` (or the path in `ROCOLA_CONFIG`) and, on top of that,
environment variables. An invalid value is ignored and the default stays: the app never fails to
start because of the configuration.

| Key in `rocola.toml` | Environment variable | Default |
|------------------------|---------------------|---------|
| `mpd_host` | `ROCOLA_MPD_HOST` | `127.0.0.1` |
| `mpd_port` | `ROCOLA_MPD_PORT` | `6600` |
| `theme` (the one chosen in the menu wins) | `ROCOLA_THEME` | `ambar` |
| `display` (`lcd`, `crt`, `crt15`, `tv`; see [09](09-branding-theming.en.md)) | `ROCOLA_DISPLAY` | the one the system recognizes ([05](05-display-crt-15khz.en.md)); otherwise `lcd` |
| `effects` (`completo`, `suave`, `apagado`) | `ROCOLA_EFFECTS` | `completo` |
| `resolution` (`"640x480"` or `[640, 480]`) | `ROCOLA_RES` | native resolution |
| `windowed` | `ROCOLA_WINDOWED=1` | `false` |
| `fps` | — | `30` |
| — (`/etc/rocola/language.conf`, see "Language") | `ROCOLA_LANG=es\|en` | from the locale |
| `[keys]`, `[buttons]` (control mappings, see [06](06-arcade-controls.en.md)) | — | the ones in `input.py` |

`ROCOLA_SCREENSHOT=/path.png` (and
`ROCOLA_SCREENSHOT_SCENE=library|nowplaying|menu|audio|info|inputtest|btpair`) draws a scene, saves
the PNG and exits: that's how the `docs/screenshots/ui-*.png` screenshots are generated.

Next: [08 · Music](08-music-management.en.md).