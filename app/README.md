# app/ — UI de la rocola

*[English](README.en.md) · Español*

Interfaz a pantalla completa hecha con **pygame (SDL2)** que controla **MPD**. En la imagen corre el
`python3-pygame` de Debian bookworm (2.1.2); el desarrollo y la CI usan pygame-ce, con la misma API.

## Estructura

`rocola/` es el paquete (`python3 -m rocola`), con sus módulos uno por uno en
[docs/07](../docs/07-rocola-app.md#módulos-approcola). `assets/themes/` tiene los cuatro temas, que se
explican en [docs/09](../docs/09-branding-theming.md), y `assets/fonts/` las fuentes. `tests/` son los
tests de pytest, con un MPD falso y sin pantalla ni audio, y `tools/` lo que arma los sonidos y las
capturas de los temas.

## Correr en desarrollo

Con [uv](https://docs.astral.sh/uv/) (Python 3.11, como Debian bookworm):

```bash
uv sync                          # pygame-ce, pytest, ruff
uv run pytest                    # tests sin pantalla ni audio (SDL dummy + MPD falso)
uv run ruff check .
ROCOLA_WINDOWED=1 uv run python -m rocola   # necesita un MPD local con música
```

Desde la raíz del repo, lo mismo es `make app-deps`, `make app-test`, `make app-lint` y
`make app-run`.

Ajustes por variables de entorno (ver `config.py`): `ROCOLA_MPD_HOST`, `ROCOLA_MPD_PORT`,
`ROCOLA_RES` (p. ej. `640x480` para simular CRT), `ROCOLA_THEME`, `ROCOLA_WINDOWED=1`, y
`ROCOLA_LANG=es` o `en` para el idioma (si no, el guardado en Ajustes o el del locale; ver
`i18n.py`).

Ver también [../docs/07-rocola-app.md](../docs/07-rocola-app.md).
