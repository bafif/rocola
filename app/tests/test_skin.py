from __future__ import annotations

import ast
from pathlib import Path

import pygame
import pytest

from rocola import panels, ui
from rocola import skin as rskin
from rocola.skin import Record, Skin, progress, ring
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
    surface = pygame.display.set_mode((320, 240))
    yield surface
    pygame.quit()


def make_skin(tmp_path, extra: str = "") -> Skin:
    (tmp_path / "theme.toml").write_text(COLORS + extra, encoding="utf-8")
    return Skin(Theme.load(tmp_path))


def rgb(surface, pos):
    return tuple(surface.get_at(pos))[:3]


def test_backdrop_is_drawn_once_per_size(screen, tmp_path):
    skin = make_skin(tmp_path)
    skin.backdrop(screen)
    assert rgb(screen, (5, 5)) == (0x10, 0x20, 0x30)
    layer = skin._layers[("backdrop", (320, 240))]
    skin.backdrop(screen)
    assert skin._layers[("backdrop", (320, 240))] is layer
    assert layer.get_bitsize() == screen.get_bitsize()  # already in the screen's format


def test_backdrop_uses_the_cabinet_piece(screen, tmp_path):
    img = pygame.Surface((8, 8))
    img.fill((1, 200, 3))
    pygame.image.save(img, str(tmp_path / "cabinet.png"))
    skin = make_skin(tmp_path, '[pieces]\ncabinet = "cabinet.png"\n')
    skin.backdrop(screen)
    assert rgb(screen, (100, 100)) == (1, 200, 3)


def test_marquee_without_a_piece_is_card_paper(screen, tmp_path):
    skin = make_skin(tmp_path)
    rect = skin.marquee(screen, pygame.Rect(0, 0, 320, 40), "ROCOLA", "MENÚ")
    assert rect == pygame.Rect(0, 0, 320, 40)
    assert rgb(screen, (160, 2)) == (0xF0, 0xE0, 0xC0)
    assert rgb(screen, (160, 39)) == (0x80, 0x00, 0x00)  # the accent rule underneath


def test_text_is_cached_and_aligned(screen, tmp_path):
    skin = make_skin(tmp_path)
    first = skin.render("Hola", 20, "alert")
    assert skin.render("Hola", 20, "alert") is first
    right = skin.text(screen, "Hola", (300, 10), 20, "alert", align="right")
    assert right.right == 300
    center = skin.text(screen, "Hola", (160, 50), 20, align="center")
    assert abs(center.centerx - 160) <= 1


def test_text_is_cut_to_the_width(screen, tmp_path):
    skin = make_skin(tmp_path)
    long = "Una canción con un título larguísimo que no entra en la pantalla"
    assert skin.render(long, 18, max_width=100).get_width() <= 100


def test_card_with_a_cursor(screen, tmp_path):
    skin = make_skin(tmp_path)
    screen.fill((0, 0, 0))
    rect = pygame.Rect(20, 20, 140, 40)
    skin.card(screen, rect, "A1", "Signos", "Soda Stereo", selected=True)
    assert rgb(screen, (rect.right - 3, rect.top + 3)) == (0xF0, 0xE0, 0xC0)  # paper
    assert rgb(screen, (rect.left - 1, rect.centery)) == (0xFF, 0xC0, 0x00)  # the cursor
    assert len(skin._cards) == 1
    skin.card(screen, rect, "A1", "Signos", "Soda Stereo")
    assert len(skin._cards) == 1  # the same card is not drawn again


def test_lamps(screen, tmp_path):
    skin = make_skin(tmp_path)
    screen.fill((0, 0, 0))
    skin.lamps(screen, pygame.Rect(0, 100, 100, 20), [True, False])
    assert rgb(screen, (25, 110)) == (0xFF, 0xC0, 0x00)
    assert rgb(screen, (75, 110)) != (0xFF, 0xC0, 0x00)


