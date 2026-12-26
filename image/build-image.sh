#!/bin/bash
# build-image.sh — arma la imagen booteable de la rocola desde el rootfs exportado.
#
#   build-image.sh <rootfs.tar> <salida.img>
#
# Produce una imagen HÍBRIDA (ISO El Torito + isohybrid) booteable por:
#   - BIOS  (core GRUB i386-pc embebido)
#   - UEFI x64 (imagen EFI El Torito + /EFI/BOOT/BOOTX64.EFI)
# Se graba con `dd` a un pendrive y bootea en ambos firmwares.
#
# Usa grub-mkrescue (xorriso + mtools): todo en espacio de usuario, sin loop
# devices ni mount. Así funciona en WSL2, contenedores y CI donde losetup falla.
#
# El sistema arranca "live" (live-boot) montando /live/filesystem.squashfs con
# overlay en RAM. La instalación a disco la hace el instalador en el sistema ya
# booteado (ahí sí hay /dev/sdX real), no este script.
set -euo pipefail

ROOTFS_TAR="${1:?uso: build-image.sh <rootfs.tar> <salida.img>}"
OUT_IMG="${2:?uso: build-image.sh <rootfs.tar> <salida.img>}"

log() { echo -e "\033[36m[build-image]\033[0m $*"; }

WORK="$(mktemp -d)"
ROOTDIR="$WORK/root"
STAGE="$WORK/stage"
mkdir -p "$ROOTDIR" "$STAGE/live" "$STAGE/boot/grub"
trap 'rm -rf "$WORK"' EXIT

# --- 1) Extraer rootfs --------------------------------------------------------
log "Extrayendo rootfs…"
tar -C "$ROOTDIR" -xf "$ROOTFS_TAR"

# --- 2) Kernel + initrd para el arranque LIVE ---------------------------------
log "Tomando kernel + initrd…"
# Dos kernels: 686-pae (el de siempre) y 686 sin PAE, de respaldo para CPUs que no lo
# tienen. Se eligen por sabor, no por orden alfabético.
newest() { ls -1 "$ROOTDIR"/boot/vmlinuz-*"$1" 2>/dev/null | sort -V | tail -1 || true; }
KIMG="$(newest -686-pae)"
KIMG_NOPAE="$(newest -686)"
[ -n "$KIMG" ] && [ -n "$KIMG_NOPAE" ] || { echo "ERROR: faltan los kernels 686-pae y 686 en el rootfs"; exit 1; }
for k in "$KIMG" "$KIMG_NOPAE"; do
    [ -f "$ROOTDIR/boot/initrd.img-${k##*/vmlinuz-}" ] || { echo "ERROR: falta el initrd de $k"; exit 1; }
done
cp "$KIMG" "$STAGE/live/vmlinuz"
cp "$ROOTDIR/boot/initrd.img-${KIMG##*/vmlinuz-}" "$STAGE/live/initrd.img"
cp "$KIMG_NOPAE" "$STAGE/live/vmlinuz-nopae"
cp "$ROOTDIR/boot/initrd.img-${KIMG_NOPAE##*/vmlinuz-}" "$STAGE/live/initrd-nopae.img"

# --- 3) squashfs del rootfs ---------------------------------------------------
# No excluir /boot: el instalador clona desde la raíz viva (este squashfs) al
# disco destino, así que el kernel+initrd deben estar dentro del squashfs para
# que el sistema instalado tenga con qué arrancar. (En /live van aparte sólo
# para el arranque live del pendrive.)
log "Creando filesystem.squashfs (puede tardar)…"
mksquashfs "$ROOTDIR" "$STAGE/live/filesystem.squashfs" \
    -comp xz -noappend

# --- 4) grub.cfg del medio LIVE -----------------------------------------------
log "Escribiendo grub.cfg…"
cat > "$STAGE/boot/grub/grub.cfg" <<'EOF'
set timeout=5
set default=0
set menu_color_normal=light-gray/black
set menu_color_highlight=black/light-gray
# Solo los drivers de video del FIRMWARE (GOP/UGA en UEFI, VBE/VGA en BIOS): son los que
# dejan un framebuffer que el kernel hereda con 'gfxpayload=keep' (efifb/vesafb), que es
# lo que usa Xorg/fbdev en la entrada por defecto. 'all_video' sumaba los drivers
# 'bochs' y 'cirrus' de GRUB, que toman la placa de video emulada de QEMU y dejaban un
# framebuffer de 24 bpp, por BIOS y por UEFI, con el que X no arranca (ver abajo).
if [ "${grub_platform}" = "efi" ]; then
    insmod efi_gop
    insmod efi_uga
