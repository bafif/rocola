"""The menus and the screens behind them, driven with real key and button events."""

from __future__ import annotations

import pygame
import pytest

from rocola import app as rapp
from rocola import config, jukebox, panels, settings
from rocola import input as rin
from rocola.skin import Skin
from rocola.theme import Theme

SONGS = [
    {"file": f"{a}/{i}.mp3", "Artist": a, "Album": "Uno", "Title": f"{a} {i}"}
    for a in ("Queen", "Soda")
    for i in range(3)
]


class Clock:
    now = 100.0

    def monotonic(self):
        return self.now

    time = perf_counter = monotonic


class MPD:
    connected = True

    def __init__(self):
        self.volume, self.sent, self.taken = 50, [], []

    def all_files(self):
        return SONGS

    def status(self):
        return {"state": "play", "song": "0", "nextsong": "1", "volume": str(self.volume)}

    def queue(self):
        return [dict(s, Id=str(i), duration="60") for i, s in enumerate(SONGS[:3])]

    def play_uris(self, uris):
        self.sent += uris
        return len(uris)

    def change_volume(self, delta):
        self.volume += delta
        return self.volume

    def remove_id(self, song_id):
        self.taken.append(song_id)

    def __getattr__(self, name):
        return lambda *a: self.sent.append(name)


@pytest.fixture
def app(monkeypatch, tmp_path):
    clock = Clock()
    monkeypatch.setattr(rapp, "time", clock)
    monkeypatch.setattr(panels, "time", clock)
    monkeypatch.setattr(config, "USER_CONFIG", tmp_path / "missing.toml")
    monkeypatch.setattr(config, "THEME_CONF", tmp_path / "theme.conf")
    for name in ("SETTINGS_CONF", "CONTROLS_CONF"):
        monkeypatch.setattr(settings, name, tmp_path / name.lower())
    monkeypatch.setattr(jukebox, "COINS_CONF", tmp_path / "coins")
    monkeypatch.setattr(panels.sysinfo, "is_live", lambda: False)
    pygame.init()
    a = rapp.RocolaApp()
    a.clock_ = clock
    a.screen = pygame.display.set_mode((640, 480))
    a.theme = Theme.load(a.config.theme_dir)
    a.skin = Skin(a.theme)
    a.mpd = MPD()
    a.state["status"] = a.mpd.status()
    a.scenes = a.build_scenes()
    a.set_scene("library")
    yield a
    pygame.quit()


def hold(app, down, up, seconds):
    app._handle_input(down, app.clock_.now)
    end = app.clock_.now + seconds
    while app.clock_.now < end:
        app.clock_.now += 0.05
        app._check_held(app.clock_.now)
        app._draw()
    app._handle_input(up, app.clock_.now)


def button(app, number, seconds=0.1):
    args = {"joy": 0, "button": number}
    hold(
        app,
        pygame.event.Event(pygame.JOYBUTTONDOWN, args),
        pygame.event.Event(pygame.JOYBUTTONUP, args),
        seconds,
    )


def stick(app, x=0, y=0, seconds=0.1):
    axis, value = (0, x) if x else (1, y)
    hold(
        app,
        pygame.event.Event(pygame.JOYAXISMOTION, joy=0, axis=axis, value=float(value)),
        pygame.event.Event(pygame.JOYAXISMOTION, joy=0, axis=axis, value=0.0),
        seconds,
    )


def key(app, code, char="", seconds=0.1):
    hold(
        app,
        pygame.event.Event(pygame.KEYDOWN, key=code, unicode=char),
        pygame.event.Event(pygame.KEYUP, key=code),
        seconds,
    )


def go(app, name):
    """Move to a row of a list and choose it."""
    scene = app.scene
    keys = [k for k, *_ in scene.items]
    for _ in range((keys.index(name) - scene.index) % len(keys)):
        stick(app, y=1)
    button(app, 0)


SELECT, BACK, PAUSE, MENU = 0, 1, 2, 3


def test_choosing_a_song_says_so_and_stays_in_the_library(app):
    stick(app, y=1)
    button(app, SELECT)  # Queen, which opens its only album
    stick(app, y=1)
    button(app, SELECT)
    assert app.mpd.sent == [] and app.overlay is not None  # Queen 1 is already waiting
    app.scenes["library"].view.index = 0
    app.mpd.queue = lambda: []
    button(app, SELECT)  # "Reproducir todo"
    assert app.mpd.sent == ["Queen/0.mp3", "Queen/1.mp3", "Queen/2.mp3"]
    assert app.scene_name() == "library"


