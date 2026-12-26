"""The library reloads by itself when MPD's database changes (e.g. a USB import)."""

from __future__ import annotations

import pytest

from rocola.app import RocolaApp
from rocola.ui import LibraryScene


class CountingLibrary:
    def __init__(self) -> None:
        self.refreshes = 0
        self.songs: list = []

    def refresh(self) -> None:
        self.refreshes += 1


@pytest.fixture
def app_and_server(fake_mpd, monkeypatch):
    srv = fake_mpd({"status": ["state: stop"], "currentsong": [], "stats": ["db_update: 100"]})
    monkeypatch.setenv("ROCOLA_MPD_PORT", str(srv.port))
    app = RocolaApp()
    lib = CountingLibrary()
    app.scenes = {"library": lib}
    return app, srv, lib


def poll(app: RocolaApp) -> None:
    app._last_poll = 0.0
    app._last_stats = 0.0
    app._poll_state()


def test_refreshes_only_when_db_update_changes(app_and_server):
    app, srv, lib = app_and_server
    poll(app)
    assert lib.refreshes == 1  # connect
    poll(app)
    assert lib.refreshes == 1  # same database
    srv.responses["stats"] = ["db_update: 200"]
    poll(app)
    assert lib.refreshes == 2
    poll(app)
    assert lib.refreshes == 2


def test_a_scan_that_ends_while_the_songs_are_listed_is_not_missed(app_and_server):
    app, srv, lib = app_and_server

    def refresh():
        lib.refreshes += 1
        srv.responses["stats"] = ["db_update: 101"]  # the scan ends right after the list

    lib.refresh = refresh
    poll(app)
    poll(app)
    assert lib.refreshes == 2


def test_reads_again_when_a_scan_ends_even_within_the_same_second(app_and_server):
    app, srv, lib = app_and_server
    srv.responses["status"] = ["state: stop", "updating_db: 1"]
    poll(app)
    assert lib.refreshes == 1
    srv.responses["status"] = ["state: stop"]
    poll(app)
    assert lib.refreshes == 2
    poll(app)
    assert lib.refreshes == 2


def test_a_player_that_never_answered_is_starting_not_restarting():
    class Player:
        up = False

        def all_files(self):
            if not self.up:
                raise OSError("no player")
            return []

    scene = LibraryScene.__new__(LibraryScene)
    scene.stack = []
    scene.app = type("App", (), {"mpd": Player()})()
    scene.refresh()
    assert scene.error and not scene.heard
    scene.app.mpd.up = True
    scene.refresh()
    scene.app.mpd.up = False
    scene.refresh()
    assert scene.error and scene.heard
