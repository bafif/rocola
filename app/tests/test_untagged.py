"""Songs with no data in the file, jumping by letter, the search, and deleting from the disk."""

from __future__ import annotations

import pytest

from rocola import library, music


@pytest.mark.parametrize(
    ("path", "artist", "album", "title", "track"),
    [
        ("Soda Stereo/Signos/03 - Signos.mp3", "Soda Stereo", "Signos", "Signos", "03"),
        ("Soda Stereo/tema.mp3", "Soda Stereo", None, "tema", None),
        ("Música/Soda Stereo/Signos/03. Signos.mp3", "Soda Stereo", "Signos", "Signos", "03"),
        ("Music/Queen - Bohemian Rhapsody.mp3", "Queen", None, "Bohemian Rhapsody", None),
        ("Queen - Bohemian Rhapsody.mp3", "Queen", None, "Bohemian Rhapsody", None),
        ("Queen/Jazz/07 Queen - Mustapha.mp3", "Queen", "Jazz", "Mustapha", "07"),
        ("Queen/Jazz/CD 2/01_Mustapha.mp3", "Queen", "Jazz", "Mustapha", "01"),
        ("Queen/Live - Wembley.mp3", "Queen", None, "Live - Wembley", None),
        ("U2/1999.mp3", "U2", None, "1999", None),
        ("tema suelto.mp3", None, None, "tema suelto", None),
    ],
)
def test_what_a_file_does_not_say_comes_from_its_place(path, artist, album, title, track):
    got = library.fill_in({"file": path})
    want = {"Artist": artist, "Album": album, "Title": title, "Track": track}
    assert {k: got.get(k) for k in want} == want


def test_what_the_file_says_always_wins():
    said = {"file": "a/b/01 - c.mp3", "Artist": "A", "Album": "B", "Title": "C"}
    assert library.fill_in(said) is said
    assert library.fill_in({"file": "a/b/c.mp3", "Artist": "Otro"})["Artist"] == "Otro"


def artists(*names):
    rows = [library.Row("Todas las canciones", "all")]
    return rows + [library.Row(n, "artist", name=n) for n in names]


def test_jumping_by_letter():
    rows = artists("Abuelos", "Almendra", "Ángela", "Divididos", "Ñandú", "2 Minutos")
    assert [library.initial(r.label) for r in rows[1:]] == ["A", "A", "A", "D", "Ñ", "#"]
    at, seen = 0, []
    for _ in range(6):
        at = library.jump_letter(rows, at, 1)
        seen.append(at)
    assert seen == [1, 4, 5, 6, 6, 6]  # it stays at the end
    assert library.jump_letter(rows, 3, -1) == 1  # the first of this letter
    assert library.jump_letter(rows, 4, -1) == 1  # then the first of the one before
    assert library.jump_letter(rows, 1, -1) == 0


def test_the_search_goes_by_the_start_of_any_word():
    songs = [
        {"file": "1", "Artist": "Los Ángeles Negros", "Title": "Y volveré"},
        {"file": "2", "Artist": "Queen", "Title": "Ángel de la noche"},
        {"file": "3", "Artist": "Queen", "Title": "Mustapha"},
    ]
    assert [r.label for r in library.search(songs, "ange")] == [
        "Los Ángeles Negros",
        "Queen — Ángel de la noche",
    ]
    assert [r.kind for r in library.search(songs, "neg los")] == ["artist"]
    assert library.search(songs, "eles") == [] and library.search(songs, "  ") == []


def test_deleting_takes_the_empty_folders_and_nothing_else(tmp_path):
    root = tmp_path / "music"
    outside = tmp_path / "secret.mp3"
    outside.write_text("x")
    for name in ("Queen/Jazz/1.mp3", "Queen/Jazz/cover.jpg", "Queen/Opera/1.mp3", "Soda/1.mp3"):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text("x" * 10)
    (root / "Soda" / "notas.txt").write_text("x")
    (root / "link.mp3").symlink_to(outside)
    (root / "folder").symlink_to(tmp_path)
    assert music.size_of(root, ["Queen/Jazz/1.mp3", "gone.mp3"]) == 10
    bad = ["../secret.mp3", str(outside), "link.mp3", "folder/secret.mp3", "", "Queen", "gone.mp3"]
    assert music.delete(root, ["Queen/Jazz/1.mp3", "Soda/1.mp3", *bad]) == (2, len(bad))
    assert outside.exists()
    assert not (root / "Queen/Jazz").exists() and (root / "Queen/Opera/1.mp3").exists()
    assert (root / "Soda/notas.txt").exists()  # not ours: the folder stays
    assert music.delete(root, ["Queen/Opera/1.mp3"]) == (1, 0)
    assert root.exists() and not (root / "Queen").exists()