def test_a_tap_on_menu_is_for_guests_and_holding_it_for_the_owner(app):
    button(app, MENU)
    assert app.scene_name() == "menu"
    assert [k for k, *_ in app.scene.items] == ["queue", "search", "volume", "back"]
    button(app, BACK)
    button(app, MENU, 3.2)
    assert app.scene_name() == "owner"
    go(app, "info")
    assert app.scene_name() == "info"
    button(app, BACK)
    assert app.scene_name() == "owner" and app.scene.current() == "info"


def test_on_the_usb_stick_the_guests_menu_leads_to_the_settings(app, monkeypatch):
    monkeypatch.setattr(panels.sysinfo, "is_live", lambda: True)
    button(app, MENU)
    go(app, "owner")
    assert app.scene_name() == "owner"
    assert "install" in [k for k, *_ in app.scene.items]


def test_the_code_guards_the_settings(app):
    app.settings.set("code", "0012")
    button(app, MENU, 3.2)
    assert app.scene_name() == "code"
    for _ in range(4):
        stick(app, x=1)  # 0000
    assert app.scene_name() == "code" and app.scene.message
    for char in "0012":
        key(app, ord(char), char)
    assert app.scene_name() == "owner"
    app.set_scene("library")
    app.input._down = {("button", 0, 8): None, ("button", 0, 9): None}
    app._watch_combo(app.clock_.now)
    app._check_held(app.clock_.now + 6)  # two buttons held must not go around it
    assert app.scene_name() == "code"


def test_after_three_wrong_codes_it_makes_you_wait(app):
    app.settings.set("code", "9999")
    app.open_owner()
    for char in "0000" * 3 + "9999":
        key(app, ord(char), char)
    assert app.scene_name() == "code"
    app.clock_.now += 31
    for char in "9999":
        key(app, ord(char), char)
    assert app.scene_name() == "owner"


def test_the_volume_works_and_shows_on_every_screen(app):
    for name in ("library", "nowplaying", "menu", "owner", "queue", "music", "use"):
        app.set_scene(name)
        app.overlay, before = None, app.mpd.volume
        button(app, 7)
        assert app.mpd.volume == before + 5 and app.overlay is not None, name
    app.clock_.now += 5
    app._check_held(app.clock_.now)
    assert app.overlay is None


def test_guests_of_a_venue_do_not_skip(app):
    app.settings.use = "local"
    button(app, PAUSE, 1.0)
    assert "next" not in app.mpd.sent
    app.settings.guests_skip = True
    button(app, PAUSE, 1.0)
    assert app.mpd.sent == ["next"]


def test_a_coin_buys_a_song(app):
    app.settings.use = "local"
    app.mpd.queue = lambda: []
    app.choose(SONGS[:1])
    assert app.mpd.sent == []
    key(app, pygame.K_5, "5")
    app.choose(SONGS[:1])
    assert app.mpd.sent == ["Queen/0.mp3"] and app.jukebox.credits == 0


def test_holding_takes_a_song_out_of_the_queue(app):
    app.set_scene("queue")
    button(app, SELECT, 1.2)  # on the one playing: nothing
    stick(app, y=1)
    button(app, SELECT, 0.5)  # let go too soon
    assert app.mpd.taken == []
    button(app, SELECT, 1.2)
    assert app.mpd.taken == ["1"]


def test_turning_off_asks_to_hold(app, monkeypatch):
    calls = []
    monkeypatch.setattr(panels, "power_off", lambda: calls.append(1))
    button(app, MENU, 3.2)
    go(app, "off")
    button(app, SELECT, 1.0)
    assert not calls and app.scene_name() == "hold"
    button(app, SELECT, 2.2)
    assert calls == [1]


def test_searching_with_the_stick_and_with_a_keyboard(app):
    button(app, MENU)
    go(app, "search")
    app.scene.at = app.scene.KEYS.index("S")
    button(app, SELECT)
    assert [r.label for r in app.scene.results][0] == "Soda"
    key(app, pygame.K_BACKSPACE, "\b")
    for char in "que":
        key(app, ord(char), char)
    key(app, pygame.K_RETURN, "\r")
    assert app.scene_name() == "library" and app.scene.view.title.startswith("Queen")


def test_setting_up_a_stick_wired_backwards_and_one_button(app):
    app.input._down = {("button", 0, 8): None, ("button", 0, 9): None}
    app._watch_combo(app.clock_.now)
    app._check_held(app.clock_.now + 6)
    app.input._down = {}
    assert app.scene_name() == "wizard"
    stick(app, y=1)  # up, wired as down
    stick(app, y=-1)
    stick(app, x=-1)
    stick(app, x=1)
    button(app, 11)  # Choose
    button(app, 11)  # again: it is taken, and asks for Back
    assert app.scene.asking == rin.BACK and app.scene.message
    while app.scene_name() == "wizard":
        app.clock_.now += 1
        app._draw()
    assert app.gestures.one_button
    app.set_scene("library")
    stick(app, y=-1)  # it moves down now
    assert app.scene.view.index == 1
    button(app, 11)  # a tap chooses
    assert len(app.scene.stack) == 2
    button(app, 11, 1.0)  # holding it goes back
    assert len(app.scene.stack) == 1
    button(app, 11, 2.5)
    assert app.scene_name() == "menu"
    assert "pause" in [k for k, *_ in app.scene.items]
    assert settings.Controls.load().buttons == {11: rin.SELECT}


