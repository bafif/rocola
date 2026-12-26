"""Choosing the theme from the menu: it changes at once and is saved for the next start."""

from __future__ import annotations

import pygame
import pytest

from rocola import app as rapp
from rocola import config, panels, ui
from rocola import input as actions
from rocola.config import Config
from rocola.skin import Skin
from rocola.theme import Theme


@pytest.fixture
def conf(monkeypatch, tmp_path):
    path = tmp_path / "theme.conf"
    path.write_text("# a comment\nTHEME=\n", encoding="utf-8")
    monkeypatch.setattr(config, "THEME_CONF", path)
    monkeypatch.setattr(config, "USER_CONFIG", tmp_path / "rocola.toml")
    monkeypatch.delenv("ROCOLA_THEME", raising=False)
    return path


def test_the_menu_goes_through_the_themes_by_era_and_saves_each(conf):
    pygame.init()
    screen = pygame.display.set_mode((640, 480))
    app = rapp.RocolaApp()
    app.theme = Theme.load(app.config.theme_dir)
    app.skin = Skin(app.theme)
    playing, menu = ui.NowPlayingScene(app), panels.OwnerScene(app)
    app.scenes = {"nowplaying": playing, "owner": menu}
    menu.on_enter()
    menu.index = [key for key, *_ in menu.items].index("theme")
    seen = []
    for _ in range(4):
        playing._record = object()
        app.dirty = False
        menu.handle(actions.SELECT)
        menu.draw(screen)
        assert app.dirty and playing._record is None and app.skin.theme is app.theme
        assert Config.load().theme == app.config.theme  # the next start
        seen.append(app.theme.name)
    pygame.quit()
    assert seen == ["Cromo", "Neón", "Display", "Ámbar"]
    assert conf.read_text(encoding="utf-8") == "# a comment\nTHEME=ambar\n"


def test_the_menu_wins_over_the_settings_file_and_the_environment_over_both(conf, monkeypatch):
    config.USER_CONFIG.write_text('theme = "cromo"\n', encoding="utf-8")
    assert Config.load().theme == "cromo"
    conf.write_text("THEME=neon\n", encoding="utf-8")
    assert Config.load().theme == "neon"
    monkeypatch.setenv("ROCOLA_THEME", "display")
    assert Config.load().theme == "display"


@pytest.mark.parametrize("line", ["THEME=", "THEME=gone", "THEME=../..", "other"])
def test_a_theme_that_is_not_there_is_ignored(conf, line):
    conf.write_text(line + "\n", encoding="utf-8")
    assert Config.load().theme == "ambar"
