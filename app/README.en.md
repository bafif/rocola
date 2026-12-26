# app/ — Jukebox UI

*English · [Español](README.md)*

Full-screen interface built with **pygame (SDL2)** that controls **MPD**. The image runs Debian bookworm's
`python3-pygame` (2.1.2); development and CI use pygame-ce, which has the same API.

## Structure

`rocola/` is the package (`python3 -m rocola`), with its modules one by one in
[docs/07](../docs/07-rocola-app.en.md#modules-approcola). `assets/themes/` holds the four themes,
explained in [docs/09](../docs/09-branding-theming.en.md), and `assets/fonts/` the fonts. `tests/` are
the pytest tests, with a fake MPD and no display or audio, and `tools/` is what builds the sounds and
the pictures of the themes.

## Running in development

With [uv](https://docs.astral.sh/uv/) (Python 3.11, same as Debian bookworm):

```bash
uv sync                          # pygame-ce, pytest, ruff
uv run pytest                    # tests with no display or audio (dummy SDL + fake MPD)
uv run ruff check .
ROCOLA_WINDOWED=1 uv run python -m rocola   # needs a local MPD with music
```

From the repo root, the equivalents are `make app-deps`, `make app-test`, `make app-lint` and
`make app-run`.

Settings via environment variables (see `config.py`): `ROCOLA_MPD_HOST`, `ROCOLA_MPD_PORT`,
`ROCOLA_RES` (e.g. `640x480` to simulate a CRT), `ROCOLA_THEME`, `ROCOLA_WINDOWED=1`, and
`ROCOLA_LANG=en` or `es` for the language (otherwise the one saved in Settings, or the locale's;
see `i18n.py`).

See also [../docs/07-rocola-app.en.md](../docs/07-rocola-app.en.md).
