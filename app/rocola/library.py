"""Browse the library by artist and album.

Everything is built from the one `listallinfo` listing the library scene already loads,
so browsing never sends extra commands to MPD. Pure functions, no pygame: the scene in
ui.py only draws the views built here.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field

from .i18n import t

Song = dict[str, str]


# Folders that only say "here is the music": they are never an artist.
_MUSIC_FOLDERS = {
    "musica",
    "música",
    "music",
    "canciones",
    "songs",
    "mp3",
    "audio",
    "audios",
    "pendrive",
    "muestra",
}
# "CD1", "Disc 2": a disc of an album, not an album.
_DISC_FOLDER = re.compile(r"(?i)^(cd|dis[ck]o?)\s*\d+$")
_LEADING_NUMBER = re.compile(r"^\s*(\d{1,3})(?:\s*[-._)]\s*|\s+)(?=\D)")


def _clean(name: str) -> str:
    return " ".join(name.replace("_", " ").split())


# Where the songs that are only for trying the USB stick are mounted (rocola-music-import).
SAMPLES = "Muestra/"


def is_sample(song: dict[str, str]) -> bool:
    return song.get("file", "").startswith(SAMPLES)


def without_samples(songs: list[dict[str, str]]) -> list[dict[str, str]]:
    """The library, where the sample songs go away as soon as there is one of one's own."""
    own = [s for s in songs if not is_sample(s)]
    return own or songs


def fill_in(song: Song) -> Song:
    """`song` with the artist, album and title its file does not carry, from its place.

    By the folders, "Artist/Album/01 - Title.mp3"; with a single level the folder is the
    artist. Loose files go by their name, "Artist - Title.mp3". What the file says always
    wins, and a song that says it all comes back as it is.
    """
    if song.get("Artist") and song.get("Album") and song.get("Title"):
        return song
    parts = [p for p in song.get("file", "").split("/") if p]
    if not parts:
        return song
    out = dict(song)
    folders = [p for p in parts[:-1] if _clean(p).casefold() not in _MUSIC_FOLDERS]
    while folders and _DISC_FOLDER.match(_clean(folders[-1])):
        folders.pop()
    stem = parts[-1].rsplit(".", 1)[0] if "." in parts[-1] else parts[-1]
    name = _clean(stem)
    number = _LEADING_NUMBER.match(name)
    title = name[number.end() :] if number else name
    artist = song.get("Artist") or song.get("AlbumArtist") or ""
    if folders:
        artist = artist or _clean(folders[0])
        if len(folders) > 1:
            out.setdefault("Album", _clean(folders[-1]))
    if " - " in title:  # "Artist - Title", or the artist repeated in front of the title
        first, rest = (x.strip() for x in title.split(" - ", 1))
        if not artist or first.casefold() == artist.casefold():
            artist, title = artist or first, rest
    if artist and not out.get("Artist"):
        out["Artist"] = artist
    if not out.get("Title"):
        out["Title"] = title or name
    if number and not out.get("Track"):
        out["Track"] = number.group(1)
    return out


def artist_of(song: Song) -> str:
    """Grouping artist: AlbumArtist keeps a compilation together, else Artist."""
    return (song.get("AlbumArtist") or song.get("Artist") or "").strip()


def album_of(song: Song) -> str:
    return (song.get("Album") or "").strip()


def _number(value: str | None) -> int:
    """Leading number of a Track/Disc tag ("3", "3/12", "03"); 0 when there is none."""
    match = re.match(r"\s*(\d+)", value or "")
    return int(match.group(1)) if match else 0


def _year(song: Song) -> int:
    match = re.match(r"\s*(\d{4})", song.get("Date") or "")
    return int(match.group(1)) if match else 0


def _name_order(name: str) -> tuple[bool, str]:
    return (name == "", name.casefold())  # untagged groups go last


def _group(songs: Iterable[Song], key) -> dict[str, list[Song]]:
    groups: dict[str, list[Song]] = {}
    for song in songs:
        groups.setdefault(key(song), []).append(song)
    return groups


def by_artist(songs: Iterable[Song]) -> list[tuple[str, list[Song]]]:
    """(artist, songs) pairs sorted by name, case-insensitively; untagged last."""
    return sorted(_group(songs, artist_of).items(), key=lambda kv: _name_order(kv[0]))