def teach_one_button(app, press):
    """The wizard with a stick and one control; what is not there is skipped by waiting."""
    for x, y in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        stick(app, x=x, y=y)
    press(0.1)
    while app.scene_name() == "wizard":
        app.clock_.now += 1
        app._draw()


@pytest.mark.parametrize("number", [0, 2, 3, 11])
def test_a_new_board_with_one_button_reaches_the_wizard(app, number):
    """Whatever the button is wired to, nothing else is needed."""
    button(app, number, 5.5)
    assert app.scene_name() != "wizard"
    button(app, number, 8.5)
    assert app.scene_name() == "wizard"


def test_one_button_held_does_not_reach_the_wizard_once_set_up(app):
    controls = settings.Controls(buttons={0: rin.SELECT, 1: rin.BACK, 3: rin.MENU})
    app.learn_controls(controls)
    button(app, 0, 9)
    assert app.scene_name() == "library"


def test_the_lone_button_does_not_go_around_the_code(app):
    app.settings.set("code", "0012")
    button(app, 0, 8.5)
    assert app.scene_name() == "code"


@pytest.mark.parametrize("kind", ["button", "key"])
def test_a_stick_and_one_control_confirm_what_takes_five_seconds(app, kind):
    """From a board as it came to the longest question of the installer."""

    def press(seconds):
        if kind == "button":
            button(app, 0, seconds)
        else:
            key(app, pygame.K_LCTRL, seconds=seconds)

    press(8.5)
    assert app.scene_name() == "wizard"
    teach_one_button(app, press)
    assert app.gestures.one_button
    app.set_scene("library")
    press(5.2)
    assert app.scene_name() == "owner"
    done = []
    app.ask_hold("Disco", ["?"], 5.0, lambda: done.append(1), "owner", "legend.hold_off")
    press(4.0)
    assert not done
    app.ask_hold("Disco", ["?"], 5.0, lambda: done.append(1), "owner", "legend.hold_off")
    press(5.5)
    assert done == [1]


def test_a_coin_counts_although_the_jukebox_was_idle(app):
    app.settings.use = "local"
    app._resume = "library"  # it went to now playing by itself
    app.set_scene("nowplaying")
    key(app, pygame.K_5, "5")
    assert app.jukebox.credits == 1 and app.scene_name() == "library"
    app.attract = True
    key(app, pygame.K_5, "5")
    assert app.jukebox.credits == 2 and not app.attract


def test_a_coin_is_not_written_where_one_types(app):
    app.settings.use = "local"
    app.set_scene("search")
    key(app, pygame.K_5, "5")
    assert app.jukebox.credits == 1 and app.scene.text == ""
    app.settings.use = "home"
    key(app, pygame.K_5, "5")
    assert app.scene.text == "5"


def test_leaving_the_wizard_untouched_changes_nothing(app):
    app.set_scene("wizard")
    for _ in range(12):
        app.clock_.now += 1
        app._draw()
    assert app.scene_name() == "owner" and not settings.CONTROLS_CONF.exists()


def test_deleting_an_artists_record(app, monkeypatch):
    gone = []
    monkeypatch.setattr(panels.music, "delete", lambda root, uris: gone.append(uris) or (3, 0))
    app.set_scene("music")
    go(app, "artist:Soda")
    go(app, "record:Uno")
    assert app.scene_name() == "hold"
    button(app, SELECT, 1.0)
    assert not gone
    button(app, SELECT, 3.2)
    assert gone == [["Soda/0.mp3", "Soda/1.mp3", "Soda/2.mp3"]]
    if app.scene._work is not None:
        app.scene._work.join()
        app._draw()
    assert app.scene_name() == "music" and app.scene._work is None


def test_every_setting_can_be_changed_with_the_stick(app):
    app.set_scene("use")
    stick(app, x=1)
    assert app.settings.venue
    for name in ("guests_skip", "start_sound"):
        app.scene.index = [k for k, *_ in app.scene.items].index(name)
        before = getattr(app.settings, name)
        stick(app, x=1)
        assert getattr(app.settings, name) is not before
    app.scene.index = len(app.scene.items) - 1
    stick(app, x=-1)  # to the left on a row with nothing to change, back
    assert app.scene_name() == "owner"