def test_ring_and_progress():
    assert ring(6, 4, 3) == [True, False, False, False, True, True]
    assert progress(4, 0.5) == [True, True, False, False]
    assert progress(4, 2.0) == [True] * 4
    assert progress(4, -1) == [False] * 4


def test_record_turns_by_the_clock(screen, tmp_path):
    skin = make_skin(tmp_path)
    cover = pygame.Surface((50, 50))
    cover.fill((0, 0, 255))
    record = skin.record(120, cover)
    assert isinstance(record, Record)
    assert len(record.frames) == Record.FRAMES
    assert record.index(0) == 0
    assert record.index(1 / 30) == 1  # 45 rpm at 30 frames a second: one frame, 9°
    assert record.index(60 / 45) == 0  # a whole turn
    rect = record.draw(screen, (160, 120), record.index(0.5))
    assert rect.size == (120, 120)
    r, g, b = rgb(screen, (160 + 10, 120))  # the cover, as the label (under the shine)
    assert r < 30 and g < 30 and b > 220
    assert record.shine.get_at((119, 30)).a == 0  # the shine stays on the vinyl


def test_scenes_never_name_a_color():
    """The scenes say what goes on screen; only the skin and the theme know how it looks."""
    bad = []
    for module in (ui, panels):
        path = Path(module.__file__)
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Attribute) and node.attr in ("color", "theme", "fill", "font"):
                bad.append(f"{path.name}:{node.lineno} .{node.attr}")
    assert not bad


def test_tones_name_real_roles():
    from rocola.theme import ROLES

    assert set(rskin.TONES.values()) <= set(ROLES)


def test_the_stripe_never_crosses_the_code_also_over_a_piece(screen, tmp_path):
    paper = pygame.Surface((20, 20))
    paper.fill((0xF0, 0xE0, 0xC0))
    pygame.image.save(paper, str(tmp_path / "strip.png"))
    skin = make_skin(tmp_path, '[pieces]\nstrip = { file = "strip.png", slice = [2, 2, 2, 2] }\n')
    screen.fill((0, 0, 0))
    rect = pygame.Rect(0, 0, 200, 40)
    skin.card(screen, rect, "A1", "Signos", "Soda Stereo")
    assert rgb(screen, (2, 20)) == (0xF0, 0xE0, 0xC0)  # left of the code: paper, no stripe
    assert rgb(screen, (190, 20)) == (0x80, 0x00, 0x00)  # the stripe, after the text starts


def test_a_flat_glow_draws_plain_lamps_over_their_pieces(screen, tmp_path):
    bulb = pygame.Surface((8, 8))
    bulb.fill((1, 200, 3))
    pygame.image.save(bulb, str(tmp_path / "on.png"))
    pieces = '[pieces]\nlamp_on = "on.png"\n'
    lamp = pygame.Rect(0, 100, 40, 20)
    skin = make_skin(tmp_path, pieces)
    skin.lamps(screen, lamp, [True])
    assert rgb(screen, lamp.center) == (1, 200, 3)  # the piece
    skin = make_skin(tmp_path, pieces + '[effects]\nglow = "plano"\n')
    skin.lamps(screen, lamp, [True])
    assert rgb(screen, lamp.center) == (0xFF, 0xC0, 0x00)  # a flat lamp in the glow color


def test_a_song_without_artist_is_not_crossed_out(screen, tmp_path):
    """The title sits above the stripe, never under it, also when there is no second line."""
    skin = make_skin(tmp_path)
    for size in ((340, 80), (130, 46)):
        w, h = size
        with_title = skin._card(size, "A1", "Signos", "", "strip")
        empty = skin._card(size, "A1", "", "", "strip")
        rows = [
            y
            for y in range(h)
            if any(with_title.get_at((x, y)) != empty.get_at((x, y)) for x in range(w))
        ]
        band = max(2, h // 10)
        assert rows and max(rows) < h // 2 - band // 2