def by_album(songs: Iterable[Song]) -> list[tuple[str, list[Song]]]:
    """(album, tracks) pairs, oldest first (by Date), then by name; untagged last."""

    def order(item: tuple[str, list[Song]]):
        name, tracks = item
        years = [y for y in map(_year, tracks) if y]
        return (name == "", min(years) if years else 9999, name.casefold())

    albums = sorted(_group(songs, album_of).items(), key=order)
    return [(name, tracks_in_order(tracks)) for name, tracks in albums]


def tracks_in_order(songs: Iterable[Song]) -> list[Song]:
    def order(song: Song):
        return (_number(song.get("Disc")), _number(song.get("Track")), song.get("file", ""))

    return sorted(songs, key=order)


def _title(song: Song) -> str:
    path = song.get("file", "")
    return song.get("Title") or (path.rsplit("/", 1)[-1] if path else t("library.unknown_song"))


def song_label(song: Song) -> str:
    """The "Artist — Title" label, for lists that mix artists."""
    artist = song.get("Artist")
    return f"{artist} — {_title(song)}" if artist else _title(song)


def track_label(song: Song, album_artist: str) -> str:
    """The "07  Title" label inside an album; the artist only when it is not the album's."""
    title = _title(song)
    artist = song.get("Artist")
    if artist and artist != album_artist:
        title = f"{artist} — {title}"
    number = _number(song.get("Track"))
    return f"{number:02d}  {title}" if number else title


# Cards that do something with a whole record instead of opening it or playing one song.
ACTIONS = ("play", "mix")


@dataclass
class Row:
    """One line of a view: a folder to open (kind + songs) or a song to play."""

    label: str
    kind: str = (
        "song"  # "song", "all", "artist", "album"; "play" and "mix" send `songs` all at once
    )
    songs: list[Song] = field(default_factory=list)
    song: Song | None = None
    name: str | None = None  # the tag behind an artist or album label ("" when untagged)
    whole: bool = False  # "all" of one artist: small enough to offer playing it all

    @property
    def key(self) -> tuple[str, str]:
        # By tag, not by label: the labels of "all" rows and untagged folders change
        # with the language, and reopen() must still find them after a switch.
        if self.kind in ("all", *ACTIONS):
            return (self.kind, "")
        return (self.kind, self.label if self.name is None else self.name)

    @property
    def is_folder(self) -> bool:
        return self.kind in ("all", "artist", "album")


@dataclass
class View:
    title: str  # shown in the breadcrumb; "" for the root
    rows: list[Row]
    key: tuple[str, str] | None = None  # the row that opened it (None for the root)
    index: int = 0
    top: int = 0

    @property
    def in_order(self) -> bool:
        """The names go from A to Z, so jumping to the next letter makes sense."""
        return any(row.kind == "artist" for row in self.rows)


def _song_rows(songs: Iterable[Song]) -> list[Row]:
    return [Row(song_label(s), song=s) for s in songs]


def _track_rows(tracks: Iterable[Song]) -> list[Row]:
    return [Row(track_label(s, artist_of(s)), song=s) for s in tracks]


def _whole(rows: list[Row], songs: list[Song]) -> tuple[list[Row], int]:
    """`rows` after the two cards that send all of `songs`, and where the cursor starts: on the
    first song, so pressing twice by accident never sends the whole record."""
    if len(songs) < 2:
        return rows, 0
    cards = [Row(t(f"library.{kind}"), kind, songs) for kind in ACTIONS]
    return cards + rows, len(cards)


def root_view(songs: list[Song]) -> View:
    """Artists, with "All songs" first. A library with one artist (or none
    tagged) stays the flat list of songs, in MPD's order."""
    artists = by_artist(songs)
    if len(artists) <= 1:
        return View("", _song_rows(songs))
    rows = [Row(t("library.all_songs"), "all", list(songs))]
    rows += [
        Row(name or t("library.unknown_artist"), "artist", tracks, name=name)
        for name, tracks in artists
    ]
    return View("", rows)


def open_row(row: Row) -> View:
    """The view a folder row opens. An artist with a single album opens that album."""
    if row.kind == "all":
        if not row.whole:
            return View(row.label, _song_rows(row.songs), row.key)
        rows, first = _whole(_song_rows(row.songs), row.songs)
        return View(row.label, rows, row.key, first)
    if row.kind == "artist":
        albums = by_album(row.songs)
        if len(albums) == 1:
            name, tracks = albums[0]
            title = f"{row.label} / {name or t('library.unknown_album')}"
            rows, first = _whole(_track_rows(tracks), tracks)
            return View(title, rows, row.key, first)
        everything = [s for _name, tracks in albums for s in tracks]
        rows = [Row(t("library.all_by", artist=row.label), "all", everything, whole=True)]
        rows += [
            Row(name or t("library.unknown_album"), "album", tracks, name=name)
            for name, tracks in albums
        ]
        return View(row.label, rows, row.key)
    rows, first = _whole(_track_rows(row.songs), row.songs)  # album: already in order
    return View(row.label, rows, row.key, first)


