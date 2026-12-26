"""The queue as people use it: choosing a song, what waits, the coins and what plays when the
queue runs out. No pygame here: the screens in ui.py and panels.py show what this decides.
"""

from __future__ import annotations

import os
import random
from collections import deque
from dataclasses import dataclass
from pathlib import Path

from .settings import Settings, read_conf

# Songs left behind in MPD's queue once they played: enough for «Anterior», and a queue that
# does not grow for months in a jukebox that is never turned off.
KEEP_PLAYED = 20
# Songs the jukebox does not pick again so soon.
NOT_AGAIN = 40

COINS_CONF = Path(os.environ.get("ROCOLA_COINS_CONF", "/var/lib/rocola-mpd/coins.conf"))


@dataclass
class Outcome:
    """What happened when someone chose: `what` is "added", "playing", "waiting" (it was
    already in the queue), "full", "no_credit" or "failed"."""

    what: str
    count: int = 0  # songs that went in
    ahead: int = 0  # songs that play before them


def _seconds(song: dict[str, str]) -> float:
    for key in ("duration", "Time"):
        try:
            return max(0.0, float(song.get(key, "")))
        except ValueError:
            continue
    return 0.0


def waiting(songs: list[dict[str, str]], status: dict[str, str]) -> list[dict[str, str]]:
    """The songs of the queue that have not played yet, without the one playing."""
    pos = status.get("song", "")
    if not pos.isdigit():
        return []  # MPD forgets its place when the queue runs out
    return songs[int(pos) + 1 :]


def starts_in(
    whole: list[dict[str, str]], status: dict[str, str], songs: list[dict[str, str]]
) -> list[float]:
    """In how many seconds each of the waiting songs starts; `whole` is all of the queue."""
    try:
        elapsed = float(status.get("elapsed", "0"))
    except ValueError:
        elapsed = 0.0
    pos = status.get("song", "")
    at = max(0.0, _seconds(whole[int(pos)]) - elapsed) if pos.isdigit() and whole else 0.0
    out = []
    for song in songs:
        out.append(at)
        at += _seconds(song)
    return out


class Coins:
    """The credits of a venue. They are written down, so a power cut does not eat them, and so
    is how many coins ever went in, for the owner."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or COINS_CONF
        saved = read_conf(self.path)
        self.credits = self._number(saved.get("CREDITS"))
        self.total = self._number(saved.get("COINS"))

    @staticmethod
    def _number(text: str | None) -> int:
        return int(text) if text and text.isdecimal() and len(text) < 10 else 0

    def _save(self) -> None:
        new = self.path.with_name(self.path.name + ".new")
        try:
            with open(new, "w", encoding="utf-8") as fh:
                fh.write(f"CREDITS={self.credits}\nCOINS={self.total}\n")
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(new, self.path)
        except OSError:
            pass  # they still count until the jukebox is turned off

    def insert(self, songs: int) -> None:
        self.credits += songs
        self.total += 1
        self._save()

    def spend(self, songs: int) -> None:
        self.credits = max(0, self.credits - songs)
        self._save()


class Jukebox:
    """Decides with the settings and tells MPD. Every method that takes `mpd` may raise what
    the client raises; the app calls them through its own guard."""

    # Songs that ended at once, one after the other, before the jukebox stops picking: a disk
    # that was pulled out must not make it try the whole library in a second.
    GIVE_UP = 5

    def __init__(self, settings: Settings, coins: Coins | None = None, rng=None) -> None:
        self.settings = settings
        self.coins = coins or Coins()
        self.rng = rng or random.Random()
        self._recent: deque[str] = deque(maxlen=NOT_AGAIN)
        self._played = False  # something played since it was turned on
        self._in_a_row = 0
        self.picked: str | None = None  # the song playing now, when the jukebox picked it

    # --- what a guest may do --------------------------------------------------
    def allows(self, what: str) -> bool:
        """`what` is "skip", "pause", "volume" or "remove" (a song from the queue)."""
        if not self.settings.venue:
            return True
        return what != "remove" and getattr(self.settings, f"guests_{what}")

    @property
    def credits(self) -> int | None:
        """The songs left to choose, or None where choosing is free."""
        return self.coins.credits if self.settings.venue else None

    def coin(self) -> bool:
        """A coin went in; False at home, where the slot buys nothing."""
        if not self.settings.venue:
            return False
        self.coins.insert(self.settings.songs_per_coin)
        return True

    # --- choosing -------------------------------------------------------------
    def choose(self, mpd, songs: list[dict[str, str]]) -> Outcome:
        """Queue what somebody chose: a song, or a whole record."""
        status = mpd.status()
        queue = mpd.queue()
        ahead = waiting(queue, status)
        already = {s["file"] for s in ahead}
        uris = [s["file"] for s in songs if s.get("file") and s["file"] not in already]
        if not uris:
            return Outcome("waiting", ahead=len(ahead))
        limit = self.settings.queue_limit
        if limit:
            uris = uris[: max(0, limit - len(ahead))]
            if not uris:
                return Outcome("full", ahead=len(ahead))
        if self.settings.venue and self.coins.credits < len(uris):
            return Outcome("no_credit")
        busy = status.get("state") == "play" or bool(ahead)
        count = mpd.play_uris(uris)
        if not count:
            return Outcome("failed")
        if self.settings.venue:
            self.coins.spend(count)
        self._played, self._in_a_row = True, 0
        if not busy:
            self.picked = None
            return Outcome("playing", count)
        return Outcome("added", count, len(ahead) + 1)  # and the one playing, or paused

    def mixed(self, songs: list[dict[str, str]]) -> list[dict[str, str]]:
        return self.rng.sample(songs, len(songs))

    # --- when the queue ends --------------------------------------------------
    def follow(self, mpd, status: dict[str, str], song: dict[str, str], library: list) -> bool:
        """Called with every new status. When the queue ran out, pick a song if the settings
        say so; True when it did. Turning the jukebox on never starts the music by itself."""
        if status.get("state") == "play":
            self._played = True
            uri = song.get("file")
            if uri and uri != self.picked:
                self.picked = None
            if uri and (not self._recent or self._recent[-1] != uri):
                self._recent.append(uri)
            if _elapsed(status) > 5:
                self._in_a_row = 0
            self._tidy(mpd, status)
            return False
        ended = status.get("state") == "stop" and self._played
        if not ended or self.settings.after_queue != "azar" or not library:
            return False
        if self._in_a_row >= self.GIVE_UP:
            return False
        fresh = [s for s in library if s["file"] not in self._recent] or library
        pick = self.rng.choice(fresh)["file"]
        self._in_a_row += 1
        self._recent.append(pick)
        if mpd.play_uris([pick]):
            self.picked = pick
            return True
        return False

    @staticmethod
    def _tidy(mpd, status: dict[str, str]) -> None:
        pos = status.get("song", "")
        if pos.isdigit() and int(pos) >= KEEP_PLAYED * 2:
            mpd.drop_played(int(pos) - KEEP_PLAYED)


def _elapsed(status: dict[str, str]) -> float:
    try:
        return float(status.get("elapsed", "0"))
    except ValueError:
        return 0.0
