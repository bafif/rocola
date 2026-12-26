<div align="center">

<img src="docs/logo/rocola-icono.svg" width="96" alt="">

# Rocola

**Convertí una computadora de escritorio vieja en una rocola con un solo pendrive.**<br>
[English](README.md) · [Sitio](https://bafif.github.io/rocola/) · [Descargar](https://github.com/bafif/rocola/releases/latest) · [Instalar](#instalar) ·
[Cómo se usa](#cómo-se-usa)

</div>

Arrancás una PC vieja desde el pendrive y aparece una rocola a pantalla completa, lista para sonar. Cuando lo
decidís, un instalador guiado la copia al disco interno: desde ahí la PC arranca directo en la rocola, se maneja con
controles de arcade y anda en un monitor moderno o de tubo. Suena por la salida analógica, HDMI, USB o parlantes
Bluetooth, y habla español e inglés.

<table align="center">
<tr><td align="center"><img src="landing/video/ambar.webp" width="400" alt="La rocola con el tema Ámbar: se elige una canción en la biblioteca y empieza a sonar."><br><b>Ámbar</b> · Fines de los 40</td>
<td align="center"><img src="landing/video/cromo.webp" width="400" alt="La rocola con el tema Cromo: se elige una canción en la biblioteca y empieza a sonar."><br><b>Cromo</b> · Mediados de los 50</td></tr>
<tr><td align="center"><img src="landing/video/neon.webp" width="400" alt="La rocola con el tema Neón: se elige una canción en la biblioteca y empieza a sonar."><br><b>Neón</b> · Los 60 y 70</td>
<td align="center"><img src="landing/video/display.webp" width="400" alt="La rocola con el tema Display: se elige una canción en la biblioteca y empieza a sonar."><br><b>Display</b> · Los 80</td></tr>
</table>

## Por qué Rocola

- **Cuatro temas, cuatro épocas.** Ámbar (fines de los 40), Cromo (mediados de los 50), Neón (los 60 y 70) y Display
  (los 80) cambian todo lo que se ve; se elige con «Tema», en Ajustes, y [podés hacer el
  tuyo](docs/09-branding-theming.md). [Videos](https://bafif.github.io/rocola/#temas).
- **Se prueba sin tocar el disco.** El sistema en vivo corre en RAM sobre la imagen de solo lectura del pendrive:
  no se escribe nada en la PC hasta que instalás.
- **Nunca borra un disco por su cuenta.** El instalador se abre a mano, desde Ajustes, y solo en el pendrive; muestra
  qué tiene cada disco y hay que mantener un botón cinco segundos. Al actualizar quedan la música y los ajustes.
- **Hecha para PCs viejas.** Debian i386 con kernel PAE y uno sin PAE de respaldo, unos 2 GB de RAM, y arranque por
  BIOS (PCs de 32 y de 64 bits) o UEFI x64.
- **Alcanzan una palanca y un botón.** Los encoders de arcade que se presentan como teclado o como joystick andan a la
  vez, y «Configurar botones» los pide de a uno, en la pantalla.
- **También monitores de tubo.** Monitores VGA y pantallas de arcade o TV de 15 kHz: el tipo de pantalla se elige en
  Ajustes y, si la imagen no se ve, vuelve sola a la anterior. Los 15 kHz dependen de la placa de video y su driver.
- **Para la casa o para un local.** Con fichas o sin fichas, y con un menú corto para los invitados aparte del del
  dueño.
- **La música queda.** Precargada en la imagen, o copiada desde un segundo pendrive apenas lo enchufás. En la rocola
  instalada vive en una partición `/music` que sobrevive a las reinstalaciones.

## Instalar

Hace falta un pendrive de 1 GB o más (**se borra entero**).

**Con el programa para Windows y Linux.** Baja la rocola, la comprueba, la graba y, si querés, le pone tu música:

- **Windows 10 u 11:** bajá `Rocola.exe` de la [última versión](https://github.com/bafif/rocola/releases/latest) y
  abrilo.
- **Linux:** bajá [`rocola_pc.py`](desktop/rocola_pc.py) y corré `python3 rocola_pc.py`; con `--tui`, en la terminal.

La guía está en [El programa para Windows y Linux](docs/15-programa-pc.md).

**Con otra herramienta.** Bajá `rocola-i386-<versión>.iso` y su `SHA256SUMS.txt` de la misma página y grabalo con
[Rufus en modo DD](docs/13-rufus-windows.md), Ventoy, balenaEtcher o `dd`: los pasos de cada una están en
[Grabar el pendrive](docs/10-flashing-usb.md).

En una PC con UEFI, desactivá Secure Boot: el cargador de arranque no está firmado.

### Armar la imagen

Con Podman (alcanza sin root) y `make`; todo lo demás corre en contenedores:

```sh
git clone https://github.com/bafif/rocola && cd rocola
make rootfs                # el SO como imagen de contenedor (FROM i386/debian:bookworm)
make image                 # out/rocola-i386.img: una ISO híbrida para BIOS y UEFI x64
make flash DEV=/dev/sdX    # la graba en el pendrive (lo borra)
```

El detalle está en [Pipeline de build](docs/02-build-pipeline.md).

## Cómo se usa

1. **Arrancá la PC vieja desde el pendrive**, con su menú de arranque o cambiando el orden de arranque. Se abre sola en
   español; para inglés, elegí «Rocola in English».
2. **Poné música.** Enchufá un segundo pendrive con canciones: se copian solas y la pantalla avisa cuándo sacarlo.
   Con las flechas y Enter te movés y elegís; F10 abre el menú. Los botones de arcade están en
   [Controles de arcade](docs/06-arcade-controls.md).
3. **Instalala.** Mantené F10, o el botón Menú, tres segundos para abrir los ajustes y elegí «Instalar en disco».
   Elegí el disco (14 GB o más), confirmá manteniendo el botón y, al terminar, sacá el pendrive: desde ahí la PC
   arranca directo en la rocola. No hace falta teclado.

## Estado

- **Beta.** En QEMU/KVM anda de punta a punta: arranca por BIOS y por UEFI x64, se instala desde la pantalla o por la
  red en un disco que después arranca solo, toma la música de un segundo pendrive y, al actualizar, conserva la
  música, el tema y las claves.
- **En hardware real**, el sistema en vivo de una versión anterior arrancó desde un pendrive con Ventoy. Todavía no se
  probaron ahí los 15 kHz en un monitor de tubo, un encoder de arcade ni la instalación. El programa todavía no se
  probó en Windows.
- **Lo que viene** está en la [hoja de ruta](ROADMAP.md).

## Más documentación

- [Arquitectura](ARCHITECTURE.md): cómo encajan las partes, las decisiones de fondo y cómo está organizado el repo.
- [Visión general](docs/01-overview.md): objetivos, lo que no busca y glosario.
- [Pipeline de build](docs/02-build-pipeline.md): del contenedor a la imagen, y los archivos de cada versión.
- [Arranque y modo en vivo](docs/03-boot-and-live.md): la cadena de arranque, el menú de arranque y la recuperación.
- [Instalador](docs/04-installer.md): sus pasos, las particiones, actualizar y el modo desatendido.
- [Video](docs/05-display-crt-15khz.md): VGA, monitores de tubo de 15 kHz y el driver de video.
- [Controles de arcade](docs/06-arcade-controls.md): los botones, cómo reasignarlos y cómo probarlos.
- [La app](docs/07-rocola-app.md): las pantallas, el idioma, los ajustes y el desarrollo local.
- [Música](docs/08-music-management.md): precargarla, importarla desde un pendrive y organizarla.
- [Temas](docs/09-branding-theming.md): el formato de un tema, los tipos de pantalla, los efectos y las herramientas.
- [Grabar el pendrive](docs/10-flashing-usb.md): cada herramienta, cómo comprobar el pendrive y probarlo en QEMU.
- [Problemas comunes](docs/11-troubleshooting.md): build, arranque, video, audio, controles y SSH para depurar.
- [Verificación](docs/12-verificacion.md): los tests, y qué está probado en QEMU y en hardware real.
- [Rufus en Windows](docs/13-rufus-windows.md): el modo DD y qué significa cada opción.
- [Audio](docs/14-audio.md): PipeWire, cómo elegir la salida y Bluetooth.
- [El programa para Windows y Linux](docs/15-programa-pc.md): preparar el pendrive e instalar por la red.

## Licencia

[MIT](LICENSE) © 2026 Bautista D. Fiori