def initial(name: str) -> str:
    """The letter a name goes under: without its accent, "#" for anything but a letter."""
    for char in name.strip():
        if char.casefold() == "ñ":
            return "Ñ"
        plain = unicodedata.normalize("NFD", char)[0].upper()
        return plain if plain.isalpha() else "#"
    return "#"


def jump_letter(rows: list[Row], index: int, delta: int) -> int:
    """The first card of the next letter; backwards, the first of this one and then of the one
    before. It stays at the ends instead of going around."""
    if not rows:
        return 0
    letters = [None if r.kind == "all" else initial(r.label) for r in rows]
    if delta > 0:
        return next((i for i in range(index, len(rows)) if letters[i] != letters[index]), index)
    start = index
    while start > 0 and letters[start - 1] == letters[index]:
        start -= 1
    if start < index or start == 0:
        return start
    start -= 1
    while start > 0 and letters[start - 1] == letters[start]:
        start -= 1
    return start


def fold(text: str) -> str:
    """`text` as the search compares it: no accents, no capitals, only letters and numbers."""
    plain = unicodedata.normalize("NFD", text.casefold())
    kept = "".join(c if c.isalnum() else " " for c in plain if not unicodedata.combining(c))
    return " ".join(kept.split())


def search(songs: list[Song], text: str, limit: int = 60) -> list[Row]:
    """Artists and then songs with a word that starts with each word of `text`."""
    words = fold(text).split()
    if not words:
        return []

    def matches(name: str) -> bool:
        have = fold(name).split()
        return all(any(h.startswith(w) for h in have) for w in words)

    rows = [
        Row(name, "artist", tracks, name=name)
        for name, tracks in by_artist(songs)
        if name and matches(name)
    ]
    for song in songs:
        if len(rows) >= limit:
            break
        if matches(_title(song)):
            rows.append(Row(song_label(song), song=song))
    return rows[:limit]


# The letters of the codes: no I and no O, which read as 1 and 0 on a title card.
CODE_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ"


def code(index: int, per_page: int) -> str:
    """The code on the card at `index` of a list shown `per_page` cards at a time.

    The letter is the page (A, B… Z, then AA, AB…) and the number the place on it, from 1:
    with 10 a page the eleventh card is B1. It comes from the order of the list and is not
    saved anywhere, so it changes with the kind of display (10, 8 or 6 cards a page).
    """
    page, place = divmod(index, max(1, per_page))
    letters = ""
    page += 1
    while page:  # bijective base 24: A…Z, AA, AB…
        page, rest = divmod(page - 1, len(CODE_LETTERS))
        letters = CODE_LETTERS[rest] + letters
    return f"{letters}{place + 1}"


def flip_page(index: int, count: int, per_page: int, delta: int) -> int:
    """The index `delta` pages away, at the same place on the page; it wraps around the list
    and lands on the last card when the page it reaches is shorter."""
    if count <= 0:
        return 0
    per_page = max(1, per_page)
    pages = -(-count // per_page)
    page, place = divmod(index, per_page)
    page = (page + delta) % pages
    return min(page * per_page + place, count - 1)


def card_text(row: Row) -> tuple[str, str]:
    """What a card says: a song's title and artist, or a folder's name and how many songs."""
    if row.is_folder or row.kind in ACTIONS:
        n = len(row.songs)
        return row.label, t("library.one_song") if n == 1 else t("library.songs", n=n)
    song = row.song or {}
    return _title(song), (song.get("Artist") or "").strip()


def reopen(songs: list[Song], path: list[View]) -> list[View]:
    """Rebuild a stack of views over a reloaded library, keeping the user's place.

    Each level is reopened by the key of the row that opened it; where that row is
    gone, the stack stops there. Selections are kept, clamped to the new lengths.
    """
    stack = [root_view(songs)]
    for old in path:
        view = stack[-1]
        if old.key is not None:
            row = next((r for r in view.rows if r.key == old.key), None)
            if row is None:
                break
            view = open_row(row)
            stack.append(view)
        view.index = min(old.index, max(0, len(view.rows) - 1))
        view.top = min(old.top, view.index)
    return stack
