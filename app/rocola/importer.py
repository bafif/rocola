"""Copies the music of a USB stick to /music, and says how it goes.

Runs as `rocola` with permission to read any file (rocola-usb-music, in os/rootfs-overlay), so
the songs are born with their owner and nothing here can write outside the music folder. How it
goes is written to /run/rocola/import.json, which the app watches (R-27):

    {"id": 7, "state": "copying", "done": 300, "total": 800, "new": 260, "same": 40, "failed": 0}

`state` is copying, done, nothing (no music on the stick), full (the disk filled up) or removed
(the stick was pulled out). `id` changes with every stick.

    python3 -m rocola.importer <folder> [--covers]      (--covers: only name the covers)
"""

from __future__ import annotations

import errno
import json
import os
import signal
import sys
import time
from collections.abc import Iterator
from pathlib import Path

AUDIO = {".mp3", ".flac", ".ogg", ".m4a", ".wav", ".opus", ".aac"}
IMAGES = {".jpg", ".jpeg", ".png", ".webp"}
# Folders of the source to leave alone, by name (the installer: the sample songs).
SKIP = {n for n in os.environ.get("ROCOLA_IMPORT_SKIP", "").split(":") if n}
STATUS = Path(os.environ.get("ROCOLA_IMPORT_STATUS", "/run/rocola/import.json"))
MUSIC = Path(os.environ.get("ROCOLA_MUSIC_DIR", "/music"))
# The bytes always left free: a full disk stops more than the music. On the USB stick the
# "disk" is the memory of the PC, and it needs a lot more.
SPARE = 50_000_000
SPARE_LIVE = 300_000_000
PART = ".rocola-part"  # a song half copied; MPD skips the names that start with a dot
SAMPLE = 65536


class Stopped(Exception):
    """The stick is gone."""


class Full(Exception):
    """The disk has no room for more."""


def songs_of(source: Path) -> Iterator[tuple[Path, Path | None]]:
    """(song, the cover of its folder) for each song, folder after folder. Hidden folders and
    links are left out: a link could point anywhere."""
    for folder, names, files in os.walk(source):
        names[:] = sorted(n for n in names if not n.startswith((".", "$")) and n != "lost+found")
        here = Path(folder)
        if here == source:
            names[:] = [n for n in names if n not in SKIP]
        real = sorted(f for f in files if not f.startswith(".") and not (here / f).is_symlink())
        songs = [f for f in real if Path(f).suffix.lower() in AUDIO]
        art = cover_in(here, real)
        for song in songs:
            yield here / song, art


def cover_in(folder: Path, files: list[str]) -> Path | None:
    """cover.* or folder.*, in any case; cover wins."""
    for wanted in ("cover", "folder"):
        for name in files:
            stem, ext = os.path.splitext(name.lower())
            if stem == wanted and ext in IMAGES:
                return folder / name
    return None


def same(one: Path, other: Path) -> bool:
    """The same file: its size, and how it starts and ends. Reading whole songs would make
    plugging the same stick again as slow as the first time."""
    if one.stat().st_size != other.stat().st_size:
        return False
    with one.open("rb") as a, other.open("rb") as b:
        if a.read(SAMPLE) != b.read(SAMPLE):
            return False
        size = one.stat().st_size
        if size > SAMPLE:
            a.seek(-SAMPLE, os.SEEK_END)
            b.seek(-SAMPLE, os.SEEK_END)
            return a.read() == b.read()
    return True


def place(song: Path, target: Path) -> Path | None:
    """Where a song goes: `target`, or "name (2)" when another song has that place already.
    None when it is already there."""
    stem, ext = target.stem, target.suffix
    n = 1
    while target.exists() or target.is_symlink():
        if target.is_file() and same(song, target):
            return None
        n += 1
        target = target.with_name(f"{stem} ({n}){ext}")
    return target


