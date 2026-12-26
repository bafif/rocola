# Arquitectura de Rocola

*[English](ARCHITECTURE.en.md) · Español*

Este documento describe el diseño del sistema: cómo se construye la imagen, cómo arranca, cómo se
instala y cómo encajan los subsistemas. Para el detalle de cada parte, ver [`docs/`](docs/).

## 1. Objetivo y restricciones

Un **pendrive booteable** que convierte una PC de escritorio vieja en una **rocola** dedicada.

| Restricción | Decisión |
|-------------|----------|
| Hardware viejo (~2 GB RAM, 32-bit) | Debian **i386**, kernel `686-pae` (fallback `686` no-PAE) |
| Base del SO | **Imagen de contenedor `FROM i386/debian:bookworm`** (Podman; bookworm aún publica kernel/booteable i386; trixie lo discontinuó) |
| Arranque | **BIOS** (PCs 32 y 64-bit) **+ UEFI x64** (`grub-efi-amd64` carga kernel i386) |
| Monitores | **VGA 31 kHz + arcade/TV 15 kHz**, reconocidos solos; ante la duda, prueba y pregunta |
| Controles | Encoder USB **teclado y/o joystick**, autodetectado (SDL) |
| App | **UI propia SDL2** (Python + pygame-ce) sobre **MPD** |
| Instalación | **Live en el pendrive + instalación desde la misma pantalla** (nunca auto-formatea), o por la red |
| Música | **Desde otro pendrive**, **en el mismo pendrive** o **precargada**; instalada, en una partición persistente |
| Privilegios | La app no es root: pide por archivos en `/run` y polkit le deja arrancar unas pocas unidades |

## 2. Pipeline de build (contenedor → pendrive)

```
┌──────────────────────────────────────────────────────────────────────┐
│ os/Containerfile  (FROM i386/debian:bookworm)                          │
│   · paquetes mínimos (Xorg, MPD, SDL2/pygame, GRUB…)                   │
│   · rootfs-overlay/  (systemd units, autologin, mpd.conf, xorg, app)   │
└───────────────┬──────────────────────────────────────────────────────┘
                │  podman build  →  podman export
                ▼
        out/rootfs.tar
                │
                │  image/Containerfile.builder (mksquashfs + xorriso + grub-mkrescue)
                ▼  build-image.sh   (contenedor NORMAL, sin privilegios; entra y sale con podman cp)
        out/rocola-i386.img  (ISO híbrida / isohybrid)
          · El Torito BIOS (core GRUB i386-pc) + UEFI x64 (BOOTX64.EFI)
          · /live/{vmlinuz,initrd.img,filesystem.squashfs}  (live-boot, overlay en RAM)
                │  make flash  (dd / Etcher)
                ▼
        PENDRIVE booteable
```

Las dos decisiones que más pesan:
- **El SO es una imagen de contenedor.** Todo el userland, la configuración y la app están en `os/`.
  El kernel, `live-boot` y GRUB se instalan dentro de esa misma imagen para que el rootfs exportado
  alcance por sí solo.
- **El empaquetado a `.img`** (`mksquashfs` y `grub-mkrescue`) corre en un contenedor aparte, común y
  sin root: `grub-mkrescue` arma la ISO híbrida en espacio de usuario (xorriso y mtools), sin loop
  devices ni privilegios. El contenedor no monta el repo: el rootfs entra y la imagen sale con
  `podman cp`. Por eso el build anda en WSL2 y en el CI, y en el host no hace falta nada más que
  Podman. La instalación a disco (particionar, `grub-install`) la hace el instalador en el sistema ya
  arrancado, donde sí hay un `/dev/sdX` real.

Detalle: [docs/02-build-pipeline.md](docs/02-build-pipeline.md).

## 3. Arranque y modo "live"

```
Encendido + pendrive
   └─► GRUB (BIOS o UEFI x64)
         └─► kernel i386 + initrd (live-boot)
               └─► monta filesystem.squashfs con overlay en RAM/tmpfs  (no escribe el USB)
                     └─► systemd: rocola-display-setup (reconoce la pantalla)
                           └─► autologin de `rocola` en tty1 → startx → rocola-session
                                 └─► PipeWire + MPD (en la sesión)  +  app SDL2 fullscreen
```

- **Live-boot, squashfs y overlay**: el sistema corre en RAM, así que casi no escribe en el
  pendrive ni lo gasta, y se puede probar todo antes de instalar.
- **Arranque directo, sin escritorio**: solo `Xorg` y la app a pantalla completa, que es lo que
  aguanta bien una máquina i386 con 2 GB.

Detalle: [docs/03-boot-and-live.md](docs/03-boot-and-live.md).

## 4. Instalar en el disco

Se dispara a mano desde la rocola en vivo (Ajustes → «Instalar en disco») y se maneja con la palanca y un botón.

