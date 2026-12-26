"""What the owner chose, saved and read back; a file with nonsense never stops the jukebox."""

from __future__ import annotations

import pygame
import pytest

from rocola import input as rin
from rocola.settings import Controls, Settings


def test_defaults_are_a_home_with_music_that_does_not_end(tmp_path):
    s = Settings.load(tmp_path / "missing.conf")
    assert not s.venue and s.after_queue == "azar" and s.start_sound


def test_what_is_changed_is_read_back(tmp_path):
    conf = tmp_path / "settings.conf"
    s = Settings()
    s.set("name", "Club Social", conf)
    s.set("code", "0427", conf)
    s.cycle("use", path=conf)
    s.cycle("guests_skip", path=conf)
    s.cycle("songs_per_coin", path=conf)
    assert Settings.load(conf) == s
    assert s.venue and s.guests_skip and s.songs_per_coin == 2


@pytest.mark.parametrize(
    "line",
    ["USE=bar", "SONGS_PER_COIN=many", "CODE=12", "CODE=١٢٣٤x", "START_SOUND=maybe", "=", "x"],
)
def test_nonsense_is_ignored(tmp_path, line):
    conf = tmp_path / "settings.conf"
    conf.write_text(line + "\n", encoding="utf-8")
    assert Settings.load(conf) == Settings()


def test_controls_are_saved_by_name(tmp_path):
    pygame.init()
    conf = tmp_path / "controls.conf"
    c = Controls()
    c.learn(("button", 0, 9), rin.SELECT)
    c.learn(("axis", 0, 1, -1), rin.DOWN)
    c.learn(("hat", 0, 0, 1), rin.LEFT)
    c.learn(("key", pygame.K_LCTRL), rin.BACK)
    c.save(conf)
    assert Controls.load(conf) == c
    im = rin.InputManager()
    c.apply(im)
    assert im.buttonmap == {9: rin.SELECT}  # what was not taught does nothing
    assert im.keymap[pygame.K_LCTRL] == rin.BACK and im.keymap[pygame.K_UP] == rin.UP
    pygame.quit()


def test_controls_with_nonsense(tmp_path):
    conf = tmp_path / "controls.conf"
    conf.write_text("button x=select\naxis 1=up\nbutton 1=fly\nhat +=up\nbutton 2=back\n")
    assert Controls.load(conf).buttons == {2: rin.BACK}