class Import:
    def __init__(self, source: Path, music: Path = MUSIC, spare: int = SPARE, say=None) -> None:
        self.source, self.music, self.spare = source, music, spare
        self.say = say or write_status
        self.counts = {"done": 0, "total": 0, "new": 0, "same": 0, "failed": 0}
        self.id = time.time_ns() // 1_000_000
        self._said = 0.0

    def tell(self, state: str, force: bool = True) -> None:
        now = time.monotonic()
        if force or now - self._said >= 0.5:
            self._said = now
            self.say({"id": self.id, "state": state, **self.counts})

    def run(self) -> str:
        state = "done"
        try:
            todo = list(songs_of(self.source))
            if not todo:
                self.tell("nothing")
                return "nothing"
            self.counts["total"] = len(todo)
            self.tell("copying")
            for song, art in todo:
                self._one(song, art)
                self.counts["done"] += 1
                self.tell("copying", force=False)
            os.sync()  # before saying the stick can go: it is a machine turned off by the plug
        except Full:
            state = "full"
        except Stopped:
            state = "removed"
        self.tell(state)
        return state

    def _one(self, song: Path, art: Path | None) -> None:
        wanted = self.music / song.relative_to(self.source)
        try:
            target = place(song, wanted)
            if target is None:
                self.counts["same"] += 1
            else:
                self._copy(song, target)
                self.counts["new"] += 1
            if art is not None:
                self._cover(art, wanted.parent)
        except OSError as exc:
            if not self._alive():
                raise Stopped from exc
            if exc.errno in (errno.ENOSPC, errno.EDQUOT):
                raise Full from exc
            self.counts["failed"] += 1

    def _alive(self) -> bool:
        try:
            return bool(os.listdir(self.source))
        except OSError:
            return False

    def _copy(self, source: Path, target: Path) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        stat = os.statvfs(target.parent)
        if stat.f_bavail * stat.f_frsize - source.stat().st_size < self.spare:
            raise Full
        part = target.with_name(f"{PART}{target.suffix}")
        try:
            with source.open("rb") as src, part.open("wb") as dst:
                while chunk := src.read(1 << 20):
                    dst.write(chunk)
            os.replace(part, target)
        finally:
            part.unlink(missing_ok=True)

    def _cover(self, art: Path, folder: Path) -> None:
        """MPD only finds covers called exactly cover.jpg, cover.png or cover.webp."""
        if not has_cover(folder):
            self._copy(art, folder / cover_name(art))


def has_cover(folder: Path) -> bool:
    return any((folder / f"cover{ext}").exists() for ext in (".jpg", ".png", ".webp"))


def cover_name(art: Path) -> str:
    ext = art.suffix.lower()
    return "cover.jpg" if ext == ".jpeg" else f"cover{ext}"


def name_covers(music: Path) -> None:
    """For music that came in some other way: give each folder a cover MPD finds."""
    for folder, names, files in os.walk(music):
        names[:] = [n for n in names if not n.startswith(".")]
        here = Path(folder)
        art = cover_in(here, sorted(files))
        if art is not None and not has_cover(here):
            try:
                os.link(art, here / cover_name(art))  # takes no room
            except OSError:
                continue


def write_status(status: dict) -> None:
    try:
        new = STATUS.with_suffix(".new")
        new.write_text(json.dumps(status), encoding="utf-8")
        os.replace(new, STATUS)
    except OSError:
        pass  # nobody will see how it goes; the music goes in all the same


def main(argv: list[str]) -> int:
    os.umask(0o022)
    if argv == ["--covers"]:
        name_covers(MUSIC)
        return 0
    if len(argv) != 1:
        print(__doc__.strip().splitlines()[-1].strip(), file=sys.stderr)
        return 2
    live = os.path.isdir("/run/live/medium")
    job = Import(Path(argv[0]), spare=SPARE_LIVE if live else SPARE)

    def stopped(_signal, _frame):  # systemd stops the service when the stick is pulled out
        raise Stopped

    signal.signal(signal.SIGTERM, stopped)
    state = job.run()
    print(f"[rocola-importer] {state}: {job.counts}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
