# 13 · Grabar con Rufus (Windows)

*[English](13-rufus-windows.en.md) · Español*

En Windows, lo más corto es el [programa de la rocola](15-programa-pc.md), que baja la imagen, la comprueba y la graba.
Esto es para quien prefiere [Rufus](https://rufus.ie). Los pasos de balenaEtcher, Ventoy y `dd`, y cómo comprobar que la
descarga llegó entera, están en [10 · Grabar el pendrive](10-flashing-usb.md).

## Los pasos

1. **Device**: tu pendrive. Fijate bien cuál es, porque se borra entero.
2. **Boot selection**: *Disk or ISO image*, después **SELECT** y elegí `rocola-i386-<versión>.iso`.
3. **START**.
4. Aparece *ISOHybrid image detected*. Elegí **«Escribir en modo Imagen DD» (Write in DD Image mode)**.
5. Confirmá el borrado y esperá a que termine.

## Por qué en modo DD

La imagen ya trae todo lo que hace falta para arrancar por BIOS y por UEFI x64, y el modo DD la copia byte a byte. En modo
ISO, Rufus arma su propia partición y le instala su propio gestor de arranque. Con una imagen hecha con GRUB, como esta,
el pendrive puede no arrancar.

Si Rufus no ofrece el modo DD, usá balenaEtcher, que siempre graba así.

## Qué hace cada opción

En modo DD quedan deshabilitadas o Rufus las ignora: no hay que tocar ninguna.

| Opción de Rufus | Qué hace |
|-----------------|----------|
| **Partition scheme: MBR / GPT** | la tabla de particiones que arma Rufus; con DD queda la de la imagen |
| **Target system: BIOS / UEFI** | para qué arranque prepara el pendrive; la imagen sirve para los dos |
| **Add fixes for old BIOSes** | suma una partición chica para BIOS que se niegan a arrancar de USB; la imagen trae su propio arranque |
| **Enable UEFI media validation** | agrega un programa que revisa los archivos en cada arranque |
| **File system / Cluster size** | el formato de la partición que crea Rufus |
| **Quick format** | si revisa o no los bloques dañados al formatear |

## Secure Boot

En una PC con UEFI hay que **desactivar Secure Boot** en su configuración antes de arrancar. Es una protección que solo
deja correr cargadores firmados, y el de la imagen, `EFI/BOOT/BOOTX64.EFI`, no lo está. Por BIOS no hace falta. UEFI de 32
bits queda afuera del proyecto (ver [ARCHITECTURE.md](../ARCHITECTURE.md)).

Siguiente: [14 · Audio](14-audio.md).
