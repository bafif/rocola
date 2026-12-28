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
(`.github/workflows/ci.yml`) corre todo eso menos `make theme-check`, más shellcheck sobre los scripts, en cada push a
`main` y en cada pull request; el programa se prueba en Linux y en Windows. En `main`, además, se arma la imagen y se la
prueba en QEMU antes de publicarla ([02](02-build-pipeline.md)).

## Probar la imagen en QEMU

```bash
make rootfs && make image
make qemu-test                                   # todo: por BIOS, UEFI y modo seguro, e instalar en un disco vacío
image/qemu-test.py live --firmware uefi          # una sola cosa; con --key safe, el modo seguro
image/qemu-test.py install --firmware bios       # instala y arranca solo desde ese disco
```

La prueba arranca la imagen, espera a que la rocola abra y conteste a una tecla, y deja las capturas en `out/qemu/`. No
reemplaza mirarlas, y no cubre el sonido, los pendrives con música ni actualizar.

`make qemu-test` corre en un contenedor que trae QEMU y no monta nada. En una PC lenta o muy cargada, subile el tiempo de
espera con `QEMU_TIMEOUT=420`. `image/qemu-test.py` corre suelto y usa el QEMU de tu sistema.

Si algo falla, el registro trae el motivo, la última captura en base64 (se pega en `base64 -d > captura.png`) y los
últimos mensajes de la consola. Con `QEMU_FALLBACK=1`, lo que falla con KVM se repite con el procesador real de la
máquina y después sin KVM, que es más lento: así se distingue un problema de la imagen de uno de la máquina que la
prueba. GitHub la corre de esa forma.

Para mirar algo a mano:

```bash
file out/rocola-i386.img                          # ISO 9660 con sector de arranque
podman run --rm -i rocola-builder \
  sh -c 'cat > /tmp/r.img && xorriso -indev /tmp/r.img -report_el_torito plain' < out/rocola-i386.img
                                                  # una entrada BIOS y una UEFI
qemu-system-i386 -enable-kvm -m 2048 -cdrom out/rocola-i386.img          # por BIOS
qemu-system-x86_64 -enable-kvm -m 2048 \
  -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE.fd \
  -drive if=pflash,format=raw,file=/tmp/vars.fd -cdrom out/rocola-i386.img   # por UEFI x64
```

`/tmp/vars.fd` es una copia de `OVMF_VARS.fd`; las rutas de OVMF cambian según la distribución. La rocola llega a
pantalla completa y, sin música propia, muestra las canciones de muestra.

Dos casos piden una opción más, los dos por UEFI:

- **Un pendrive por USB**: `-device usb-ehci`. El USB 3 queda donde un kernel de 32 bits no llega.
- **Un pendrive Ventoy**: `-device bochs-display`. Con `-vga std`, Ventoy deja la placa simulada inservible antes de
  cargar la imagen.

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

En QEMU con KVM, sobre la imagen de la 0.2.0:

| Qué | Qué se comprobó |
|-----|-----------------|
| Arrancar del pendrive | menú corto, logo y biblioteca: por BIOS, con un pendrive hecho con el programa y su música; por UEFI x64, con la imagen sola ([BIOS](screenshots/qemu-boot-ui.png), [UEFI](screenshots/qemu-uefi-boot-ui.png)) |
| Instalar desde la pantalla | en un disco vacío, con las canciones cargadas durante la prueba; el disco arranca solo por BIOS y por UEFI x64 ([BIOS](screenshots/installed-bios-boot-ui.png), [UEFI](screenshots/installed-uefi-boot-ui.png)) |
| Instalar por la red | con las funciones del programa; el disco arranca igual |
| Actualizar | quedan la música, el tema y las claves de acceso, y no se duplica ninguna canción |
| Copiar un segundo pendrive | 41 canciones, `TEMA01.MP3` y la portada; las fotos quedan afuera y una clave desconocida pide permiso ([captura](screenshots/qemu-bios-usb-import.png)) |
| Tipo de pantalla | el cambio a 15 kHz muestra la carta de ajuste y, sin apretar nada, vuelve al anterior |
| Modo seguro | después de dos arranques cortados antes de abrir, el tercero entra solo y queda así |
| Sonido | el saludo de encendido y una canción, medidos en la grabación de QEMU |
| Un pendrive que no se puede leer | un mensaje llano en lugar del logo |

Con la 0.1.3 o una anterior, sin repetir todavía en la 0.2.0:

| Qué | Qué se comprobó |
|-----|-----------------|
| Un pendrive Ventoy (1.1.19, modo normal) | abre por BIOS y por UEFI x64, no se ofrece como destino, y el disco instalado arranca solo |
| Kernel sin PAE | en vivo, instalado y arrancando del disco, que queda solo con ese kernel |
| Un disco viejo con MBR y particiones | se instala y arranca por BIOS y por UEFI x64 |
| Un disco de menos de 14 GB | se rechaza con un mensaje que lo dice |
| La partición de música dañada | la rocola abre igual y avisa que no hay música |
| Sin KMS ni framebuffer, por BIOS | abre con el driver `vesa`; con 16 bits de color también se ve |
| Música precargada en la imagen | aparece sin enchufar nada |
| El tema elegido en pantalla | sigue después de reiniciar el disco instalado |
| Un `[keys]` en `rocola.toml` y «Probar controles» | la tecla cambiada hace lo que dice |

El programa para Windows y Linux tiene sus propios tests, y el pendrive que arma se revisa con `fsck.vfat`.

## Qué falta probar

| Qué | Por qué no alcanza con QEMU |
|-----|-----------------------------|
| Una PC vieja entera, del pendrive al disco | la placa de video, la BIOS y los discos son los de verdad |
| Una PC con video AMD integrado | el driver que falla queda afuera, y falta verla con el video por defecto de la 0.2.0 |
| Un monitor de arcade o una tele de tubo a 15 kHz | depende de la placa y de su driver |
| Una botonera con su plaquita USB | los botones se probaron con un teclado y con tests |
| Un parlante Bluetooth | QEMU no tiene Bluetooth |
| El programa en Windows, grabando un pendrive de verdad | en Windows corren sus tests, no la grabación |

En una PC real se vio andar el sistema en vivo de una versión anterior, desde un pendrive Ventoy. Si la probás en la tuya,
contá en [Issues](https://github.com/bafif/rocola/issues) qué PC es, qué placa de video tiene y qué viste.

Siguiente: [13 · Grabar con Rufus](13-rufus-windows.md).
