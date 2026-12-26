"""The menu: the installer option and the now playing status line."""

from __future__ import annotations

import pytest

from rocola import app as rapp
from rocola import panels, ui
from rocola.settings import Settings


@pytest.mark.parametrize(("live", "shown"), [(True, True), (False, False)])
def test_install_option_only_on_the_usb_stick(monkeypatch, live, shown):
    monkeypatch.setattr(panels.sysinfo, "is_live", lambda: live)
    app = bare_app()
    app.settings = Settings()
    app.theme_name = lambda: "Ámbar"
    keys = [key for key, *_ in panels.OwnerScene(app).rows()]
    assert ("install" in keys) is shown
    assert keys[-2:] == ["off", "back"]


def bare_app() -> rapp.RocolaApp:
    app = rapp.RocolaApp.__new__(rapp.RocolaApp)  # no SDL, no MPD
    app.scenes = {}
    app.scene = None
    return app


@pytest.mark.parametrize(
    ("status", "seconds"),
    [
        ({"elapsed": "61.5", "duration": "185.2"}, (61.5, 185.2)),
        ({"time": "12:180"}, (12.0, 180.0)),  # MPDs before 0.20
        ({"elapsed": "3.0"}, (3.0, 0.0)),  # a stream: no length
        ({}, (0.0, 0.0)),
        ({"elapsed": "x", "time": "bad"}, (0.0, 0.0)),
    ],
)
def test_how_far_the_song_has_gone(status, seconds):
    assert ui._seconds(status) == seconds


def test_clock():
    assert [ui._clock(s) for s in (0, 61.9, 600, -3)] == ["0:00", "1:01", "10:00", "0:00"]
