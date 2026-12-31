# 09 · Branding y temas

*[English](09-branding-theming.en.md) · Español*

Todo lo que se ve sale de un tema: la app no conoce colores ni archivos de imagen. Un tema es una
carpeta de `app/assets/themes/` con un `theme.toml` y, si tiene arte, sus imágenes. La rocola trae
cuatro, cada uno de una época de las rocolas ([los videos](https://bafif.github.io/rocola/#temas)):

| Tema | `theme` | Época | Qué lo distingue |
|------|---------|-------|------------------|
| **Ámbar** (por defecto) | `ambar` | fines de los 40 | nogal, vidrio iluminado, tubos con burbujas, tarjetas de papel |
| **Cromo** | `cromo` | mediados de los 50 | esmalte turquesa, cromo, estrellas de cuatro puntas, letra a pincel |
| **Neón** | `neon` | los 60 y 70 | pared de ladrillo, tubos rojos y celestes, un cartel que parpadea al prender |
| **Display** | `display` | los 80 | LED de siete segmentos, teclas cuadradas, líneas de barrido, arte de píxeles |

Se inspiran en una época y no en un modelo: el arte es original, sin marcas de fabricantes. A 15 kHz, Ámbar,
Cromo y Neón usan piezas dibujadas aparte para esa resolución; Display usa las mismas, que ya son de 240 líneas.

## Estructura

```
app/assets/
  fonts/              # tipografías compartidas (.ttf/.otf) + README con sus licencias
  themes/
    ambar/
      theme.toml      # colores, fuentes, piezas, efectos y variantes
      *.png           # piezas (opcionales)
      src/            # los SVG originales de las piezas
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
[fonts]      # desde la carpeta del tema o desde app/assets/
marquee = "fonts/Limelight-Regular.ttf"
body    = "fonts/Oswald-Medium.ttf"
[pieces]     # PNG; `slice` son los nueve cortes: izquierda, arriba, derecha, abajo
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

- **Colores**, por rol:

  | Rol | Qué pinta |
  |-----|-----------|
  | `background` | lo que está detrás de todo: el gabinete |
  | `surface` | las tarjetas y los paneles |
  | `text`, `text_dim` | el texto sobre `surface` |
  | `on_dark`, `on_dark_dim` | el texto sobre `background` |
  | `accent` | las franjas y los códigos de las tarjetas |
  | `glow` | el cursor y las lámparas |

  Si faltan `text_dim` u `on_dark_dim`, se mezclan de su par.
- **Fuentes**: `marquee` (la marquesina), `title` (el tema que suena; si falta, la de la marquesina), `strip` (las tarjetas), `body` (el texto) y `digits`
  (números y códigos). La que falta usa otra (marquesina → tarjetas → texto; números → texto) y, al
  final, la de SDL. `antialias = false` es para fuentes de píxeles.
- **Piezas**: imágenes PNG. La que falta se dibuja con los colores. Las que se usan: `cabinet` (el
  gabinete, detrás de todo), `marquee` (la marquesina; el texto no pisa sus cortes de los
  costados), `strip` (el papel de la tarjeta de una canción: la franja la dibuja la rocola, después
  del código), `index` (la de un artista o un álbum; sin ella, `strip` con un marco), `cursor` (la
  luz alrededor de la tarjeta elegida), `tab` (la pestaña detrás del código; sin ella, el código va
  sobre la tarjeta), `lamp_on` y `lamp_off` (las lámparas) y `tube` (el tubo de
  burbujas; las burbujas las dibuja la rocola).
- **Efectos**: los parámetros que lee cada pantalla. `chaser = { lamps = 16, step_ms = 120 }` son
  las lámparas bajo la marquesina: cuántas y cuánto dura cada paso cuando corren.
- **Variantes**: `[variant.lcd]`, `[variant.crt]`, `[variant.crt15]` y `[variant.tv]` se superponen
  a la base según el tipo de pantalla. Una tabla se mezcla clave por clave (`fonts.body` cambia sólo
  esa fuente); una pieza o un efecto se reemplaza entero.
- **`pixel = true`**: las piezas son arte de píxeles en la grilla de 240 líneas: se agrandan sólo por
  múltiplos enteros (al doble en 480 líneas, al triple en 720) y sin suavizar.
- **`safe_area`**: el margen de cada lado, como fracción de la pantalla; sin él, el del tipo de
  pantalla.
- **`[branding] title`**: el texto de la marquesina, uno solo (`title = "BAR PEPE"`) o uno por
  idioma; si falta el del idioma activo, se usa el que haya.

Nada es obligatorio: si falta el tema o está roto, la rocola arranca en blanco y negro.

## Tipos de pantalla

| Tipo | Qué es | Margen | Letra mínima | Tarjetas por página |
|------|--------|--------|--------------|---------------------|
| `lcd` | pantalla plana | 3 % | 18 px | 10 |
| `crt` | monitor de tubo de PC (VGA, 31 kHz o más) | 5 % | 16 px | 8 |
| `crt15` | tubo por RGB a 15 kHz (arcade o SCART) | 8 % | 10 px | 6 |
| `tv` | TV por compuesto, S-Video o conversor | 10 % | 14 px | 6 |

El tipo lo reconoce la rocola en cada arranque, según la pantalla enchufada y lo elegido en «Tipo de pantalla»
([05](05-display-crt-15khz.md)); si no lo puede saber, es `lcd`. Para fijar otro, `display` en
`/etc/rocola/rocola.toml` (ver [07](07-rocola-app.md)): cambia cómo se dibuja el tema, no la señal de video.

Las tarjetas van en dos columnas, primero la de la izquierda de arriba abajo. Su código es la página
y el lugar en ella: con 10 por página, la undécima es B1 (las letras saltean la I y la O, y después
de la Z siguen AA, AB…). No se guarda en ningún lado: sale del orden de la lista y cambia con el
tipo de pantalla.

Al dibujar las piezas y elegir los colores conviene pensar en la pantalla más difícil:

- **Líneas horizontales** de 2 píxeles o más en `crt15` y en `tv`: una de 1 píxel parpadea en una señal
  entrelazada.
- **Brillos** en color plano en esas dos: el fósforo del tubo ya hace el halo.
- **Arte de 240 líneas** dibujado en su propia grilla. Achicar el de 480 lo deja borroso.
- **Colores en un TV**: evitar el rojo puro en áreas grandes y el texto de color sobre otro color. Por
  compuesto el color llega con menos detalle que la luz, así que lo que separa la letra del fondo es la
  diferencia de luminosidad.

## Efectos

`effects` en `/etc/rocola/rocola.toml` es `completo`, `suave` o `apagado` (también `full`, `soft`,
`off`). Si la PC no llega a dibujar a tiempo, `completo` pasa solo a `suave` (menos cuadros por
segundo) y vuelve cuando le sobra. Las animaciones solo se frenan del todo con `apagado`.

Las lámparas de la marquesina corren rápido 4 segundos al empezar una canción (2 en `suave`) y en el
modo atracción. Mientras algo se mueve, la rocola dibuja y manda a la pantalla solo eso. Al prender,
la marquesina se enciende en un segundo (en `apagado`, ya prendida).

`glow = "plano"` dibuja las lámparas como círculos lisos, sin el brillo desenfocado de sus piezas;
Ámbar lo usa en el TV y a 15 kHz. Una variante también puede cambiar las piezas: la de `crt15` de
Ámbar usa las de `240p/`, dibujadas para esa resolución (sus SVG están en `src/240p/`).

`bubbles = { tubes = 2, per_tube = 7 }` pone un tubo a cada lado de las pantallas de la rocola
(`tubes = 0` los saca) con esas burbujas, que suben por reloj: 15 cuadros por segundo en `completo`,
8 en `suave` y quietas en `apagado`. En esos cuadros se mandan a la pantalla sólo los tubos y la
fila de lámparas.

Las lámparas corren siempre: rápido al empezar un tema y en el modo de atracción, y cuatro veces más
despacio el resto del tiempo. Además, cada tema tiene algo propio que se mueve: las burbujas, los
medidores, el brillo o la respiración de la marquesina.

Otros efectos que un tema puede pedir:

- `bars = { segments = 14 }`: un medidor de nivel a cada lado, en el lugar de los tubos. Se mueve más
  mientras suena música.
- `glint = { every_s = 5, sweep_ms = 1200 }`: cada tanto un brillo cruza la marquesina.
- `breathe = { period_ms = 3200, depth = 35 }`: la luz de la marquesina baja y sube; `depth` es cuánto,
  en porcentaje.
- `scanlines = 0.22`: oscurece esa parte de una de cada dos líneas de 240, como un monitor viejo. No va en
  el panel del operador ni con `effects = "apagado"`; a 15 kHz y en un TV se deja en 0: ahí las hace el tubo.
- `sign = "neon"`: el título de la marquesina tiene alrededor una luz del color `accent`.
- `ignite = "parpadeo"`: al prender, la marquesina parpadea antes de quedar encendida.
- `keys = "cuadradas"`: los botones de la leyenda son teclas y no tapas redondas.

## Herramientas

- `make theme-check [THEME=ambar]` (o `python -m rocola.theme check <tema>`): para cada tipo de pantalla,
  el contraste de cada texto contra lo que tiene detrás (en el TV, por luminancia), que las fuentes
  tengan «ÁÉÍÓÚÜÑ¿¡» (la de `digits`, sólo los números y las mayúsculas de los códigos: alcanza una de
  siete segmentos) y que existan y carguen los archivos que nombra el tema. Los tests lo corren
  sobre cada tema incluido.
- `make theme-assets`: pasa cada `src/<ruta>.svg` de cada tema a `<ruta>.png`, en un contenedor de
  Podman. Los PNG se commitean.
- `make theme-shots THEME=ambar`: una captura de cada pantalla en cada tipo de pantalla, en
  `out/shots/<tema>/`, con música de mentira (`app/tools/fake-mpd.py`): la biblioteca con varios
  artistas y, en `<tipo>-songs.png`, con uno solo, para ver las tarjetas de canción.
- `make theme-videos [THEME=neon]`: filma la rocola con cada tema, desde que prende hasta que suena una
  canción, y deja los videos de la página y las animaciones del README en `landing/video/` (y en inglés en
  `landing/en/video/`). Dibuja la propia app, con el reloj y la música simulados. Necesita `ffmpeg`.

## Cambiar de tema

En Ajustes (mantené F10, o el botón Menú, tres segundos), **«Tema»** pasa al siguiente: Ámbar, Cromo, Neón, Display y los que hayas sumado. Cambia en el
momento y queda guardado en `/etc/rocola/theme.conf`; en el sistema en vivo dura hasta apagar, y si instalás la
rocola con un tema elegido, el disco arranca con ése.

Sin nada elegido ahí, vale `theme` en `/etc/rocola/rocola.toml`, con el nombre de una carpeta de `themes/`
(`theme = "neon"`); la variable `ROCOLA_THEME` manda sobre los dos (ver [07](07-rocola-app.md)).

## Logo

El logo de Rocola es el arco de la rocola, con aro de bronce y vidrio ámbar, una «R» adentro y la palabra
ROCOLA abajo, en Limelight. Las letras están pasadas a trazos, así que no hace falta tener la fuente. Los
archivos están en `docs/logo/`:

| Archivo | Para |
| :--- | :--- |
| `rocola-logo.svg` | Fondos oscuros: la palabra va en la luz ámbar. |
| `rocola-logo-tinta.svg` | Fondos claros: la palabra va en tinta. |
| `rocola-icono.svg`, `rocola-icono-512.png` | Ícono y favicon: el arco con la «R», con la letra más gruesa para que se lea a 16 y 32 px. |

La app no usa el logo: en la pantalla manda la marquesina, con el título de `[branding]`.

## Fuentes y licencias

Las tipografías incluidas tienen que tener licencia OFL o Apache. Cada una se anota en
`app/assets/fonts/README.md`.

Siguiente: [10 · Grabar el pendrive](10-flashing-usb.md).
