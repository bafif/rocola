# 09 · Branding and themes

*English · [Español](09-branding-theming.md)*

Everything on screen comes from a theme: the app knows no colors and no image files. A theme is a
folder in `app/assets/themes/` with a `theme.toml` and, if it has artwork, its images. The jukebox
ships with four, each from an era of jukeboxes ([the videos](https://bafif.github.io/rocola/en/#themes)):

| Theme | `theme` | Era | What sets it apart |
|-------|---------|-----|--------------------|
| **Ámbar** (default) | `ambar` | late 1940s | walnut, lit glass, bubble tubes, paper cards |
| **Cromo** | `cromo` | mid 1950s | teal enamel, chrome, four-pointed stars, brush lettering |
| **Neón** | `neon` | 1960s and 70s | a brick wall, red and light blue tubes, a sign that flickers on |
| **Display** | `display` | 1980s | seven-segment LEDs, square keys, scanlines, pixel art |

They are inspired by an era and not by a model: the artwork is original, with no maker's marks. At 15 kHz,
Ámbar, Cromo and Neón use pieces drawn separately for that resolution; Display uses the same ones, which are
240 lines already.

## Layout

```
app/assets/
  fonts/              # shared typefaces (.ttf/.otf) + README with their licenses
  themes/
    ambar/
      theme.toml      # colors, fonts, pieces, effects and variants
      *.png           # pieces (optional)
      src/            # the original SVGs of the pieces
```

## `theme.toml`

```toml
version = 2
name    = "Ámbar"
[colors]
background = "#24140c"
surface    = "#f1e4c6"
text       = "#2a160b"
on_dark    = "#f1e4c6"
accent     = "#8c1c2c"
glow       = "#ffcf7a"
[fonts]      # from the theme folder or from app/assets/
marquee = "fonts/Limelight-Regular.ttf"
body    = "fonts/Oswald-Medium.ttf"
[pieces]     # PNG; `slice` is the nine-slice cuts: left, top, right, bottom
strip = { file = "strip.png", slice = [10, 6, 10, 6] }
[effects]
record = { rpm = 45 }
[variant.crt15]
fonts.body      = "fonts/VT323-Regular.ttf"
fonts.antialias = false
[variant.tv]
safe_area = 0.10
[branding]
title = { es = "MI ROCOLA", en = "MY JUKEBOX" }
```

- **Colors**, by role:

  | Role | What it paints |
  |------|----------------|
  | `background` | what is behind everything: the cabinet |
  | `surface` | the title cards and the panels |
  | `text`, `text_dim` | text on `surface` |
  | `on_dark`, `on_dark_dim` | text on `background` |
  | `accent` | the stripes and codes of the cards |
  | `glow` | the cursor and the lamps |

  If `text_dim` or `on_dark_dim` is missing, it is mixed from its pair.
- **Fonts**: `marquee` (the marquee), `title` (the song playing; without it, the marquee's), `strip` (the cards), `body` (the text) and `digits` (numbers
  and codes). A missing one uses another (marquee → cards → text; numbers → text) and, last, SDL's
  own. `antialias = false` is for pixel fonts.
- **Pieces**: PNG images. A missing one is drawn with the colors. The ones in use: `cabinet` (the
  cabinet, behind everything), `marquee` (the marquee; the text keeps off its side cuts), `strip`
  (the paper of a song's card: the jukebox draws the stripe, after the code), `index` (an artist's
  or an album's; without it, `strip` in a frame), `cursor` (the light around the chosen card),
  `tab` (the tab behind the code; without it, the code goes on the card) and
  `lamp_on` and `lamp_off` (the lamps) and `tube` (the bubble tube; the jukebox draws the
  bubbles).
- **Effects**: the parameters each screen reads. `chaser = { lamps = 16, step_ms = 120 }` are the
  lamps under the marquee: how many, and how long each step lasts when they run.
- **Variants**: `[variant.lcd]`, `[variant.crt]`, `[variant.crt15]` and `[variant.tv]` are laid over
  the base according to the kind of display. A table is merged key by key (`fonts.body` changes only
  that font); a piece or an effect is replaced whole.
- **`pixel = true`**: the pieces are pixel art on the 240-line grid: they are enlarged by whole numbers
  only (twice at 480 lines, three times at 720) and never smoothed.
- **`safe_area`**: the margin on each side, as a fraction of the screen; without it, the display
  kind's own.
- **`[branding] title`**: the marquee text, a single one (`title = "BAR PEPE"`) or one per language;
  if the active language has none, whichever there is.

Nothing is required: if the theme is missing or broken, the jukebox starts in black and white.

## Kinds of display

| Kind | What it is | Margin | Smallest text | Cards per page |
|------|------------|--------|---------------|----------------|
| `lcd` | flat panel | 3 % | 18 px | 10 |
| `crt` | PC tube monitor (VGA, 31 kHz or more) | 5 % | 16 px | 8 |
| `crt15` | tube over RGB at 15 kHz (arcade or SCART) | 8 % | 10 px | 6 |
| `tv` | TV over composite, S-Video or a converter | 10 % | 14 px | 6 |

The jukebox works out the kind at each boot, from the screen that is plugged in and what was chosen in "Type of
screen" ([05](05-display-crt-15khz.en.md)); when it cannot tell, it is `lcd`. To set another one, `display` in
`/etc/rocola/rocola.toml` (see [07](07-rocola-app.en.md)): it changes how the theme is drawn, not the video signal.

The cards go in two columns, the left one first, top to bottom. Their code is the page and the place
on it: with 10 a page, the eleventh card is B1 (the letters skip I and O, and after Z come AA,
AB…). It is not saved anywhere: it comes from the order of the list and changes with the kind of
display.

When drawing the pieces and choosing the colors it pays to think of the hardest screen:

- **Horizontal lines** of 2 pixels or more on `crt15` and `tv`: a 1-pixel one flickers on an interlaced
  signal.
- **Glows** in a flat color on those two: the tube's phosphor already makes the halo.
- **240-line art** drawn on its own grid. Shrinking the 480 one leaves it blurry.
- **Colors on a TV**: avoid pure red over large areas and colored text on another color. Over composite,
  color arrives with less detail than light, so what tells the letter from the background is the
  difference in brightness.

## Effects

`effects` in `/etc/rocola/rocola.toml` is `completo`, `suave` or `apagado` (also `full`, `soft`,
`off`). If the PC cannot draw in time, `completo` turns into `suave` by itself (fewer frames a
second) and comes back once there is time to spare. Only `apagado` stops the animations.

The marquee's lamps run fast for 4 seconds when a song starts (2 with `suave`) and in the attraction
mode. While something moves, the jukebox draws and sends to the screen only that. On starting, the
marquee lights up over a second (with `apagado`, already lit).

`glow = "plano"` draws the lamps as flat circles, without their pieces' blurred glow; Ámbar uses it
on a TV and at 15 kHz. A variant can also change the pieces: Ámbar's `crt15` one uses those in
`240p/`, drawn for that resolution (their SVGs are in `src/240p/`).

`bubbles = { tubes = 2, per_tube = 7 }` puts a tube at each side of the jukebox's screens
(`tubes = 0` takes them out) with that many bubbles, which rise by the clock: 15 frames a second
with `completo`, 8 with `suave`, and still with `apagado`. Those frames send to the screen only the
tubes and the row of lamps.

The lamps always run: fast when a song starts and in the attraction mode, and four times slower the
rest of the time. On top of that, each theme has something of its own that moves: the bubbles, the
meters, the glint or the breathing of the marquee.

Other effects a theme can ask for:

- `bars = { segments = 14 }`: a level meter at each side, where the tubes would be. It moves more
  while music plays.
- `glint = { every_s = 5, sweep_ms = 1200 }`: every so often a shine crosses the marquee.
- `breathe = { period_ms = 3200, depth = 35 }`: the light of the marquee goes down and up; `depth` is
  how much, as a percentage.
- `scanlines = 0.22`: darkens every other line of 240 by that much, like an old monitor. Not on the operator
  panel nor with `effects = "apagado"`; at 15 kHz and on a TV it is left at 0: the tube makes them there.
- `sign = "neon"`: the marquee's title has a light around it, in the `accent` color.
- `ignite = "parpadeo"`: on starting, the marquee flickers before it stays lit.
- `keys = "cuadradas"`: the buttons of the legend are square keys and not round caps.

## Tools

- `make theme-check [THEME=ambar]` (or `python -m rocola.theme check <theme>`): for each kind of
  display, the contrast of every text against what is behind it (on a TV, by luminance), that the
  fonts have «ÁÉÍÓÚÜÑ¿¡» (the `digits` one, only the numbers and the capitals of the codes: a
  seven-segment font is enough), and that the files the theme names exist and load. The tests run it on
  every bundled theme.
- `make theme-assets`: turns each theme's `src/<path>.svg` into `<path>.png`, in a Podman
  container. The PNGs are committed.
- `make theme-shots THEME=ambar`: a screenshot of every screen on every kind of display, in
  `out/shots/<theme>/`, with made-up music (`app/tools/fake-mpd.py`): the library with many
  artists and, in `<kind>-songs.png`, with only one, to see the song cards.
- `make theme-videos [THEME=neon]`: films the jukebox in each theme, from lighting up to playing a song, and
  leaves the page's videos and the README's animations in `landing/en/video/` (and in Spanish in
  `landing/video/`). The app itself draws them, with a pretend clock and music. Needs `ffmpeg`.

## Changing the theme

In Settings (hold F10, or the Menu button, for three seconds), **"Theme"** goes on to the next one: Ámbar, Cromo, Neón, Display and any you added. It changes at
once and is saved in `/etc/rocola/theme.conf`; on the live system it lasts until power-off, and if you install the
jukebox with a theme chosen, the disk starts with that one.

With nothing chosen there, `theme` in `/etc/rocola/rocola.toml` counts, with the name of a folder in `themes/`
(`theme = "neon"`); the `ROCOLA_THEME` variable wins over both (see [07](07-rocola-app.en.md)).

## Logo

The Rocola logo is the jukebox arch, with a bronze ring and amber glass, an «R» inside and the word ROCOLA
underneath, in Limelight. The letters are outlined, so the font isn't needed. The files live in `docs/logo/`:

| File | For |
| :--- | :--- |
| `rocola-logo.svg` | Dark backgrounds: the word in amber light. |
| `rocola-logo-tinta.svg` | Light backgrounds: the word in ink. |
| `rocola-icono.svg`, `rocola-icono-512.png` | Icon and favicon: the arch with the «R», with a heavier letter so it reads at 16 and 32 px. |

The app doesn't use the logo: on screen the marquee rules, with the title from `[branding]`.

## Fonts and licenses

Bundled typefaces must be under the OFL or Apache license. Each one is listed in
`app/assets/fonts/README.md`.

Next: [10 · Flashing the USB drive](10-flashing-usb.en.md).
