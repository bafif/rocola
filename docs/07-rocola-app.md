# 07 · La app (UI SDL2 + MPD)

*[English](07-rocola-app.en.md) · Español*

La rocola en sí: una **UI propia** a pantalla completa hecha con **SDL2** (Python + pygame) que
usa **MPD** como motor de audio.

En la imagen corre el `python3-pygame` de Debian bookworm (pygame 2.1.2). El entorno de desarrollo
y la CI usan **pygame-ce**, que mantiene la misma API pero es más nuevo: lo que use una función
reciente de pygame hay que probarlo en la ISO.

## Por qué esta arquitectura

- **MPD** resuelve lo difícil del audio: biblioteca, tags, cola, gapless, reproducción robusta, y es
  **liviano** (ideal i386/2 GB). Se controla por un protocolo de texto sobre socket.
- **La UI** solo dibuja y manda comandos: control total del **branding** y render **nativo** a baja
  resolución (clave para CRT 15 kHz), sin el peso de un media center o un navegador.

```
┌─────────────────────────────┐   socket (TCP 6600 / unix)   ┌───────────┐
│ app/rocola (SDL2)           │ ───────────────────────────► │   MPD     │
│  ui.py     render/escenas   │  play, pause, next, seek,     │  biblioteca
│  mpdclient.py  protocolo MPD│  add, setvol, status…         │  + cola   │
│  input.py  teclado+joystick │ ◄───────────────────────────  │  + audio  │
│  theme.py  branding/colores │   estado, lista, metadata     └─────┬─────┘
│  config.py mapeos/ajustes   │                                     │
└─────────────────────────────┘                              /music (archivos)
```

## Módulos (`app/rocola/`)

| Módulo | Rol |
|--------|-----|
| `__main__.py` | arranque: init SDL, carga config/tema, loop principal |
| `app.py` | orquesta escenas, estado global, bucle de eventos/render |
| `mpdclient.py` | cliente MPD por socket (sin dependencias externas) |
| `input.py` | capa de input: teclado + joystick → acciones de la rocola |
| `ui.py` | widgets/escenas: biblioteca, now-playing, menús |
| `library.py` | vistas de la biblioteca por artista y álbum (sin pygame, se prueba sola) |
| `theme.py` | carga el tema (`theme.toml`, piezas, fuentes) con la variante del tipo de pantalla |
| `skin.py` | dibuja cada pieza (marquesina, tarjetas, cursor, lámparas, disco) con lo que dice el tema |
| `effects.py` | el nivel de efectos y la baja automática en una PC lenta |
| `themecheck.py` | `python -m rocola.theme check`: contraste, letras con tilde y archivos de un tema |
| `config.py` | ajustes (defaults + `/etc/rocola/rocola.toml` + variables de entorno) |
| `audio.py` | salidas de PipeWire vía `pactl`: listar, elegir y recordar la salida |
| `bt.py` | emparejar parlantes Bluetooth vía `bluetoothctl` |
| `panels.py` | los menús: fila, buscar, ajustes, uso, música, botones |
| `setup.py` | instalar en disco, tipo de pantalla con su carta de ajuste, claves de acceso |
| `system.py` | lo que la app le pide a root y lo que root contesta, por archivos en `/run` |
| `importer.py` | la copia de la música de un pendrive |
| `jukebox.py`, `settings.py` | fichas, fila y ajustes guardados |
| `sysinfo.py` | datos de la pantalla de información (drivers, resolución, IP) |
| `i18n.py` | los textos de pantalla en español e inglés, y qué idioma mostrar |

## Escenas (UI)

