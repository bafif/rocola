"""The queue as people use it: what waits, the coins, and what plays when the queue ends."""

from __future__ import annotations

import random

import pytest

from rocola import jukebox
from rocola.jukebox import Coins, Jukebox
from rocola.settings import Settings


class MPD:
    """A pretend MPD that keeps a queue and plays by the same rules as the real one."""

    def __init__(self, state="stop", songs=(), at=None):
        self.songs = [{"file": s, "Id": str(i), "duration": "100"} for i, s in enumerate(songs)]
        self.state, self.at = state, at
        self.dropped = 0

    def status(self):
        out = {"state": self.state}
        if self.at is not None:
            out["song"] = str(self.at)
            if self.at + 1 < len(self.songs):
                out["nextsong"] = str(self.at + 1)
        return out

    def queue(self):
        return list(self.songs)

    def play_uris(self, uris):
        busy = "nextsong" in self.status()
        first = len(self.songs)
        self.songs += [{"file": u, "Id": str(first + i)} for i, u in enumerate(uris)]
        if self.state != "play" and not busy:
            self.at = first
        self.state = "play"
        return len(uris)

    def drop_played(self, count):
        self.dropped += count


def song(uri):
    return {"file": uri}


@pytest.fixture
def box(tmp_path):
    return Jukebox(Settings(), Coins(tmp_path / "coins.conf"), random.Random(1))


def test_with_nothing_playing_it_starts_right_away(box):
    out = box.choose(MPD(), [song("a")])
    assert (out.what, out.count) == ("playing", 1)


def test_it_says_after_how_many_songs_it_plays(box):
    mpd = MPD("play", ["a", "b", "c"], at=0)
    assert box.choose(mpd, [song("d")]) == jukebox.Outcome("added", 1, 3)


def test_paused_with_songs_waiting_nobodys_song_is_jumped(box):
    mpd = MPD("pause", ["a", "b"], at=0)
    assert box.choose(mpd, [song("c")]) == jukebox.Outcome("added", 1, 2)
    assert mpd.at == 0 and mpd.state == "play"  # it goes on from where it was


def test_a_song_that_already_waits_does_not_go_in_twice(box):
    mpd = MPD("play", ["a", "b"], at=0)
    assert box.choose(mpd, [song("b")]).what == "waiting"
    assert box.choose(mpd, [song("b"), song("c")]).count == 1
    assert box.choose(mpd, [song("a")]).what == "added"  # the one playing may be asked again


def test_the_queue_can_have_a_limit(box):
    box.settings.queue_limit = 5
    mpd = MPD("play", list("abcdef"), at=1)  # four wait
    assert box.choose(mpd, [song("x"), song("y")]).count == 1
    assert box.choose(mpd, [song("z")]).what == "full"


def test_when_each_song_starts():
    mpd = MPD("play", ["a", "b", "c"], at=0)
    status = {**mpd.status(), "elapsed": "40"}
    ahead = jukebox.waiting(mpd.songs, status)
    assert jukebox.starts_in(mpd.songs, status, ahead) == [60.0, 160.0]
    assert jukebox.waiting(mpd.songs, {"state": "stop"}) == []


# --- a venue ----------------------------------------------------------------


def test_at_home_the_slot_buys_nothing_and_everything_is_allowed(box):
    assert not box.coin() and box.credits is None
    assert all(box.allows(w) for w in ("skip", "pause", "volume", "remove"))


def test_in_a_venue_a_song_costs_a_credit(box, tmp_path):
    box.settings.use, box.settings.songs_per_coin = "local", 2
    mpd = MPD("play", ["a"], at=0)
    assert box.choose(mpd, [song("b")]).what == "no_credit" and len(mpd.songs) == 1
    assert box.coin() and box.credits == 2
    assert box.choose(mpd, [song("b")]).what == "added" and box.credits == 1
    assert box.choose(mpd, [song("c"), song("d")]).what == "no_credit"  # a record costs its songs
    box.choose(mpd, [song("b")])  # already waiting: it costs nothing
    assert box.credits == 1
    again = Coins(tmp_path / "coins.conf")  # a power cut
    assert (again.credits, again.total) == (1, 1)


def test_in_a_venue_the_owner_says_what_guests_do(box):
    box.settings.use = "local"
    assert not box.allows("skip") and box.allows("volume") and not box.allows("remove")
    box.settings.guests_skip = True
    assert box.allows("skip")


@pytest.mark.parametrize("text", ["CREDITS=-4", "CREDITS=x\nCOINS=²", "\0"])
def test_a_broken_coins_file_is_zero(tmp_path, text):
    (tmp_path / "c").write_text(text)
    assert Coins(tmp_path / "c").credits == 0


# --- when the queue ends -----------------------------------------------------

LIBRARY = [song(str(i)) for i in range(60)]


def test_turned_on_it_stays_silent(box):
    assert not box.follow(MPD(), {"state": "stop"}, {}, LIBRARY)
    assert not box.follow(MPD(), {"state": "pause", "song": "0"}, {}, LIBRARY)


def test_when_the_queue_ends_it_picks_without_repeating(box):
    mpd = MPD("play", ["0"], at=0)
    seen = ["0"]
    for _ in range(30):
        box.follow(mpd, {"state": "play", "song": "0", "elapsed": "9"}, song(seen[-1]), LIBRARY)
        assert box.follow(mpd, {"state": "stop"}, {}, LIBRARY)
        seen.append(mpd.songs[-1]["file"])
        assert box.picked == seen[-1]
    assert len(set(seen)) == len(seen)


def test_what_someone_chooses_plays_after_the_one_it_picked(box):
    mpd = MPD("play", ["0"], at=0)
    box.follow(mpd, mpd.status(), song("0"), LIBRARY)
    mpd.state, mpd.at = "stop", None
    box.follow(mpd, mpd.status(), {}, LIBRARY)
    assert box.choose(mpd, [song("mine")]) == jukebox.Outcome("added", 1, 1)


def test_it_can_end_in_silence(box):
    box.settings.after_queue = "silencio"
    box.follow(MPD(), {"state": "play"}, song("0"), LIBRARY)
    assert not box.follow(MPD(), {"state": "stop"}, {}, LIBRARY)


def test_it_gives_up_when_nothing_plays(box):
    mpd = MPD()
    box.follow(mpd, {"state": "play"}, song("0"), LIBRARY)
    tries = [box.follow(mpd, {"state": "stop"}, {}, LIBRARY) for _ in range(20)]
    assert sum(tries) == Jukebox.GIVE_UP
    box.choose(mpd, [song("1")])  # somebody chose: it may try again
    assert box.follow(mpd, {"state": "stop"}, {}, LIBRARY)


def test_a_jukebox_never_turned_off_forgets_what_played_long_ago(box):
    mpd = MPD()
    box.follow(mpd, {"state": "play", "song": "39"}, song("0"), LIBRARY)
    assert mpd.dropped == 0
    box.follow(mpd, {"state": "play", "song": "40"}, song("0"), LIBRARY)
    assert mpd.dropped == 20
