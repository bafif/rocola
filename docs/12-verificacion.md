# 12 · Verificación (qué está probado y qué no)

*[English](12-verificacion.en.md) · Español*

Cómo se prueba la rocola y qué está probado hoy. Lo que todavía depende de hardware físico está al
final.

## Tests automáticos

```bash
make app-test      # la app con pytest, sin pantalla ni audio (driver dummy de SDL y un MPD falso)
make app-lint      # ruff
make os-test       # los scripts del SO que corren sin root (import de música, video y discos)
make pc-test       # el programa para Windows y Linux
make theme-check   # contraste, letras con tilde y archivos de cada tema
```

Los tests de la app también revisan que cada texto de pantalla esté en los dos idiomas, que cada
documento tenga su par en el otro idioma y que no haya enlaces rotos. El CI
(`.github/workflows/ci.yml`) corre ruff, pytest, shellcheck sobre los scripts y el test del import en
cada push a `main` y en cada pull request. La imagen no se arma en el CI: es pesada y se arma a mano.

## Probar la imagen en QEMU

```bash
make rootfs && make image
file out/rocola-i386.img                          # ISO 9660 con sector de arranque
podman run --rm -i rocola-builder \
  sh -c 'cat > /tmp/r.img && xorriso -indev /tmp/r.img -report_el_torito plain' < out/rocola-i386.img
                                                  # una entrada BIOS y una UEFI
qemu-system-i386 -enable-kvm -m 2048 -cdrom out/rocola-i386.img          # por BIOS
qemu-system-x86_64 -enable-kvm -m 2048 \
  -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE.fd \
  -drive if=pflash,format=raw,file=/tmp/vars.fd -cdrom out/rocola-i386.img   # por UEFI x64
```

`/tmp/vars.fd` es una copia de `OVMF_VARS.fd`; las rutas de OVMF cambian según la distribución. Con
la entrada por defecto, la rocola llega a pantalla completa con MPD conectado; sin música, lo dice y
manda al menú para importar canciones.

Para no hacerlo a mano, `image/qemu-test.py` arranca la imagen, espera a que la rocola abra y conteste a una tecla, y deja
las capturas en `out/qemu/`:

```bash
make qemu-test                                   # la imagen, por BIOS y por UEFI, y la instalación en un disco vacío
image/qemu-test.py live --firmware uefi          # una sola cosa; con --key safe, el modo seguro
image/qemu-test.py install --firmware bios       # instala y arranca solo desde ese disco
```

No reemplaza mirar las capturas, y no cubre el sonido, los pendrives con música ni actualizar.

## El instalador, sin intervención

`rocola-selftest.service` corre el instalador en modo desatendido cuando el kernel arranca con
`rocola.selftest`; en cualquier otro arranque sale sin hacer nada. Para probarlo:

1. Arrancá la ISO en QEMU con un segundo disco vacío de 14 GB o más.
2. En el menú de GRUB, editá la entrada (tecla `e`) y agregale a la línea `linux` `rocola.selftest` y
   `rocola.selftest.target=/dev/sdX` con el disco vacío (por defecto, `/dev/sdb`). Con
   `rocola.selftest.keep_music=yes` reinstala conservando `/music`.
3. La consola muestra la tabla de particiones, el final del log del instalador y
   `SELFTEST_RESULT: OK` (o `FAIL(<código>)`), y la máquina se apaga.
4. Arrancá solo con ese disco: la rocola abre sola, por BIOS y por UEFI.

## Qué está probado

En QEMU/KVM, con la ISO de la versión 0.2.0 armada desde el repo:

- **Arranque desde un pendrive** hecho con el programa, por BIOS, y con el ISO solo, por UEFI x64: menú corto, logo y
  biblioteca, con la música del mismo pendrive o la de muestra.
- **Instalar desde la pantalla** en un disco vacío, con las canciones cargadas durante la prueba, y **por la red** con
  las funciones del programa. El disco arranca solo, por BIOS y por UEFI x64.
- **Actualizar**: se conservan la música, el tema y las claves de acceso, y no se duplica ninguna canción.
- **Un segundo pendrive** con 41 canciones: los avisos de la copia, `TEMA01.MP3`, la portada, las fotos que quedan
  afuera y una clave desconocida, que pide permiso en la pantalla.
