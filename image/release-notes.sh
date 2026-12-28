#!/bin/bash
# release-notes.sh — the notes of a release: what every one of them says, and what changed.
#
#   image/release-notes.sh <previous-tag>
set -euo pipefail

PREVIOUS="${1:?usage: release-notes.sh <previous-tag>}"
cd "$(dirname "$0")/.."

cat <<'TEXT'
**Beta.** Sale sola con cada cambio, después de arrancar por BIOS y por UEFI e instalarse en una PC simulada. **Falta** probarla en una PC vieja de verdad, en un monitor de tubo y con una botonera, y probar el programa en Windows. Si la probás, [contá cómo te fue](https://github.com/bafif/rocola/issues).

- **Windows:** bajá `Rocola.exe`, que prepara el pendrive.
- **Otra herramienta:** bajá `rocola-i386.iso`. Las sumas están en `SHA256SUMS.txt`.
- **Si ya tenés una rocola instalada:** grabá el pendrive de nuevo y elegí «Actualizar esta rocola». Quedan la música y los ajustes.

---

**Beta.** It comes out by itself with every change, after booting via BIOS and UEFI and installing itself on a simulated PC. **Not yet tested** on a real old PC, a CRT or an arcade panel, nor the program on Windows. If you try it, [tell us how it went](https://github.com/bafif/rocola/issues).

- **Windows:** download `Rocola.exe`, which prepares the USB stick.
- **Another tool:** download `rocola-i386.iso`. The checksums are in `SHA256SUMS.txt`.
- **If you already have a jukebox installed:** write the stick again and choose "Update this jukebox". The music and the settings stay.

## Cambios · Changes

TEXT
git log --no-merges --format='- %s (%h)' "$PREVIOUS..HEAD" -- \
    app os installer display samples desktop image ':!*/tests' ':!*.md'
printf '\n[%s...](https://github.com/bafif/rocola/compare/%s...%s)\n' "$PREVIOUS" "$PREVIOUS" "$(git rev-parse HEAD)"