else
    insmod vbe
    insmod vga
fi
insmod gfxterm

# BIOS: GRUB arranca en modo TEXTO, y 'gfxpayload=keep' le pasaba ese modo texto al
# kernel: sin framebuffer (vesafb/simplefb) no hay /dev/fb0 y Xorg con fbdev muere con
# "no screens found" (visto en QEMU por BIOS). Pasamos GRUB a un modo gráfico VBE para
# que el kernel herede un framebuffer lineal. En UEFI el framebuffer (GOP/efifb) ya
# existe siempre, así que no se toca.
# La profundidad importa: el framebuffer del firmware no puede cambiar de modo, y Xorg
# 21 con fbdev no soporta 24 bpp ("Specified fbbpp (24) is not a permitted value").
# Muchas BIOS VBE ofrecen modos de 24 bpp, así que no dejamos que 'auto' elija: pedimos
# 32 bpp y, si la placa no los tiene, 16 bpp (rocola-display-setup le dice a Xorg qué
# profundidad usar). 800x600 primero: lo soporta cualquier monitor SVGA, CRT incluido;
# VBE no consulta al monitor, así que no conviene arrancar más alto.
if [ "${grub_platform}" = "pc" ]; then
    if loadfont unicode; then
        set gfxmode=800x600x32,1024x768x32,640x480x32,800x600x16,1024x768x16,640x480x16,auto
        terminal_output gfxterm
    fi
fi

# Los nombres van en los dos idiomas o en términos que valen para los dos: este menú aparece
# antes de que la rocola sepa en qué idioma hablar.
#
# La entrada de siempre maneja la placa de video con el kernel (KMS): así la rocola ve qué
# pantalla hay enchufada y puede dar 15 kHz. amdgpu queda afuera porque en i386 cuelga varias
# placas; esas PCs, como las que el kernel no conoce, siguen con el framebuffer que dejó el
# firmware. loglevel=3 calla los mensajes de la consola.
set rocola_video="modprobe.blacklist=amdgpu"
set rocola_quiet="quiet loglevel=3 splash vt.global_cursor_default=0"
menuentry "Rocola" {
    set gfxpayload=keep
    linux  /live/vmlinuz boot=live components $rocola_quiet $rocola_video
    initrd /live/initrd.img
}
menuentry "Rocola in English" {
    # En el pendrive no se guarda nada entre arranques, así que el idioma se elige acá.
    set gfxpayload=keep
    linux  /live/vmlinuz boot=live components $rocola_quiet $rocola_video rocola.lang=en
    initrd /live/initrd.img
}
menuentry "Si la pantalla queda negra · If the screen stays black" {
    # Modo seguro: sin tocar la placa de video (nomodeset), sobre el framebuffer del firmware.
    # Anda en casi cualquier PC, pero no puede dar 15 kHz.
    set gfxpayload=keep
    linux  /live/vmlinuz boot=live components $rocola_quiet nomodeset
    initrd /live/initrd.img
}
submenu "Opciones para técnicos · For technicians  >" {
    menuentry "Consola de recuperación · Recovery console" {
        # Una consola de texto sin la interfaz (rocola.noui), para ver los logs.
        set gfxpayload=keep
        linux  /live/vmlinuz boot=live components nomodeset rocola.noui
        initrd /live/initrd.img
    }
    menuentry "PC muy vieja: procesador sin PAE · Very old PC: CPU without PAE" {
        # Algunos Pentium M, VIA C3 y AMD Geode: con el kernel de siempre se cuelgan apenas
        # arranca.
        set gfxpayload=keep
        linux  /live/vmlinuz-nopae boot=live components quiet loglevel=3 nomodeset
        initrd /live/initrd-nopae.img
    }
    menuentry "Volver · Back" {
        configfile /boot/grub/grub.cfg
    }
}
EOF

# --- 5) Ensamblar imagen híbrida BIOS+UEFI con grub-mkrescue ------------------
# El volid se pasa a xorriso/mkisofs después de '--' y con sintaxis mkisofs
# (-volid VALUE, separado por espacio; '--volid=' no es válido).
log "Generando imagen híbrida (grub-mkrescue)…"
grub-mkrescue --output="$OUT_IMG" "$STAGE" -- -volid ROCOLA

[ -s "$OUT_IMG" ] || { echo "ERROR: no se generó $OUT_IMG"; exit 1; }
log "Imagen lista: $OUT_IMG ($(du -h "$OUT_IMG" | cut -f1))"
log "Grabar con:  dd if=$OUT_IMG of=/dev/sdX bs=4M status=progress conv=fsync"
