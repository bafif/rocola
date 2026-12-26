#!/usr/bin/env python3
"""boot-splash.py — what the screen shows while the PC starts: the marquee, and «Prendiendo…».

Drawn with the default theme itself, once per language, for Plymouth (os/rootfs-overlay/usr/
share/plymouth/themes/rocola). 512 pixels wide: it fits in 640x480.

Use: cd app && uv run python tools/boot-splash.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pygame

from rocola.config import ASSETS_DIR
from rocola.skin import Skin
from rocola.theme import Theme

OUT = ASSETS_DIR.parent.parent / "os/rootfs-overlay/usr/share/plymouth/themes/rocola"
SIZE = (512, 190)


def main() -> None:
    pygame.init()
    screen = pygame.display.set_mode(SIZE)
    skin = Skin(Theme.load(ASSETS_DIR / "themes/ambar", "lcd"))
    OUT.mkdir(parents=True, exist_ok=True)
    for lang, says in (("es", "Prendiendo…"), ("en", "Starting…")):
        screen.fill(skin.theme.color("background"))
        plate = pygame.Rect(16, 16, SIZE[0] - 32, 84)
        skin.marquee(screen, plate, "", "")
        at = (plate.centerx, plate.centery - skin.line_height(58, "marquee") // 2)
        skin.text(screen, "ROCOLA", at, 58, "ink", "marquee", align="center")
        skin.lamps(screen, pygame.Rect(40, 104, SIZE[0] - 80, 14), [True] * 13)
        skin.text(screen, says, (SIZE[0] // 2, 132), 30, "normal", "body", align="center")
        pygame.image.save(screen, str(OUT / f"{lang}.png"))
    print("background:", tuple(skin.theme.color("background")))
    pygame.quit()


if __name__ == "__main__":
    main()
