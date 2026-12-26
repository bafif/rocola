"""Copying a stick: what goes in, what is already there, and what it says when it cannot."""

from __future__ import annotations

import errno
import os

import pytest

from rocola import importer
from rocola.importer import Import


@pytest.fixture
def stick(tmp_path):
    return tmp_path / "stick"


def put(path, text="x"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def run(stick, music, spare=0):
    said = []
    job = Import(stick, music, spare, said.append)
    job.run()
    return said[-1], said


def tree(music):
    return sorted(str(p.relative_to(music)) for p in music.rglob("*") if p.is_file())


def test_only_music_and_covers_go_in(stick, tmp_path):
    music = tmp_path / "music"
    put(stick / "Disco/TEMA01.MP3")
    put(stick / "Disco/b.flac")
    put(stick / "Disco/Folder.JPG", "art")
    put(stick / "Disco/notas.txt")
    put(stick / "DCIM/IMG_0001.JPG")
    put(stick / ".Trashes/borrada.mp3")
    put(stick / "$RECYCLE.BIN/borrada.mp3")
    put(tmp_path / "secret.mp3")
    (stick / "Disco/link.mp3").symlink_to(tmp_path / "secret.mp3")
    (stick / "Carpeta").symlink_to(tmp_path)
    last, said = run(stick, music)
    assert tree(music) == ["Disco/TEMA01.MP3", "Disco/b.flac", "Disco/cover.jpg"]
    assert (music / "Disco/cover.jpg").read_text() == "art"
    assert said[0]["state"] == "copying" and said[0]["total"] == 2
    assert {k: last[k] for k in ("state", "done", "new", "same", "failed")} == {
        "state": "done",
        "done": 2,
        "new": 2,
        "same": 0,
        "failed": 0,
    }


def test_two_sticks_with_the_same_names_lose_nothing(stick, tmp_path):
    music, other = tmp_path / "music", tmp_path / "other"
    put(stick / "Música/01.mp3", "one")
    put(other / "Música/01.mp3", "two")
    run(stick, music)
    assert run(other, music)[0]["new"] == 1
    assert (music / "Música/01.mp3").read_text() == "one"
    assert (music / "Música/01 (2).mp3").read_text() == "two"
    for source in (stick, other):  # plugged again, both are known
        last = run(source, music)[0]
        assert (last["new"], last["same"]) == (0, 1)
    assert len(tree(music)) == 2


def test_same_size_and_start_but_another_ending_is_another_song(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.write_bytes(b"0" * 200_000 + b"1")
    b.write_bytes(b"0" * 200_000 + b"2")
    assert not importer.same(a, b) and importer.same(a, a)


def test_a_full_disk_stops_and_says_how_many_went_in(stick, tmp_path, monkeypatch):
    for i in range(5):
        put(stick / f"{i}.mp3", str(i))
    real, left = Import._copy, [3]

    def copy(self, source, target):
        if not left[0]:
            raise OSError(errno.ENOSPC, "No space left on device")
        left[0] -= 1
        real(self, source, target)

    monkeypatch.setattr(Import, "_copy", copy)
    last, _ = run(stick, tmp_path / "music")
    assert (last["state"], last["new"], last["total"]) == ("full", 3, 5)


def test_it_leaves_room_for_the_system(stick, tmp_path):
    put(stick / "a.mp3")
    last, _ = run(stick, tmp_path / "music", spare=1 << 62)
    assert last["state"] == "full" and tree(tmp_path / "music") == []


def test_the_stick_pulled_out(stick, tmp_path, monkeypatch):
    put(stick / "a.mp3")

    def gone(self, source, target):
        raise OSError(errno.EIO, "Input/output error")

    monkeypatch.setattr(Import, "_copy", gone)
    assert run(stick, tmp_path / "music")[0]["failed"] == 1  # one bad file is not that
    monkeypatch.setattr(Import, "_alive", lambda self: False)
    assert run(stick, tmp_path / "music")[0]["state"] == "removed"


def test_a_song_half_copied_never_shows_up(stick, tmp_path, monkeypatch):
    music = tmp_path / "music"
    put(stick / "a.mp3")

    def broken(*_args):
        raise OSError(errno.EROFS, "Read-only file system")

    monkeypatch.setattr(importer.os, "replace", broken)
    run(stick, music)
    assert [p for p in music.rglob("*") if p.is_file()] == []


def test_a_stick_with_no_music(stick, tmp_path):
    put(stick / "claves/yo.pub")
    assert run(stick, tmp_path / "music")[0]["state"] == "nothing"


def test_covers_of_music_that_came_in_another_way(tmp_path):
    put(tmp_path / "A/folder.jpeg", "a")
    put(tmp_path / "B/COVER.PNG", "b")
    put(tmp_path / "B/folder.jpg", "no")
    put(tmp_path / "C/cover.webp", "c")
    put(tmp_path / "C/Folder.jpg", "no")
    importer.name_covers(tmp_path)
    assert (tmp_path / "A/cover.jpg").read_text() == "a"
    assert (tmp_path / "B/cover.png").read_text() == "b"
    assert not (tmp_path / "C/cover.jpg").exists()


def test_the_status_is_written_whole(tmp_path, monkeypatch):
    monkeypatch.setattr(importer, "STATUS", tmp_path / "import.json")
    importer.write_status({"id": 1, "state": "done"})
    assert (tmp_path / "import.json").read_text() == '{"id": 1, "state": "done"}'
    assert os.listdir(tmp_path) == ["import.json"]
