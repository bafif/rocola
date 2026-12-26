"""Cliente MPD mínimo por socket (sin dependencias externas).

Implementa lo justo para la rocola: estado, canción actual, control de
reproducción, volumen, y listado de la biblioteca. El protocolo MPD es texto
plano: se envían comandos terminados en '\\n' y se leen líneas 'clave: valor'
hasta 'OK' o 'ACK ...'.
"""

from __future__ import annotations

import socket
from typing import Dict, List, Tuple


class MPDError(Exception):
    pass


class MPDAckError(MPDError):
    """MPD refused the command (an ACK line); the connection is still usable."""


# Biggest cover image the client downloads; a bigger one is skipped.
COVER_LIMIT = 8 * 1024 * 1024


class MPDClient:
    def __init__(self, host: str = "127.0.0.1", port: int = 6600, timeout: float = 5.0):
        self.host = host
        self.port = port
        self.timeout = timeout
        self._sock: socket.socket | None = None
        self._file = None
        self._binary_limit_set = False  # per connection, see _raise_binary_limit

    # --- conexión ---------------------------------------------------------
    @property
    def connected(self) -> bool:
        return self._sock is not None

    def connect(self) -> None:
        # The client counts as connected only after MPD's greeting: a timeout or a
        # wrong greeting must not leave a half-open socket that `connected` reports.
        sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        file = sock.makefile("rwb")
        try:
            hello = file.readline().decode("utf-8", "replace")
            if not hello.startswith("OK MPD"):
                raise MPDError(f"saludo inesperado: {hello!r}")
        except BaseException:
            file.close()
            sock.close()
            raise
        self._sock, self._file = sock, file

    def close(self) -> None:
        try:
            if self._file:
                self._file.close()
            if self._sock:
                self._sock.close()
        finally:
            self._file = None
            self._sock = None
            self._binary_limit_set = False

    # --- E/S de bajo nivel -----------------------------------------------
    def _send(self, command: str) -> List[Tuple[str, str]]:
        return self._send_binary(command)[0]

    def _send_binary(self, command: str) -> Tuple[List[Tuple[str, str]], bytes]:
        """Like _send, plus the bytes of a `binary: N` answer (albumart, readpicture).

        Any failure other than an ACK closes the connection. After a timeout or a cut
        in the middle of an answer, the rest of that answer may still arrive, and every
        later command would read the previous command's reply; a new connection starts
        clean (whoever calls reconnects).
        """
        if not self._file:
            raise MPDError("no conectado")
        try:
            return self._exchange(command)
        except MPDAckError:
            raise
        except BaseException:
            self.close()
            raise

    def _exchange(self, command: str) -> Tuple[List[Tuple[str, str]], bytes]:
        assert self._file is not None
        self._file.write((command + "\n").encode("utf-8"))
        self._file.flush()
        pairs: List[Tuple[str, str]] = []
        data = b""
        while True:
            raw = self._file.readline()
            if not raw:
                raise MPDError("conexión cerrada")
            line = raw.decode("utf-8", "replace").rstrip("\n")
            if line == "OK":
                return pairs, data
            if line.startswith("ACK"):
                raise MPDAckError(line)
            if ": " not in line:
                continue
            key, val = line.split(": ", 1)
            if key == "binary":
                # N raw bytes and a newline follow; then the usual OK.
                try:
                    size = int(val)
                except ValueError as exc:
                    raise MPDError(f"respuesta binaria inválida: {line!r}") from exc
                data = self._file.read(size)
                if len(data) < size or not self._file.readline():
                    raise MPDError("conexión cerrada")
                continue
            pairs.append((key, val))

    @staticmethod
    def _as_dict(pairs: List[Tuple[str, str]]) -> Dict[str, str]:
        return {k: v for k, v in pairs}

    def _as_objects(self, pairs: List[Tuple[str, str]], delim: str) -> List[Dict[str, str]]:
        """Agrupa pares en objetos; un nuevo 'delim' empieza un objeto."""
        objs: List[Dict[str, str]] = []
        cur: Dict[str, str] = {}
        for k, v in pairs:
            if k == delim and cur:
                objs.append(cur)
                cur = {}
            cur[k] = v
        if cur:
            objs.append(cur)
        return objs

    # --- comandos de alto nivel ------------------------------------------
    def status(self) -> Dict[str, str]:
        return self._as_dict(self._send("status"))

    def current_song(self) -> Dict[str, str]:
        return self._as_dict(self._send("currentsong"))

    def song_at(self, pos: int) -> Dict[str, str]:
        """The song at `pos` in the queue; empty when there is none (MPD answers a place past
        the end with an ACK, which can happen when the queue changed since the last status)."""
        try:
            return self._as_dict(self._send(f"playlistinfo {pos}"))
        except MPDAckError:
            return {}

    def stats(self) -> Dict[str, str]:
        """Library stats; `db_update` is the time of the last database update."""
        return self._as_dict(self._send("stats"))

    def play(self, pos: int | None = None) -> None:
        self._send(f"play {pos}" if pos is not None else "play")

    def toggle(self) -> None:
        self._send("pause")

    def stop(self) -> None:
        self._send("stop")

    def next(self) -> None:
        self._send("next")

    def previous(self) -> None:
        self._send("previous")

    def set_volume(self, vol: int) -> int:
        vol = max(0, min(100, vol))
        self._send(f"setvol {vol}")
        return vol

    def change_volume(self, delta: int) -> int:
        """The new volume."""
        try:
            cur = int(self.status().get("volume", "50"))
        except ValueError:
            cur = 50
        return self.set_volume(cur + delta)

    def update(self) -> None:
        self._send("update")

    def list_artists(self) -> List[str]:
        pairs = self._send("list artist")
        return [v for k, v in pairs if k == "Artist"]

    def list_albums(self, artist: str | None = None) -> List[str]:
        cmd = f'list album artist "{_esc(artist)}"' if artist else "list album"
        return [v for k, v in self._send(cmd) if k == "Album"]

    def find_album(self, album: str) -> List[Dict[str, str]]:
        pairs = self._send(f'find album "{_esc(album)}"')
        return self._as_objects(pairs, "file")

    def all_files(self) -> List[Dict[str, str]]:
        """Listado plano de la biblioteca (puede ser grande)."""
        pairs = self._send("listallinfo")
        return [o for o in self._as_objects(pairs, "file") if "file" in o]

    def cover_art(self, uri: str, limit: int = COVER_LIMIT) -> bytes | None:
        """The cover image of a song, as the bytes of its file (JPEG, PNG...).

        First the cover file of the song's folder (MPD's `albumart`, which looks for
        cover.png/jpg/webp), then the picture embedded in the song (`readpicture`).
        None when there is neither, when it is bigger than `limit`, or when this MPD
        does not know those commands.
        """
        self._raise_binary_limit()
        for command in ("albumart", "readpicture"):
            try:
                data = self._read_binary(command, uri, limit)
            except MPDAckError:
                continue
            if data:
                return data
        return None

    def _raise_binary_limit(self) -> None:
        """Ask for 1 MiB chunks instead of MPD's default 8 KiB: far fewer round trips
        for a big cover on slow hardware. MPD < 0.22.4 refuses it and keeps 8 KiB."""
        if self._binary_limit_set:
            return
        self._binary_limit_set = True
        try:
            self._send("binarylimit 1048576")
        except MPDAckError:
            pass

    def _read_binary(self, command: str, uri: str, limit: int) -> bytes | None:
        data = bytearray()
        while True:  # MPD sends the file in chunks; each request asks from an offset
            pairs, chunk = self._send_binary(f'{command} "{_esc(uri)}" {len(data)}')
            try:
                size = int(self._as_dict(pairs).get("size", "0"))
            except ValueError:
                return None
            if not chunk or size <= 0 or size > limit:
                return None
            data += chunk
            if len(data) >= size:
                return bytes(data)

    def clear(self) -> None:
        self._send("clear")

    def add(self, uri: str) -> None:
        self._send(f'add "{_esc(uri)}"')

    def queue(self) -> List[Dict[str, str]]:
        """The whole queue, in order; each song with its "Pos" and "Id"."""
        return [o for o in self._as_objects(self._send("playlistinfo"), "file") if "file" in o]

    def remove_id(self, song_id: str) -> None:
        self._send(f"deleteid {int(song_id)}")

    def drop_played(self, count: int) -> None:
        """Take the first `count` songs out of the queue (they already played)."""
        if count > 0:
            self._send(f"delete 0:{count}")

    def add_many(self, uris: List[str]) -> List[str]:
        """Queue several songs at the end, in order; the ids MPD gave them. A song MPD does
        not take (it was just deleted) is left out."""
        ids = []
        for uri in uris:
            try:
                ids.append(self._as_dict(self._send(f'addid "{_esc(uri)}"')).get("Id", ""))
            except MPDAckError:
                continue
        return [i for i in ids if i]

    def play_uris(self, uris: List[str]) -> int:
        """Queue songs and make sure something plays; how many were taken.

        While a song plays the new ones wait their turn (jukebox). Paused or stopped with
        songs still waiting, the music goes on from where it was, so nobody's song is jumped;
        with nothing waiting, the first of the new ones starts right away: a bare `play` would
        resume the paused song, or restart a queue that had run out from its first song.
        """
        before = self.status()
        ids = self.add_many(uris)
        if not ids or before.get("state") == "play":
            return len(ids)
        if "nextsong" in before:
            self._send("pause 0" if before.get("state") == "pause" else "play")
        else:
            self._send(f"playid {ids[0]}")
        return len(ids)

    def play_uri(self, uri: str) -> None:
        self.play_uris([uri])


def _esc(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"')
