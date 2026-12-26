# 03 · Boot y modo live

*[English](03-boot-and-live.en.md) · Español*

## Cadena de arranque

```
Firmware (BIOS o UEFI x64)
  └─ GRUB
      └─ kernel i386 (686-pae) + initrd con live-boot
          └─ monta filesystem.squashfs + overlay (tmpfs)   ← corre en RAM, no escribe el USB
              └─ systemd
                  ├─ rocola-display-setup.service   (driver y modo de video: VGA / 15 kHz)
                  └─ getty@tty1 con autologin de `rocola`
                      └─ ~/.bash_profile → startx → rocola-session
                          ├─ PipeWire + WirePlumber + MPD   (audio, en la sesión)
                          └─ app SDL2 a pantalla completa
```

## live-boot + squashfs + overlay

El sistema de archivos raíz es de **solo lectura** (`filesystem.squashfs`); `live-boot` le monta un
**overlay** en RAM. Ventajas:

- **No desgasta el pendrive** (las escrituras van a tmpfs).
- Permite **probar la rocola antes de instalar**.
- Arranque consistente: cada boot parte del mismo estado.

Como contrapartida, **los cambios en vivo no persisten** (es a propósito). La persistencia real llega
al **instalar** en disco, donde el root es read-write y `/music` es una partición aparte.

## Autologin + autostart (sin escritorio)

No hay entorno de escritorio. Para que sea liviano en i386/2 GB:

- `getty@tty1` con **autologin** del usuario `rocola`.
- Su `~/.bash_profile` lanza `startx` con `rocola-session` como único cliente: **Xorg mínimo** y la
  **app SDL2 a pantalla completa**, sin window manager. Si X o la app terminan, el login se cierra,
  getty vuelve a entrar solo y la UI arranca de nuevo (kiosco).
- El audio vive en esa misma sesión: `rocola-session` levanta PipeWire, WirePlumber y **MPD** (MPD
  no es un servicio del sistema; `mpd.service` está enmascarado) y la app se conecta a MPD.

Archivos relevantes (en `os/rootfs-overlay/`):

```
etc/systemd/system/getty@tty1.service.d/autologin.conf
etc/systemd/system/rocola-display-setup.service
home/rocola/.bash_profile        (autologin → startx)
opt/rocola/                      (la app)
usr/local/bin/rocola-session     (audio + MPD + app, dentro de X)
```

Si la UI se cierra 5 veces en 2 minutos, el autologin deja de relanzarla: tty1 queda en la consola
con el motivo y la forma de reintentar, en vez de un bucle que tapa la pantalla.

## Menú de arranque

El pendrive muestra un menú corto durante cinco segundos y sigue solo con la primera entrada:

| Entrada | Qué hace |
|---------|----------|
| «Rocola» | la rocola en español; el kernel maneja la placa de video y reconoce qué pantalla hay |
| «Rocola in English» | lo mismo, en inglés (`rocola.lang=en`) |
| «Si la pantalla queda negra · If the screen stays black» | modo seguro (`nomodeset`): la imagen que deja el firmware, sin tocar la placa. Anda en casi cualquier PC, sin 15 kHz |
| «Opciones para técnicos · For technicians» | consola de recuperación (`rocola.noui`) y el kernel sin PAE, para algunos Pentium M, VIA C3 y AMD Geode |

Como el modo live no guarda nada entre arranques, en el pendrive el idioma se elige acá; después se
cambia en Ajustes («Idioma / Language») y, al instalar, queda guardado en
`/etc/rocola/language.conf`.

**El disco instalado no muestra menú.** Para verlo hay que apretar Esc apenas prende: ahí están la
consola de recuperación y, en «Advanced options», el kernel sin PAE. Las «recovery mode» de Debian
están apagadas: piden la clave de root, y root está bloqueado.

En los dos casos, mientras arranca se ve el logo con «Prendiendo…» (Plymouth, en
`usr/share/plymouth/themes/rocola`), que queda hasta que la rocola abre: `rocola-logo-off.path` lo cierra con la app
ya dibujada. En el disco aparece antes, desde GRUB (`/etc/grub.d/06_rocola`), porque leer el kernel y el initramfs es
lo que más tarda en una PC vieja. Por eso también el initramfs va sin los drivers que ahí no se usan
(`etc/initramfs-tools/hooks/rocola`).

Si el pendrive o el disco no se pueden leer, después de unos dos minutos la pantalla lo dice en palabras llanas y deja
abajo la consola del initramfs (`etc/initramfs-tools/scripts/panic/rocola`).

## Si la imagen no aparece, prueba sola el modo seguro

En el disco, GRUB anota cada arranque (`/etc/grub.d/06_rocola`) y, cuando la rocola lleva ocho
segundos en pantalla, `rocola-boot-ok` borra la cuenta. Si dos arranques seguidos no llegaron, porque
la pantalla quedó negra y alguien la apagó y la prendió, el tercero va en modo seguro. Si con eso
anda, queda así. Para volver a probar el otro: Ajustes →
**Tipo de pantalla** → **Automática**, y después apagarla y prenderla.

## BIOS y UEFI x64

- **BIOS**: GRUB-PC desde el MBR. Funciona en PCs de 32 y 64 bits.
- **UEFI x64**: GRUB-EFI amd64 desde la ESP, que carga el **kernel i386**. (UEFI de 32 bits puro no
  está soportado.)

## Servicios

Arrancan solos `rocola-hostname` (le pone a la PC un nombre propio, `rocola-7f`, sacado de su placa de
red), `rocola-display-setup`, `rocola-music-import` (deja a la vista la música que viaja en la imagen),
`systemd-networkd` y `bluetooth`. `rocola-ssh` prende el acceso por red solo si hay una clave aceptada
(ver [11](11-troubleshooting.md)). `mpd.service` y `mpd.socket` están enmascarados: a MPD lo lanza
`rocola-session`.

Otras unidades las arranca la app cuando hacen falta, y polkit le deja arrancar solo esas: el
instalador y la revisión de discos ([04](04-installer.md)), el cambio de pantalla
([05](05-display-crt-15khz.md)) y las claves. La app y root se hablan por archivos en `/run/rocola` (lo
que pide la app) y `/run/rocola-system` (lo que contesta root). `rocola-usb-music@.service` lo arranca
udev al enchufar un pendrive.

## Depuración

Para ver por qué no arrancó la UI: `journalctl -b -t startx -t rocola-session` y
`/var/log/Xorg.0.log`. `rocola` está en el grupo `systemd-journal`, así que desde la consola
`journalctl` muestra los logs de todo el sistema sin root. Más en [11](11-troubleshooting.md).

Siguiente: [04 · Instalador](04-installer.md).
