"""What a theme can ask of the engine beyond colors, fonts and pieces: pixel art, scanlines,
the tab of a code, square keys and a neon sign."""

from __future__ import annotations

import pygame
import pytest

from rocola.config import ASSETS_DIR, DISPLAYS
from rocola.skin import Skin
from rocola.theme import Theme

COLORS = """
[colors]
background = "#102030"
surface = "#f0e0c0"
text = "#200000"
on_dark = "#ffffff"
accent = "#800000"
glow = "#ffc000"
"""


@pytest.fixture
def screen():
    pygame.init()
    surface = pygame.display.set_mode((640, 480))
    yield surface
    pygame.quit()


def make_skin(tmp_path, extra: str = "", top: str = "") -> Skin:
    (tmp_path / "theme.toml").write_text(top + COLORS + extra, encoding="utf-8")
    return Skin(Theme.load(tmp_path))


def rgb(surface, pos):
    return tuple(surface.get_at(pos))[:3]


def two_colors(path):
    img = pygame.Surface((4, 4))
    img.fill((200, 0, 0))
    img.fill((0, 0, 200), (2, 0, 2, 4))
    pygame.image.save(img, str(path))


def test_pixel_art_is_enlarged_by_whole_numbers_and_never_smoothed(screen, tmp_path):
    two_colors(tmp_path / "p.png")
    pieces = '[pieces]\nstrip = { file = "p.png", slice = [1, 1, 1, 1] }\n'
    piece = make_skin(tmp_path, pieces, "pixel = true\n").theme.piece("strip")
    assert piece.image.get_size() == (8, 8)  # 480 lines: twice the 240-line grid
    assert piece.slice == (2, 2, 2, 2)
    out = piece.render(37, 21)
    seen = {rgb(out, (x, y)) for x in range(37) for y in range(21)}
    assert seen == {(200, 0, 0), (0, 0, 200)}


def test_without_pixel_a_piece_keeps_its_size(screen, tmp_path):
    two_colors(tmp_path / "p.png")
    piece = make_skin(tmp_path, '[pieces]\nstrip = "p.png"\n').theme.piece("strip")
    assert piece.image.get_size() == (4, 4)


def test_scanlines_darken_every_other_line_of_240(screen, tmp_path):
    skin = make_skin(tmp_path, "[effects]\nscanlines = 0.5\n")
    screen.fill((200, 200, 200))
    skin.scanlines(screen)
    assert rgb(screen, (5, 0)) == (200, 200, 200)
    assert rgb(screen, (5, 1))[0] < 120


def test_scanlines_only_over_what_was_drawn(screen, tmp_path):
    skin = make_skin(tmp_path, "[effects]\nscanlines = 0.5\n")
    screen.fill((200, 200, 200))
    skin.scanlines(screen, [pygame.Rect(100, 101, 20, 20)])
    assert rgb(screen, (5, 1)) == rgb(screen, (105, 100)) == (200, 200, 200)
    assert rgb(screen, (105, 101))[0] < 120


@pytest.mark.parametrize("value", ['"x"', "true", "-1", "0"])
def test_a_wrong_scanlines_value_draws_none(screen, tmp_path, value):
    skin = make_skin(tmp_path, f"[effects]\nscanlines = {value}\n")
    screen.fill((200, 200, 200))
    skin.scanlines(screen)
    assert rgb(screen, (5, 1)) == (200, 200, 200)


def test_the_tab_goes_behind_the_code_and_not_the_title(screen, tmp_path):
    img = pygame.Surface((8, 8))
    img.fill((1, 200, 3))
    pygame.image.save(img, str(tmp_path / "tab.png"))
    skin = make_skin(tmp_path, '[pieces]\ntab = "tab.png"\n')
    skin.card(screen, pygame.Rect(0, 0, 260, 70), "A1", "Title", "Artist", kind="index")
    assert rgb(screen, (2, 35)) == (1, 200, 3)
    assert rgb(screen, (240, 60)) == (0xF0, 0xE0, 0xC0)


def test_square_keys_reach_the_corners(screen, tmp_path):
    item = [("button", "3", "Menu")]
    rect = pygame.Rect(0, 0, 200, 22)
    make_skin(tmp_path).legend(screen, rect, item)
    round_corner = rgb(screen, (0, 1))
    make_skin(tmp_path, '[effects]\nkeys = "cuadradas"\n').legend(screen, rect, item)
    assert rgb(screen, (0, 1)) != round_corner


def test_a_neon_sign_throws_light_around_its_title(screen, tmp_path):
    rect = pygame.Rect(0, 0, 600, 60)
    make_skin(tmp_path).marquee(screen, rect, "ROCOLA")
    plain = pygame.image.tobytes(screen, "RGB")
    make_skin(tmp_path, '[effects]\nsign = "neon"\n').marquee(screen, rect, "ROCOLA")
    assert pygame.image.tobytes(screen, "RGB") != plain


def test_ignition_ends_lit(screen, tmp_path):
    steady = make_skin(tmp_path)
    assert [steady.ignition(f) for f in (0.0, 0.5, 1.0)] == [0.0, 0.5, 1.0]
    flicker = make_skin(tmp_path, '[effects]\nignite = "parpadeo"\n')
    levels = [flicker.ignition(i / 20) for i in range(21)]
    assert all(0 <= level <= 1 for level in levels) and levels[-1] == 1.0
    assert any(b < a for a, b in zip(levels, levels[1:], strict=False))  # it goes out on the way


def test_the_title_font_falls_back_to_the_marquee(screen, tmp_path):
    fonts = '[fonts]\nmarquee = "fonts/Limelight-Regular.ttf"\n'
    theme = make_skin(tmp_path, fonts).theme
    assert theme.font("title", 40).size("Rocola") == theme.font("marquee", 40).size("Rocola")


@pytest.mark.parametrize("display", DISPLAYS)
@pytest.mark.parametrize("name", ["ambar", "cromo", "neon", "display"])
def test_every_theme_has_its_own_artwork(name, display):
    theme = Theme.load(ASSETS_DIR / "themes" / name, display)
    assert {"cabinet", "marquee", "strip", "index", "lamp_on", "lamp_off"} <= set(theme._pieces)
