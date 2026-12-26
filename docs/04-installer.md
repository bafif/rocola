# 04 · Instalar en el disco

*[English](04-installer.en.md) · Español*

Copia la rocola del pendrive al disco de la PC, que desde entonces arranca sola. **Nunca** formatea un
disco que nadie eligió: se elige en la pantalla y se confirma manteniendo un botón cinco segundos.

## Desde la rocola

Se maneja con la palanca y un botón; no hace falta teclado.

1. Ajustes (mantener Menú tres segundos) → **Instalar en disco**. La opción aparece solo cuando la rocola
   corre desde el pendrive.
2. **El disco.** La lista dice la marca, el tamaño y qué tiene adentro («Windows, Fotos · 212 GB
   ocupados»). El pendrive no aparece, y los discos de menos de 14 GB salen como «muy chico».
3. **Si en ese disco ya hay una rocola**, ofrece dos cosas: «Actualizar esta rocola», que cambia el
   programa y conserva todo, o «Instalar de cero».
4. **Si se cargó música mientras se probaba**, pregunta si la lleva al disco. La música de muestra no
   se copia nunca.
5. **Confirmar.** Con el disco y su contenido a la vista, hay que mantener Elegir cinco segundos; tres
   si está vacío o si es una actualización, donde no se pierde nada. Soltar antes no hace nada.
6. La pantalla muestra el avance y cuánto falta. Al terminar, se saca el pendrive y se aprieta Elegir
   para reiniciar.

El idioma y el tipo de pantalla son los que la rocola tiene en ese momento; los dos se cambian después
desde el menú.

## Desde otra computadora

El [programa para Windows y Linux](15-programa-pc.md) hace lo mismo por la red en una PC que ya
arrancó con el pendrive, si ese pendrive lleva la clave de la computadora. La rocola avisa en su
pantalla: «Me están instalando desde otra computadora. NO LA APAGUES».

Preparar varias rocolas iguales de una vez no está hecho: se instalan de a una.

## Desde una consola

`systemctl start rocola-installer-console` abre el mismo instalador en modo texto (`whiptail`), con
teclado, en la tty8. Ahí la confirmación se escribe: BORRAR.

## Cómo funciona

La app corre como el usuario `rocola`, sin permiso sobre los discos. Deja las respuestas en un archivo
y le pide a systemd que arranque una unidad; polkit le deja arrancar solo esas:

| Unidad | Qué hace |
|--------|----------|
| `rocola-disk-probe.service` | mira cada disco montándolo de solo lectura y escribe qué hay en `/run/rocola-system/disks.json` |
| `rocola-installer.service` | lee `/run/rocola/install.conf`, revisa cada respuesta y corre `rocola-install --answers` |

El instalador vuelve a comprobar que el disco es el que se eligió (por su número de serie o, si no
tiene, por su tamaño y su modelo): si alguien cambió un cable en el medio, no escribe. El avance queda
en `/run/rocola-system/install.json`, que es lo que muestran la pantalla y el programa.

Después: particiona, clona el sistema en vivo con `rsync`, instala GRUB para BIOS y para UEFI x64 y
escribe `/etc/fstab` por UUID. Si el pendrive arrancó en modo seguro, el disco también
([03](03-boot-and-live.md)); con el kernel sin PAE, queda solo ese kernel.

## Esquema de particiones y por qué

| Part | Tipo | Motivo |
|------|------|--------|
| BIOSBOOT | `ef02` (2 MiB, sin FS) | **obligatoria para arrancar por BIOS desde GPT**: GRUB embebe ahí su `core.img` (en GPT no hay hueco post-MBR como en MBR). Sin ella, `grub-install --target=i386-pc` falla. |
| ESP | FAT32 (`ef00`) | requerido para arrancar por UEFI x64 (`/EFI/BOOT/BOOTX64.EFI`) |
| ROOT | ext4 | sistema; se **reescribe** en cada (re)instalación |
| `/music` | ext4 | la música; **persiste** entre reinstalaciones |

Con `/music` aparte se puede actualizar el SO sin perder la música. Y el esquema GPT con la BIOS
Boot Partition más la ESP hace que el mismo disco arranque por BIOS y por UEFI x64. Si se instala
arrancando por BIOS, el MBR de protección queda marcado como activo, porque muchas BIOS viejas no
arrancan un disco sin esa marca.

La rocola se apaga de la llave, así que un disco dañado no tiene que impedir que abra: el chequeo al
arrancar repara solo (`fsck.repair=yes`), y `/music` y la ESP van con `nofail` en `/etc/fstab`.

La instalación completa (particionar, clonar, GRUB) está probada en QEMU, y el disco que queda arranca
a la UI por BIOS y por UEFI (ver [12 · Verificación](12-verificacion.md)).

## Actualizar

Es la misma instalación sobre un disco que ya tiene una rocola. Reescribe el sistema y conserva la
partición `/music` y los ajustes: botones, parlantes (también los Bluetooth emparejados), tipo de
pantalla, idioma, tema, nombre, claves de acceso y el uso con fichas. Si se corta a la mitad, la música sigue ahí y
la próxima vez el instalador la encuentra («quedó una rocola a medio actualizar»).

## Modo desatendido (test / CI)

Para validar el instalador sin intervención (QEMU/CI), `rocola-install` acepta variables de entorno
que reemplazan los prompts de la TUI:

```bash
ROCOLA_UNATTENDED=1 ROCOLA_TARGET=/dev/sdX \
  ROCOLA_KEEP_MUSIC=no ROCOLA_DISPLAY=auto  rocola-install
```

`ROCOLA_LANG=es` (o `en`) fija además el idioma de la rocola instalada; sin ella, queda el de su
locale.

En uso normal no se usa: el menú de la rocola siempre lanza el flujo interactivo con confirmación.
Lo usa el arnés de prueba (`rocola-selftest.service`, que solo se activa con `rocola.selftest` en
la línea de comandos del kernel); ver [12 · Verificación](12-verificacion.md).

Siguiente: [05 · Video VGA y 15 kHz](05-display-crt-15khz.md).
