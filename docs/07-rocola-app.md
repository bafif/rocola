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
| `music.py` | cuánto ocupa la música, cuánto lugar queda y cómo se borra |
| `jukebox.py`, `settings.py` | fichas, fila y ajustes guardados |
| `sysinfo.py` | datos de la pantalla de información (drivers, resolución, IP) |
| `i18n.py` | los textos de pantalla en español e inglés, y qué idioma mostrar |

## Escenas (UI)

Las pantallas de elegir y escuchar llevan el tema completo. Los menús son el mismo tema en versión
sobria: fondo liso, la letra de texto, sin arte ni efectos.

### Biblioteca

La música por artista y álbum, como tarjetas en dos columnas: 10 por página en una pantalla plana, 8
en un monitor de tubo, 6 a 15 kHz y en el TV. Cada tarjeta lleva su código (A1, A2…) y la marquesina,
arriba, dice dónde se está. Primero va «Todas las canciones» y después los artistas, con cuántas
canciones tiene cada uno.

- **Un artista** muestra «Todas de …» y sus álbumes, del más viejo al más nuevo según el tag `Date`.
  Si tiene uno solo, se abre ese álbum directamente. Se agrupa por `AlbumArtist` si está, así un
  compilado queda junto, y si no por `Artist`.
- **Un álbum** lista sus temas por disco y número de pista. Las dos primeras tarjetas son «Reproducir
  todo» y «Mezclar»; el cursor arranca en la primera canción. Las mismas dos tarjetas están en «Todas
  de …».
- **Lo que no tiene tags** toma el artista, el álbum y el título de sus carpetas y del nombre del
  archivo ([08](08-music-management.md)). Lo que ni así tiene artista va al final, en «(sin artista)».
  Con un solo artista queda la lista plana de canciones.

Los controles:

- ↑/↓: de a una tarjeta; si se mantiene, cada vez más rápido.
- ←/→: una página entera. Si se mantiene, salta de letra donde los nombres están en orden y de página
  en el resto.
- Elegir: abre la tarjeta o pide la canción. Si no suena nada, o está en pausa, la canción arranca; si
  ya suena otra, espera su turno y la pantalla dice después de cuántas suena. La que ya espera no
  entra dos veces. Sin música cargada, abre la prueba de parlantes.
- Atrás: sube un nivel y, desde arriba, va a «Reproduciendo».

Al recargarse la biblioteca (un pendrive, «Buscar canciones nuevas») se vuelve al mismo lugar. Todo
sale del `listallinfo` que ya se carga: navegar no le pide nada más a MPD.

### Reproduciendo

A la izquierda, un disco de 45 que gira con la **portada** como etiqueta, recortada al centro si no es
cuadrada. A la derecha, título, artista, álbum, lámparas para lo que avanzó la canción y para el
volumen, el estado si no está sonando y «A continuación». Si no entra todo, primero se va el álbum y
después «A continuación».

- El disco gira por reloj, así que va a 45 rpm igual a 50 que a 60 Hz. Se queda quieto en pausa y con
  `effects = "apagado"`.
- La portada es la de su carpeta (`cover.jpg`, `cover.png` o `cover.webp`, lo que busca el `albumart`
  de MPD) o, si no, la embebida en el archivo (`readpicture`). Se pide una vez por canción, en bloques
  de 1 MiB (`binarylimit`), y se ignora si pesa más de 8 MB.
- «A continuación» es la canción siguiente de la fila, y se pide solo cuando la fila cambia.

### Leyenda

Abajo de la biblioteca y de «Reproduciendo», qué hace cada control ahí, dibujado como los del
gabinete: la palanca y cada botón como una tapa redonda con su número, el mismo de
[06](06-arcade-controls.md). Un botón sin número es una acción que la botonera no tiene. Lo que no
entra se deja afuera; en la biblioteca, a la derecha va la página.

### Al prender y sin nadie

Al arrancar, la marquesina se enciende en un segundo y sus lámparas se prenden de a una. Cualquier
botón lo saltea, y con `effects = "apagado"` arranca prendida.

Si nadie toca nada durante 5 minutos, con música pasa sola a «Reproduciendo». Sin música entra en modo
atracción, con las lámparas corriendo y la marquesina que invita a elegir una canción. En los dos
casos el primer botón vuelve a la pantalla de antes y no hace nada más. «Probar controles»,
«Configurar botones», el emparejamiento Bluetooth, la carta de ajuste y la instalación no se dejan
solos.

### Menú

El botón 3 o F10. Es lo de cualquiera: la fila, buscar, el volumen y lo que la botonera no tenga, como
la pausa. Desde el pendrive también está Ajustes.

- **La fila**: lo que suena y lo que espera, con cuánto falta para cada una.
- **Buscar**: con la palanca sobre un teclado en pantalla, o con uno enchufado.

### Ajustes

Lo del dueño. Se abre manteniendo Menú tres segundos o con la llave del dueño, y se le puede poner un
código.

- **Salida de audio**: elegir entre las de PipeWire (analógica, HDMI, USB, Bluetooth) y emparejar un
  parlante Bluetooth.
- **Música**: cuánto ocupa, cuánto lugar queda, y borrar artistas o álbumes manteniendo Elegir.
- **Tema** e **Idioma**.
- **Uso**: Casa, libre; o Local, con fichas. Ahí se elige cuántas canciones da cada ficha, qué pueden
  hacer los invitados, el tope de la fila, qué suena cuando se termina, el nombre de la marquesina y
  el sonido al prender.
- **Configurar botones** y **Probar controles**, que muestra qué manda cada tecla o botón y qué acción
  le toca. Se sale con Atrás dos veces seguidas o a los 15 segundos sin tocar nada. Los nombres e
  índices son los que van en `[keys]` y `[buttons]` ([06](06-arcade-controls.md)).
- **Tipo de pantalla**: ver [05](05-display-crt-15khz.md).
- **Información**: el acceso por red y sus claves ([11](11-troubleshooting.md)), los drivers de audio
  y video, la resolución, el modo de pantalla, el equipo, la IP y el kernel.
- **Instalar en disco**, desde el pendrive: ver [04](04-installer.md).
- **Apagar**.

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
