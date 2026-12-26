"""Holding a control: the stick that speeds up, Pause that skips, Menu that opens the owner's."""

from __future__ import annotations

import pygame
import pytest

from rocola import input as rin


def hold(g, action, seconds, step=0.01):
    """Everything `action` sends when it is held for `seconds` and let go."""
    out, now = list(g.press(action, 0.0)), 0.0
    while now < seconds:
        now += step
        out += g.poll(now)
    return out + g.release(action, now)


@pytest.fixture
def g():
    return rin.Gestures()


def test_a_tap_moves_once(g):
    assert hold(g, rin.DOWN, 0.2) == [rin.DOWN]


def test_the_stick_held_goes_faster_and_faster(g):
    first = len(hold(g, rin.DOWN, 1.0))
    later = len(hold(g, rin.DOWN, 3.0)) - len(hold(g, rin.DOWN, 2.0))
    assert first > 3 and later > first


def test_held_to_a_side_it_jumps(g):
    sent = hold(g, rin.RIGHT, 1.2)
    assert sent[0] == rin.RIGHT and set(sent[1:]) == {rin.JUMP_RIGHT}


def test_pause_pauses_with_a_tap_and_skips_when_held(g):
    assert hold(g, rin.PLAYPAUSE, 0.2) == [rin.PLAYPAUSE]
    assert hold(g, rin.PLAYPAUSE, 2.0) == [rin.NEXT]  # once, and nothing on letting go


def test_menu_opens_the_guests_with_a_tap_and_the_owners_when_held(g):
    assert hold(g, rin.MENU, 1.0) == [rin.MENU]
    assert hold(g, rin.MENU, 4.0) == [rin.OWNER]


def test_choosing_acts_at_once(g):
    assert g.press(rin.SELECT, 0.0) == [rin.SELECT]
    assert g.poll(10.0) == [] and g.release(rin.SELECT, 10.0) == []


@pytest.mark.parametrize(
    ("seconds", "action"),
    [(0.2, rin.SELECT), (1.0, rin.BACK), (3.0, rin.MENU), (6.0, rin.OWNER)],
)
def test_a_single_button_does_it_all(g, seconds, action):
    g.one_button = True
    assert hold(g, rin.SELECT, seconds) == [action]


def test_a_new_screen_does_not_get_the_rest_of_a_gesture(g):
    g.press(rin.DOWN, 0.0)
    g.press(rin.PLAYPAUSE, 0.0)
    g.reset()
    assert g.poll(9.0) == [] and g.release(rin.PLAYPAUSE, 9.0) == [] and not g.active


def ev(kind, **attrs):
    return pygame.event.Event(kind, attrs)


def test_letting_go_reports_what_it_did_when_pressed():
    im = rin.InputManager()
    down = im.changes(ev(pygame.JOYBUTTONDOWN, joy=0, button=2))
    im.buttonmap = {}  # taught again while it was held
    up = im.changes(ev(pygame.JOYBUTTONUP, joy=0, button=2))
    assert down == [(("button", 0, 2), rin.PLAYPAUSE, True)]
    assert up == [(("button", 0, 2), rin.PLAYPAUSE, False)]


def test_a_stick_thrown_across_lets_go_of_one_side_first():
    im = rin.InputManager()
    im.changes(ev(pygame.JOYAXISMOTION, joy=0, axis=0, value=-1.0))
    across = im.changes(ev(pygame.JOYAXISMOTION, joy=0, axis=0, value=1.0))
    assert [(a, p) for _c, a, p in across] == [(rin.LEFT, False), (rin.RIGHT, True)]


def test_a_stick_wired_the_other_way_round_can_be_taught():
    im = rin.InputManager(stick={("axis", 1, -1): rin.DOWN, ("axis", 1, 1): rin.UP})
    assert im.translate(ev(pygame.JOYAXISMOTION, joy=0, axis=1, value=-1.0)) == rin.DOWN


def test_the_legends_know_what_was_touched_last():
    im = rin.InputManager()
    assert im.device == "keyboard"
    im.translate(ev(pygame.JOYBUTTONDOWN, joy=0, button=0))
    assert im.device == "buttons"
    im.translate(ev(pygame.KEYDOWN, key=pygame.K_UP))
    assert im.device == "keyboard"