- **Tipo de pantalla**: el cambio a 15 kHz muestra la carta de ajuste y, sin apretar nada, vuelve al anterior.
- **Modo seguro**: después de dos arranques cortados antes de abrir, el tercero entra solo y queda así.
- **Sonido**: el saludo de encendido y una canción, medidos en la grabación de QEMU.
- **Cuando no se puede leer el pendrive**, el mensaje llano en vez del logo.

En QEMU, UEFI pone el USB 3 donde un kernel de 32 bits no llega: ahí se prueba con `-device usb-ehci`.

El programa para Windows y Linux tiene sus propios tests (`make pc-test`): el pendrive que arma se revisa con
`fsck.vfat`. Todavía no se probó en Windows ni grabando un pendrive de verdad.

De versiones anteriores, también en QEMU, y sin repetir en esta:

- **Cambio de tema** desde el menú, en vivo por BIOS y por UEFI; en el disco instalado el tema elegido sigue
  después de reiniciar.
- **Arranque en vivo** hasta la rocola a pantalla completa con MPD conectado, con la entrada por
  defecto: por BIOS (800×600 por VBE, con 32 y con 16 bits de color) y por UEFI x64 (GOP de OVMF,
  1280×800). Capturas: [BIOS](screenshots/qemu-boot-ui.png) y [UEFI](screenshots/qemu-uefi-boot-ui.png).
- **Desde un pendrive Ventoy** (1.1.19, modo normal), por BIOS y por UEFI x64: la rocola abre, el
  instalador se abre desde el menú y no ofrece el pendrive como destino, y el disco arranca solo. En
  QEMU por UEFI hay que usar `-device bochs-display`: con `-vga std`, Ventoy deja la placa emulada en
  un modo inservible antes de cargar la ISO.
- **Sonido**: el tema elegido en pantalla sale por la placa emulada (medido en la grabación de QEMU),
  en vivo y desde el disco.
- **Sin KMS ni framebuffer** por BIOS: la rocola abre con el driver `vesa`. Con la entrada KMS abre con
  `modesetting`.
- **Kernel sin PAE**: en vivo, instalado y arrancando desde el disco, que queda sólo con ese kernel.
- **Con la partición de música dañada**, el disco instalado abre igual y avisa que no hay música.
- **Instalación** a un disco vacío o a uno viejo con MBR y particiones: particiona, clona, instala GRUB para BIOS y UEFI, y el disco
  arranca solo a la rocola por BIOS y por UEFI, varias veces seguidas
  ([BIOS](screenshots/installed-bios-boot-ui.png), [UEFI](screenshots/installed-uefi-boot-ui.png)).
  Un disco de menos de 14 GB se rechaza con un mensaje que lo dice.
- **Reinstalar conservando la música**: las canciones importadas en el disco siguen en la biblioteca.
- **Import desde un segundo pendrive**, enchufado al arrancar o con la rocola andando: entra el audio
  sin importar las mayúsculas (`TEMA01.MP3`) y con sus portadas (al lado de un `Folder.jpg` queda un
  `cover.jpg`), y quedan afuera las fotos y las carpetas sin audio
  ([captura](screenshots/qemu-bios-usb-import.png)).
- **Biblioteca precargada**: con archivos en `os/rootfs-overlay/opt/rocola/music/`, el sistema en vivo
  los muestra sin enchufar nada.
- **La app en la imagen**: la navegación por artista y álbum, «Reproduciendo» con la portada, elegir
  una canción con la cola terminada (suena la elegida), un mapeo de `[keys]` en `rocola.toml` y
  «Probar controles».

## En hardware real

El sistema en vivo arranca en una PC real desde un pendrive con Ventoy. Falta probar:

- El video a 15 kHz en un monitor de arcade o un televisor: depende de la placa y del driver, y QEMU
  no lo puede comprobar.
- Un encoder de arcade USB real (el mapeo por teclado está probado en QEMU).
- El import desde un segundo pendrive, la biblioteca precargada y reinstalar conservando `/music`.
- Lo que el proyecto busca: una desktop vieja con un monitor de tubo y controles de arcade.

Siguiente: [13 · Grabar con Rufus](13-rufus-windows.md).
