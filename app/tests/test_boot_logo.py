"""The boot sign stays on the screen while the theme loads."""

from pathlib import Path

import pygame
import pytest

from rocola import config, i18n
from rocola.app import RocolaApp

LOGOS = Path(__file__).parents[2] / "os/rootfs-overlay/usr/share/plymouth/themes/rocola"


@pytest.fixture
def app():
    pygame.init()
    app = RocolaApp()
    app.screen = pygame.display.set_mode((640, 480))
    app.screen.fill((1, 2, 3))
    return app


@pytest.mark.parametrize("lang", ["es", "en"])
def test_the_boot_sign_is_drawn_as_plymouth_does(app, monkeypatch, lang):
    monkeypatch.setattr(config, "BOOT_LOGO", LOGOS)
    monkeypatch.setattr(i18n, "language", lambda: lang)
    app._draw_boot_logo()
    logo = pygame.image.load(str(LOGOS / f"{lang}.png"))
    corner = ((640 - logo.get_width()) // 2, (480 - logo.get_height()) // 2)
    assert app.screen.get_at((0, 0))[:3] == config.BOOT_LOGO_BG
    middle = (logo.get_width() // 2, logo.get_height() // 3)
    there = (corner[0] + middle[0], corner[1] + middle[1])
    assert app.screen.get_at(there)[:3] == logo.get_at(middle)[:3]


def test_without_the_sign_nothing_is_drawn(app, monkeypatch, tmp_path):
    monkeypatch.setattr(config, "BOOT_LOGO", tmp_path)
    app._draw_boot_logo()
    assert app.screen.get_at((0, 0))[:3] == (1, 2, 3)
