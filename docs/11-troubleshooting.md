# 11 · Resolución de problemas

*[English](11-troubleshooting.en.md) · Español*

## Build

**`make rootfs` falla con "exec format error" / no corre i386**
El host no puede ejecutar binarios i386. En CPUs x86-64 suelen correr nativos; si no, registrá
binfmt una sola vez con el emulador de la distribución:
```bash
sudo pacman -S qemu-user-static qemu-user-static-binfmt   # Arch
sudo apt install qemu-user-static                         # Debian / Ubuntu
```

**`make rootfs` falla con `Failed to fetch ... Unable to connect to deb.debian.org`**
Blip de red al bajar paquetes. El Containerfile ya reintenta (`Acquire::Retries` + reintento del
install con `--fix-missing`); volvé a correr `make rootfs` y normalmente completa.

**`make image` falla**
El armado usa `grub-mkrescue` (xorriso + mtools), **sin privilegios ni loop devices**. Si falla,
suele faltar `xorriso`/`mtools`/`grub-pc-bin`/`grub-efi-amd64-bin` en el builder (los trae
`image/Containerfile.builder`). No necesita `--privileged` ni `/dev`.

**La imagen queda enorme**
Ronda los 650 MiB. Si pesa mucho más y la armaste con `WITH_MUSIC=1`, es la música de
`os/rootfs-overlay/opt/rocola/music/`.

## Arranque

**La PC no bootea del pendrive**
- Activá USB/Legacy boot en la BIOS; probá el menú de booteo (F12/F8/Esc).
- Regrabá el pendrive (ver [10](10-flashing-usb.md)); puede haber quedado a medias.
- Por UEFI, desactivá Secure Boot: el cargador de la rocola no está firmado (ver [13](13-rufus-windows.md)).
- Para UEFI muy viejo: usá modo BIOS/CSM.
- Si se cuelga apenas arranca el kernel en una CPU muy vieja (algunos Pentium M, VIA C3, AMD
  Geode), probá «Opciones para técnicos» → «PC muy vieja: procesador sin PAE».

**Arranca pero queda en consola, no abre la rocola**
La UI la lanza el autologin de tty1 (`~rocola/.bash_profile` → `startx` → `rocola-session`).
Para ver el error:
```bash
journalctl -u rocola-display-setup.service -b        # config de video
journalctl -b -t startx -t rocola-session
```
Suele ser video (ver abajo) o que Xorg no levantó.

Si la UI se cae 5 veces en 2 minutos, el autologin deja de relanzarla y la consola muestra cómo
seguir. Para entrar a la consola a propósito: «Opciones para técnicos» →
«Consola de recuperación» en el pendrive; en el disco, Esc apenas prende.
El usuario `rocola` está en el grupo `systemd-journal`, así que ahí `journalctl` muestra los logs
de todo el sistema sin root.

## Entrar por la red

La rocola no deja entrar a nadie por la red mientras no tenga una clave. Con una, se puede entrar por SSH
como root, sin contraseñas.

**Darle una clave.** Lo más fácil es el [programa](15-programa-pc.md), que la pone en el pendrive. A
mano: en un pendrive cualquiera, una carpeta `claves` con el archivo `.pub` de tu computadora. Al
enchufarlo, la rocola muestra de quién es y qué permite, y hay que mantener Elegir cinco segundos para aceptarla.
Las que están en el mismo pendrive con el que arranca se aceptan solas: quien hizo ese pendrive ya decide qué corre.

**Ver y quitar claves.** Ajustes → Información muestra «Acceso por red: PRENDIDO» con los nombres, o
APAGADO. Desde ahí se quitan. Sin claves, el SSH se apaga.

```bash
ssh root@<ip>        # la IP está en Información
```

Desde el pendrive, la rocola tiene una identidad nueva en cada arranque y `ssh` va a protestar:
`-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null` lo evita. La imagen oficial no trae ninguna clave.

## Video

**La pantalla queda negra**
- Desde el pendrive: en el menú, «Si la pantalla queda negra».
- Desde el disco: apagala y prendela dos veces. A la tercera arranca sola en modo seguro.
- En un procesador AMD con el video adentro (una APU), el driver que falla en 32 bits queda afuera y se usa la imagen que
  deja la PC. Si igual queda negra, elegí también «Si la pantalla queda negra».

**Arcade o TV de tubo: «fuera de rango» o rayas**
- Ajustes → «Tipo de pantalla», con otro monitor enchufado si hace falta. Si la señal nueva no se ve, a los 15
  segundos vuelve la de antes.
- No todas las placas dan 15 kHz (ver [05](05-display-crt-15khz.md)).

**Imagen corrida en un tubo**
Se acomoda con los controles de ancho y de posición del monitor. Si no alcanza, probá otro tipo de tubo con
`MONITOR`, en `/etc/rocola/display.conf` (ver [05](05-display-crt-15khz.md)).

**Un monitor moderno se ve borroso**
Es el modo seguro, que usa la resolución que deja el firmware. Para volver a probar el normal en el disco:
Ajustes → **Tipo de pantalla** → **Automática**, y después apagarla y prenderla.

## Audio

**No suena nada**
- `mpc status` para ver si MPD reproduce y `mpc outputs` para ver sus salidas.
- Revisá el mixer (`alsamixer`): puede estar en mute o con el volumen en 0.
- En PCs con varias salidas, elegí la correcta desde Ajustes («Salida de audio») o fijala en
  `/etc/rocola/audio.conf`. Los comandos para revisarlo por SSH están en [14](14-audio.md).

## Controles

**Los botones no responden / hacen otra cosa**
- Mirá si el encoder está en modo teclado o joystick; ambos deberían andar (ver [06](06-arcade-controls.md)).
- Mantené dos botones cualesquiera cinco segundos, u ocho si hay uno solo: se abre «Configurar botones», que los pide de a uno.

## Música

**No aparecen las canciones importadas**
- La rocola dice en pantalla cómo terminó la copia. Si no dijo nada, el pendrive no se pudo leer.
- Forzá un re-escaneo con `mpc update`.
- Verificá que se copiaron a `/music` y que los formatos los soporta MPD.

## Instalación

**El instalador no lista mi disco**
- Algunos discos NVMe o RAID poco comunes pueden necesitar módulos extra; si te pasa, abrí un issue
  con el modelo.
- El propio pendrive de instalación se excluye a propósito.

¿Algo no cubierto? Abrí un issue en el repo con la salida de `journalctl -b` y el modelo de hardware.