```
app (usuario rocola)                          root
  «Instalar en disco» ──► rocola-disk-probe ──► qué hay en cada disco
  se elige disco, actualizar o de cero, música
  mantener Elegir 5 s ──► install.conf ──► rocola-install --answers
        ▲                                         1. comprueba que el disco es el elegido
        └────────── avance (install.json) ◄────── 2. particiona (GPT): BIOSBOOT · ESP · ROOT · /music
                                                  3. clona el sistema en vivo con rsync
                                                  4. suma la música y los ajustes
                                                  5. GRUB para BIOS y UEFI x64, fstab
```

Las mismas respuestas pueden llegar por la red, del programa para Windows y Linux. El instalador nunca formatea un
disco sin que alguien lo haya elegido y confirmado. Actualizar conserva la música y los ajustes.

Detalle: [docs/04-installer.md](docs/04-installer.md) y [docs/15-programa-pc.md](docs/15-programa-pc.md).

## 5. Subsistema de video (VGA + 15 kHz)

Los dos tipos de monitor andan sin configurar nada:

- El kernel maneja la placa (KMS), así que se puede leer qué pantalla hay. Un monitor que se presenta usa sus modos.
- Algo en la salida VGA que no dice qué es casi siempre es un tubo de 15 kHz: se le da esa señal, calculada por
  switchres, con una **carta de ajuste**. Si nadie aprieta un botón en 15 segundos, vuelve la señal de un monitor.
- «Tipo de pantalla» permite elegirlo a mano, con la misma vuelta atrás.
- Si dos arranques del disco no llegan a la pantalla, el tercero va en modo seguro, sin tocar la placa.
- Los 15 kHz dependen de que la placa y el driver los acepten.

Detalle: [docs/05-display-crt-15khz.md](docs/05-display-crt-15khz.md).

## 6. Controles de arcade

- Los encoders USB típicos (iPAC/Xin-Mo/zero-delay) se presentan como **teclado** y/o **joystick**.
- La app usa **SDL2** para leer ambos y **autodetecta** el dispositivo presente.
- Mapeo de acciones (arriba/abajo, seleccionar, atrás, volumen, etc.) con defaults en
  `app/rocola/input.py`, ajustables con `[keys]` y `[buttons]` en `rocola.toml`.

Detalle: [docs/06-arcade-controls.md](docs/06-arcade-controls.md).

## 7. La aplicación (UI + audio)

```
┌────────────────────────────┐        IPC (socket MPD)        ┌─────────────┐
│  app/rocola  (SDL2)         │  ───────────────────────────► │   MPD       │
│   · render fullscreen       │  play/pause/next/seek/queue    │  (motor de  │
│   · navegación + branding   │  ◄───────────────────────────  │   audio)    │
│   · input teclado/joystick  │        estado / biblioteca     └─────┬───────┘
└────────────────────────────┘                                      │
                                                            /music (biblioteca)
```

- **MPD** gestiona biblioteca, cola y reproducción (liviano, ideal i386).
- **La UI** es un cliente MPD: muestra portadas/listas, "now playing", y manda comandos.
- Renderiza a la resolución nativa del monitor (320×240/640×480 en CRT, o mayor en VGA/moderno).
- Habla español o inglés: arranca en el del sistema (o el de la entrada «Rocola in English» de GRUB)
  y se cambia en Ajustes, «Idioma / Language», que lo guarda en `/etc/rocola/language.conf`.

Detalle: [docs/07-rocola-app.md](docs/07-rocola-app.md).

## 8. Datos y persistencia

| Partición | FS | Rol | Al actualizar |
|-----------|----|-----|--------------------|
| BIOSBOOT | sin formato | arranque por BIOS desde un disco GPT | se reescribe |
| ESP | FAT32 | arranque por UEFI | se reescribe |
| ROOT | ext4 | sistema (clon del SO) | se reescribe |
| MUSIC `/music` | ext4 | la música | **queda** |

Reinstalar o actualizar el SO no borra la música.

Detalle: [docs/08-music-management.md](docs/08-music-management.md).

## 9. Estructura del repositorio

```
os/         el SO: Containerfile (FROM i386/debian:bookworm) + archivos que se superponen a la raíz
image/      empaquetado: rootfs -> ISO híbrida booteable (squashfs + GRUB BIOS/UEFI)
app/        la UI de la rocola (Python + pygame/SDL2), cliente MPD, entrada, temas, tests
installer/  lo que copia el sistema al disco; lo manejan la app, la red o una consola
desktop/    el programa para Windows y Linux: hace el pendrive e instala por la red
samples/    la música de muestra, con el origen de cada grabación
display/    modelines de 15 kHz y la configuración de video VGA/CRT
docs/       un documento por subsistema
landing/    la página de bafif.github.io/rocola/ (estática, en español y en inglés)
```

Cada carpeta de nivel superior corresponde a un subsistema de esta arquitectura y tiene su documento en
[`docs/`](docs/).