- **Biblioteca**: por artista y álbum. Arriba, «Todas las canciones» y los artistas (por nombre; los
  temas sin tag de artista van al final, en «(sin artista)»), con cuántas canciones tiene cada uno.
  Un artista muestra «Todas de …» y sus álbumes, del más viejo al más nuevo según el tag `Date`; si
  tiene un solo álbum, se abre ese álbum directamente. Un álbum lista sus temas por disco y número
  de pista. Se agrupa por `AlbumArtist` si está (así un compilado queda junto) y si no por `Artist`.
  Con un solo artista (o ninguno con tags) queda la lista plana de canciones. Se ve como tarjetas en
  dos columnas, una página por vez (10 en una pantalla plana, 8 en un monitor de tubo, 6 a 15 kHz y
  en el TV), cada una con su código (A1, A2…) y la marquesina arriba, que dice dónde se está. Los
  artistas y los álbumes son tarjetas de índice, con cuántas canciones tienen; las canciones,
  tarjetas con el título y el artista. ↑/↓ de a una, ←/→ una página entera (de la última vuelve a la
  primera); Atrás sube un nivel y, desde arriba, va a «Reproduciendo». Al recargarse la biblioteca
  (pendrive, «Buscar canciones nuevas») se vuelve al mismo lugar. Seleccionar una canción → si no
  suena nada (o está en pausa) la reproduce; si ya suena otra, la suma al final de la cola. Todo
  sale del `listallinfo` que ya se carga: navegar no le pide nada más a MPD.
- **Reproduciendo**: a la izquierda, un disco de 45 que gira (por reloj: a 45 rpm igual a 50 que a
  60 Hz; quieto en pausa y con `effects = "apagado"`) con la **portada** como etiqueta, recortada al
  centro si no es cuadrada; a la derecha, título, artista, álbum, lámparas para lo que avanzó la
  canción (con el tiempo) y para el volumen, el estado si no está sonando y «A continuación» (la
  canción siguiente de la cola, pedida sólo cuando la cola cambia). Si no entra todo, primero se va
  el álbum y después «A continuación». La portada es la de su carpeta (`cover.jpg`, `cover.png` o
  `cover.webp`, lo que busca el `albumart` de MPD) o, si no, la embebida en el archivo
  (`readpicture`). Se pide una vez por canción, en bloques de 1 MiB (`binarylimit`), y se ignora si
  pesa más de 8 MB. Los textos largos se cortan con «…».
- **Leyenda**: abajo de la biblioteca y de «Reproduciendo», qué hace cada control ahí, dibujado como
  los del gabinete: la palanca (↑↓, ←→) y cada botón como una tapa redonda con su número, el mismo
  de [06](06-arcade-controls.md) y de «Probar controles» (sin número si ningún botón hace esa
  acción). Lo que no entra se deja afuera; en la biblioteca, a la derecha va la página.
- **Al prender y sin nadie**: al arrancar, la marquesina se enciende en un segundo y sus lámparas se
  prenden de a una (cualquier botón lo saltea; con `effects = "apagado"` arranca prendida). Si nadie
  toca nada durante 5 minutos: con música, pasa sola a «Reproduciendo»; sin música, entra en modo
  atracción, con las lámparas corriendo y la marquesina que invita a elegir una canción. En los dos
  casos el primer botón vuelve a la pantalla de antes y no hace nada más. «Probar controles» y el
  emparejamiento Bluetooth no se dejan solos.
- **Menú** (botón 3 o F10): lo de cualquiera. Ver la fila, buscar, el volumen y lo que la
  botonera no tenga; desde el pendrive, también Ajustes. Los menús son
  el tema en versión sobria: fondo liso, la letra de texto, sin arte ni efectos.
- **La fila**: lo que suena y lo que espera, con cuánto falta para cada una. Elegir una canción la suma
  y dice después de cuántas suena; la que ya espera no entra dos veces.
- **Buscar**: con la palanca sobre un teclado en pantalla, o con uno enchufado.
- **Ajustes** (mantener Menú tres segundos, o la llave del dueño): salida de audio, música, tema,
  idioma, uso, botones, tipo de pantalla, información, instalar en disco y apagar. Se le puede poner un código.
- **Uso**: Casa, libre; o Local, con fichas: cuántas canciones da cada ficha, qué pueden hacer los invitados, el
  tope de la fila, qué suena cuando se termina, el nombre de la marquesina y el sonido al prender.
- **Música**: cuánto ocupa y borrar artistas o álbumes, manteniendo Elegir.
- **Instalar en disco**, **Tipo de pantalla** y **Acceso por red**: ver [04](04-installer.md),
  [05](05-display-crt-15khz.md) y [11](11-troubleshooting.md).
- **Salida de audio**: elegir entre las salidas de PipeWire (analógica, HDMI, USB, Bluetooth) y
  emparejar un parlante Bluetooth.
- **Información**: el acceso por red y sus claves, drivers de audio y video, resolución, modo de pantalla, equipo, IP y kernel.
- **Probar controles**: muestra qué manda cada tecla o botón (el nombre o el índice que va en
  `[keys]`/`[buttons]`, ver [06](06-arcade-controls.md)) y qué acción le toca. Se sale con Atrás dos
  veces seguidas o a los 15 s sin tocar nada.

## Idioma

La rocola habla español o inglés. Al arrancar usa el idioma guardado en
`/etc/rocola/language.conf`; si no hay, el de la entrada de GRUB (`rocola.lang=en` en «Rocola in
English»), y si tampoco, el del sistema: español si el locale (`LANGUAGE`, `LC_ALL`,
`LC_MESSAGES`, `LANG`) prefiere español, inglés si no. La opción **«Idioma / Language»** de Ajustes
pasa de uno al otro en el momento y lo guarda en ese archivo (en el pendrive dura hasta reiniciar,
como todo lo del modo live; en el disco instalado queda). El disco instalado sigue en el idioma que
tenía la rocola al instalar; el instalador de consola lo pregunta.

Los textos están en `app/rocola/i18n.py`. Un test falla si a uno le falta un idioma o si aparece un
texto de pantalla escrito fuera de ahí.

## Render y rendimiento

- Resolución nativa del display activo (320×240 / 640×480 en CRT; mayor en VGA/moderno).
- Lo que se mueve (el disco, las lámparas, las burbujas) tiene tres niveles y baja solo si la PC no
  llega (ver [09 · Efectos](09-branding-theming.md#efectos)).
- Fuentes y assets escalados al modo activo; layouts conscientes del *title-safe area* del CRT.

## Desarrollo local

```bash
make app-deps       # entorno con uv: pygame-ce, pytest, ruff (Python 3.11, como bookworm)
make app-test       # tests sin pantalla ni audio (SDL dummy, MPD falso)
make app-lint       # ruff (lint y formato)
make app-run        # la UI en una ventana; necesita un MPD local (por defecto 127.0.0.1:6600)
```

Ajustes: `/etc/rocola/rocola.toml` (o la ruta de `ROCOLA_CONFIG`) y, por encima, variables de
entorno. Un valor inválido se ignora y queda el default: la app nunca deja de arrancar por la
configuración.

| Clave en `rocola.toml` | Variable de entorno | Default |
|------------------------|---------------------|---------|
| `mpd_host` | `ROCOLA_MPD_HOST` | `127.0.0.1` |
| `mpd_port` | `ROCOLA_MPD_PORT` | `6600` |
| `theme` (el elegido en Ajustes manda) | `ROCOLA_THEME` | `ambar` |
| `display` (`lcd`, `crt`, `crt15`, `tv`; ver [09](09-branding-theming.md)) | `ROCOLA_DISPLAY` | el que reconoce el sistema ([05](05-display-crt-15khz.md)); si no, `lcd` |
| `effects` (`completo`, `suave`, `apagado`) | `ROCOLA_EFFECTS` | `completo` |
| `resolution` (`"640x480"` o `[640, 480]`) | `ROCOLA_RES` | resolución nativa |
| `windowed` | `ROCOLA_WINDOWED=1` | `false` |
| `fps` | — | `30` |
| — (`/etc/rocola/language.conf`, ver «Idioma») | `ROCOLA_LANG=es\|en` | según el locale |
| `[keys]`, `[buttons]` (mapeos de controles, ver [06](06-arcade-controls.md)) | — | los de `input.py` |

`ROCOLA_SCREENSHOT=/ruta.png` (y
`ROCOLA_SCREENSHOT_SCENE=library|nowplaying|menu|audio|info|inputtest|btpair`) dibuja una escena,
guarda el PNG y sale: así se generan las capturas `docs/screenshots/ui-*.png`.

Siguiente: [08 · Música](08-music-management.md).
