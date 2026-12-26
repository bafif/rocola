#!/usr/bin/env python3
"""Rocola for your computer (Windows and Linux): makes the USB stick, puts music and keys on it,
and installs a jukebox over the network.

    python3 rocola_pc.py          a window
    python3 rocola_pc.py --tui    the same, in a terminal

One file and nothing to install: Python 3.9 or later, with its own library. The window needs
tkinter (package python3-tk on Debian and Ubuntu, tk on Arch); without it, the terminal opens.

Writing a stick: the ISO goes to the start of it, and the rest becomes a FAT32 partition called
ROCOLA_DATA with the folders «Música» and «claves». Everything is written straight to the disk,
in order, and the ISO is read back to check it. Only USB sticks and SD cards are offered, never
the disk the computer runs from, and one that has something inside is only erased after typing
its name.
"""

from __future__ import annotations

import argparse
import array
import binascii
import contextlib
import hashlib
import json
import locale
import os
import queue
import re
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
import uuid
from dataclasses import dataclass, field
from pathlib import Path

VERSION = "0.2.0"
WINDOWS = os.name == "nt"
RELEASES = "https://api.github.com/repos/bafif/rocola/releases?per_page=10"
SECTOR = 512
CHUNK = 1 << 20
LABEL = "ROCOLA_DATA"
MUSIC, KEYS = "Música", "claves"
AUDIO = (".mp3", ".flac", ".ogg", ".m4a", ".wav", ".opus", ".aac")
EMPTY = 200_000_000  # a formatted stick has a little of its own
BEACON_PORT = 47377
DISK_ID = re.compile(r"[0-9a-f]{16}")

# --- texts ---------------------------------------------------------------------------------

TEXTS = {
    "title": ("Rocola para tu computadora", "Rocola for your computer"),
    "home": ("¿Qué querés hacer?", "What do you want to do?"),
    "home.stick": ("Preparar un pendrive con la rocola", "Make a USB stick with the jukebox"),
    "home.stick_d": (
        "Baja la rocola, la graba y le pone tu música.",
        "Downloads the jukebox, writes it and adds your music.",
    ),
    "home.add": ("Ponerle música o claves a un pendrive", "Put music or keys on a USB stick"),
    "home.add_d": (
        "A uno cualquiera o al de la rocola. No borra nada.",
        "On any stick, or on the jukebox's. Nothing is erased.",
    ),
    "home.net": ("Instalar una rocola por la red", "Install a jukebox over the network"),
    "home.net_d": (
        "En una PC que ya arrancó con el pendrive.",
        "On a PC that already started from the stick.",
    ),
    "quit": ("Salir", "Quit"),
    "back": ("Atrás", "Back"),
    "next": ("Seguir", "Next"),
    "again": ("Buscar de nuevo", "Look again"),
    "cancel": ("Cancelar", "Cancel"),
    "yes": ("Sí", "Yes"),
    "no": ("No", "No"),
    "iso": ("¿Qué rocola va en el pendrive?", "Which jukebox goes on the stick?"),
    "iso.latest": ("La última: {tag} ({size})", "The latest: {tag} ({size})"),
    "iso.none": (
        "No pude ver cuál es la última. Revisá internet o usá un ISO que ya tengas.",
        "I could not see which is the latest. Check the internet or use an ISO you have.",
    ),
    "iso.file": ("Un ISO que ya bajé…", "An ISO I already have…"),
    "iso.path": ("Ruta del ISO:", "Path of the ISO:"),
    "iso.bad": (
        "Ese archivo no es un ISO de la rocola.",
        "That file is not an ISO of the jukebox.",
    ),
    "music": ("¿Con qué música?", "With which music?"),
    "music.none": ("Ninguna por ahora.", "None for now."),
    "music.add": ("Sumar una carpeta…", "Add a folder…"),
    "music.clear": ("Sacar todas", "Take them all out"),
    "music.path": (
        "Carpeta con música (vacío para seguir):",
        "Folder with music (empty to go on):",
    ),
    "music.found": ("{n} canciones · {size}", "{n} songs · {size}"),
    "music.no_folder": ("Esa carpeta no existe.", "That folder does not exist."),
    "keys": (
        "¿Querés poder entrar a la rocola por la red?",
        "Do you want to enter the jukebox over the network?",
    ),
    "keys.d": (
        "Con una clave podés instalarla o arreglarla desde esta computadora. Sin claves, "
        "nadie puede entrar.",
        "With a key you can install it or fix it from this computer. With no keys, nobody "
        "can enter.",
    ),
    "keys.new": ("Crear una clave para esta computadora", "Make a key for this computer"),
    "keys.failed": (
        "No se pudo crear la clave: falta OpenSSH.",
        "The key could not be made: OpenSSH is missing.",
    ),
    "disk": ("¿En qué pendrive?", "On which stick?"),
    "disk.d": (
        "Solo aparecen pendrives y tarjetas. El disco de esta computadora no se toca.",
        "Only sticks and cards are listed. The disk of this computer is not touched.",
    ),
    "disk.none": ("No hay ningún pendrive enchufado.", "There is no USB stick plugged in."),
    "disk.small": ("no entra", "too small"),
    "disk.small_d": ("Hace falta uno de {size} o más.", "One of {size} or more is needed."),
    "empty": ("vacío", "empty"),
    "used": ("{size} ocupados", "{size} used"),
    "erase": ("Se borra todo lo que hay adentro", "Everything inside is erased"),
    "erase.type": (
        "Para borrarlo escribí su nombre: {name}",
        "To erase it, type its name: {name}",
    ),
    "erase.empty": (
        "Está vacío: no se pierde nada.",
        "It is empty: nothing is lost.",
    ),
    "erase.go": ("Borrar y grabar", "Erase and write"),
    "erase.no": ("Ese no es el nombre.", "That is not the name."),
    "write.go": ("Grabar", "Write"),
    "step.download": ("Bajando la rocola", "Downloading the jukebox"),
    "step.permission": (
        "Tu sistema va a pedirte la contraseña",
        "Your system will ask for your password",
    ),
    "step.iso": ("Grabando la rocola", "Writing the jukebox"),
    "step.music": ("Copiando la música", "Copying the music"),
    "step.verify": ("Comprobando lo grabado", "Checking what was written"),
    "step.copy": ("Copiando", "Copying"),
    "dont": ("No saques el pendrive", "Do not pull the stick out"),
    "done": ("El pendrive está listo", "The stick is ready"),
    "done.d": (
        "Sacalo, enchufalo en la PC de la rocola y prendela.",
        "Pull it out, plug it into the jukebox's PC and turn it on.",
    ),
    "added": ("Listo", "Done"),
    "added.d": (
        "{n} archivos copiados, {same} ya estaban. Ya podés expulsarlo.",
        "{n} files copied, {same} were there already. You can eject it now.",
    ),
    "skipped": (
        "{n} canciones no entraron o no se pudieron leer.",
        "{n} songs did not fit or could not be read.",
    ),
    "failed": ("No se pudo terminar", "It could not be finished"),
    "err.permission": (
        "No diste permiso para escribir en el pendrive.",
        "You did not allow writing to the stick.",
    ),
    "err.inside": (
        "{path} está adentro de ese pendrive, y grabarlo lo borra todo. Copiá antes eso a esta "
        "computadora, o usá otro pendrive.",
        "{path} is on that same stick, and writing it erases everything. Copy it to this computer "
        "first, or use another stick.",
    ),
    "err.changed": (
        "El pendrive elegido ya no es el mismo. Elegilo de nuevo.",
        "The chosen stick is not the same any more. Choose it again.",
    ),
    "err.hash": (
        "Lo que bajó no coincide con lo publicado. Probá de nuevo.",
        "What was downloaded does not match what was published. Try again.",
    ),
    "err.verify": (
        "Lo grabado no se lee igual: el pendrive está fallando. Usá otro.",
        "What was written reads back different: the stick is failing. Use another one.",
    ),
    "err.busy": (
        "Otro programa está usando el pendrive. Cerralo y probá de nuevo.",
        "Another program is using the stick. Close it and try again.",
    ),
    "err.room": ("No hay lugar para la música.", "There is no room for the music."),
    "err.sector": (
        "Este pendrive usa sectores de {n} bytes y el ISO necesita 512. Usá otro.",
        "This stick has sectors of {n} bytes and the ISO needs 512. Use another one.",
    ),
    "volume": ("¿A qué pendrive?", "Which stick?"),
    "volume.none": (
        "No encontré ningún pendrive abierto. Enchufalo y abrilo una vez en tu explorador.",
        "I found no open stick. Plug it in and open it once in your file manager.",
    ),
    "nothing": ("No elegiste música ni claves.", "You chose neither music nor keys."),
    "net": ("Rocolas en esta red", "Jukeboxes on this network"),
    "net.looking": ("Buscando…", "Looking…"),
    "net.none": (
        "No apareció ninguna. Tiene que estar prendida, en esta misma red y con la clave de "
        "esta computadora en su pendrive.",
        "None showed up. It has to be on, on this same network, with the key of this computer "
        "on its stick.",
    ),
    "net.manual": ("Escribir la dirección…", "Type the address…"),
    "net.address": (
        "Dirección (está en Información de la rocola):",
        "Address (it is in the jukebox's Information):",
    ),
    "net.bad": ("Eso no es una dirección.", "That is not an address."),
    "net.live": ("desde el pendrive", "from the stick"),
    "net.installed": ("instalada", "installed"),
    "net.ring": ("Hacer sonar", "Make it sound"),
    "net.ringing": ("Está sonando", "It is sounding"),
    "net.install": ("Instalar en su disco…", "Install to its disk…"),
    "net.not_live": (
        "Esta ya está instalada. Para actualizarla, prendela con el pendrive nuevo.",
        "This one is installed. To update it, start it from the new stick.",
    ),
    "net.no_ssh": (
        "Falta el cliente OpenSSH. En Windows: Configuración, Características opcionales.",
        "The OpenSSH client is missing. On Windows: Settings, Optional features.",
    ),
    "net.refused": (
        "La rocola no aceptó la clave de esta computadora o no contesta.",
        "The jukebox did not accept the key of this computer, or does not answer.",
    ),
    "net.disk": ("¿En qué disco de la rocola?", "On which disk of the jukebox?"),
    "net.no_disks": ("No tiene discos además del pendrive.", "It has no disks besides the stick."),
    "net.mode": (
        "En ese disco ya hay una rocola {version}, con {n} canciones",
        "There is a jukebox {version} on that disk, with {n} songs",
    ),
    "net.update": (
        "Actualizar: conserva la música y los ajustes",
        "Update: keeps the music and the settings",
    ),
    "net.new": ("Instalar de cero: borra todo", "Install from scratch: erases everything"),
    "net.songs": (
        "¿Llevar también la música que se le cargó mientras se probaba?",
        "Take the music loaded while trying it too?",
    ),
    "net.go": ("Instalar", "Install"),
    "net.installing": ("Instalando en {name}", "Installing on {name}"),
    "net.keep_on": ("No apagues la rocola", "Do not turn the jukebox off"),
    "net.done": ("La rocola quedó instalada", "The jukebox is installed"),
    "net.done_d": (
        "Sacale el pendrive y reiniciala.",
        "Take its stick out and restart it.",
    ),
    "net.reboot": ("Reiniciarla", "Restart it"),
    "net.lost": (
        "Perdí la conexión. Mirá la pantalla de la rocola: ella sigue sola.",
        "The connection was lost. Look at the jukebox's screen: it goes on by itself.",
    ),
    "tui.keys": (
        "Flechas para mover, Enter para elegir, Esc para volver",
        "Arrows to move, Enter to choose, Esc to go back",
    ),
    "tui.mark": ("Espacio para marcar, Enter para seguir", "Space to mark, Enter to go on"),
    "tui.enter": ("Enter para seguir", "Enter to go on"),
}
_lang = 0


def guess_language() -> str:
    names = [os.environ.get(k, "") for k in ("LC_ALL", "LC_MESSAGES", "LANG")]
    if WINDOWS:
        with contextlib.suppress(Exception):
            import ctypes

            number = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            names = [locale.windows_locale.get(number, "")]
    first = next((n for n in names if n), "")
    return "es" if first.lower().startswith("es") else "en"


def set_language(code: str) -> None:
    global _lang
    _lang = 0 if code == "es" else 1


def t(key: str, **values) -> str:
    return TEXTS[key][_lang].format(**values)


def human(size: float) -> str:
    """Sizes as the makers of disks count them: "16 GB", "5,6 GB"."""
    if size >= 1e9:
        text = f"{size / 1e9:.1f}" if size < 1e10 else f"{size / 1e9:.0f}"
        unit = "GB"
    else:
        text, unit = f"{size / 1e6:.0f}", "MB"
    text = text[:-2] if text.endswith(".0") else text
    return f"{text.replace('.', ',') if _lang == 0 else text} {unit}"


class Failure(Exception):
    """Something to tell the user, already in words."""


# --- the ISO ---------------------------------------------------------------------------------


def request(url: str):
    return urllib.request.Request(url, headers={"User-Agent": "rocola-pc"})


def latest() -> dict | None:
    """The newest release that has an ISO: {tag, url, size, sha256, name}."""
    try:
        with urllib.request.urlopen(request(RELEASES), timeout=15) as answer:
            releases = json.load(answer)
    except (OSError, ValueError):
        return None
    for release in releases:
        for asset in release.get("assets", []):
            digest = asset.get("digest") or ""
            if asset["name"].endswith(".iso") and digest.startswith("sha256:"):
                return {
                    "tag": release["tag_name"],
                    "name": os.path.basename(asset["name"]),
                    "url": asset["browser_download_url"],
                    "size": asset["size"],
                    "sha256": digest[7:],
                }
    return None


def own_folder(kind: str) -> Path:
    """Where the program keeps its things: "cache" for the ISO, "config" for its key."""
    if WINDOWS:
        root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local")
        return root / "Rocola"
    var, short = {"cache": ("XDG_CACHE_HOME", ".cache"), "config": ("XDG_CONFIG_HOME", ".config")}[
        kind
    ]
    return Path(os.environ.get(var) or Path.home() / short) / "rocola"


def sha256_of(path: Path, report=lambda part: None) -> str:
    total, done, digest = path.stat().st_size or 1, 0, hashlib.sha256()
    with open(path, "rb") as src:
        while block := src.read(CHUNK):
            digest.update(block)
            done += len(block)
            report(done / total)
    return digest.hexdigest()


def download(release: dict, report) -> Path:
    """The ISO of a release, checked against its published hash. Kept for the next time."""
    folder = own_folder("cache")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / release["name"]
    whole = path.is_file() and path.stat().st_size == release["size"]
    if whole and sha256_of(path) == release["sha256"]:
        return path
    part, digest, done = path.with_name(path.name + ".part"), hashlib.sha256(), 0
    with (
        urllib.request.urlopen(request(release["url"]), timeout=60) as src,
        open(part, "wb") as out,
    ):
        while block := src.read(CHUNK):
            out.write(block)
            digest.update(block)
            done += len(block)
            report(done / release["size"])
    if digest.hexdigest() != release["sha256"]:
        part.unlink()
        raise Failure(t("err.hash"))
    os.replace(part, path)
    return path


def check_iso(path: Path) -> bool:
    """An ISO of the jukebox: its volume name, and a partition table that can be extended."""
    try:
        with open(path, "rb") as src:
            head = src.read(64 * SECTOR)
            src.seek(32768)
            volume = src.read(2048)
    except OSError:
        return False
    named = volume[1:6] == b"CD001" and volume[40:72].strip() == b"ROCOLA"
    return named and head[SECTOR : SECTOR + 8] == b"EFI PART"


# --- partition table -------------------------------------------------------------------------

BASIC_DATA = uuid.UUID("ebd0a0a2-b9e5-4433-87c0-68b6b72699c7").bytes_le
HIDDEN = 1 << 62 | 1 << 63  # Windows gives it no letter
ALIGN = 2048  # sectors


def crc(data: bytes) -> int:
    return binascii.crc32(data) & 0xFFFFFFFF


def crc_header(header: bytes) -> bytes:
    size = struct.unpack_from("<I", header, 12)[0]
    out = bytearray(header)
    struct.pack_into("<I", out, 16, 0)
    struct.pack_into("<I", out, 16, crc(bytes(out[:size])))
    return bytes(out)


def extend_table(head: bytes, disk_sectors: int, iso_sectors: int):
    """The ISO's partition table, stretched to the whole disk and with the data partition.

    Gives (the new start of the disk, the backup table and where it goes, first sector and
    number of sectors of the data partition). The start keeps everything else as it was."""
    out = bytearray(head)
    header = bytearray(head[SECTOR : 2 * SECTOR])
    if header[:8] != b"EFI PART":
        raise Failure(t("iso.bad"))
    at, count, each = struct.unpack_from("<QII", header, 72)
    table = bytearray(head[at * SECTOR : at * SECTOR + count * each])
    if len(table) != count * each:
        raise Failure(t("iso.bad"))
    table_sectors = -(-len(table) // SECTOR)
    last_usable = disk_sectors - 2 - table_sectors
    first = -(-iso_sectors // ALIGN) * ALIGN
    sectors = (last_usable + 1 - first) // ALIGN * ALIGN
    free = None
    for i in range(count):
        entry = i * each
        kind = bytes(table[entry : entry + 16])
        if not any(kind):
            free = entry if free is None else free
        elif kind == BASIC_DATA:  # the gaps of the hybrid ISO: nothing to open there
            flags = struct.unpack_from("<Q", table, entry + 48)[0]
            struct.pack_into("<Q", table, entry + 48, flags | HIDDEN)
    if sectors < 64 * ALIGN or free is None:
        first = sectors = 0
    else:
        table[free : free + each] = bytes(each)
        table[free : free + 32] = BASIC_DATA + uuid.uuid4().bytes_le
        struct.pack_into("<QQQ", table, free + 32, first, first + sectors - 1, 0)
        table[free + 56 : free + 56 + 2 * len(LABEL)] = LABEL.encode("utf-16-le")
    struct.pack_into("<QQ", header, 24, 1, disk_sectors - 1)
    struct.pack_into("<Q", header, 48, last_usable)
    struct.pack_into("<I", header, 88, crc(bytes(table)))
    out[SECTOR : 2 * SECTOR] = crc_header(header)
    out[at * SECTOR : at * SECTOR + len(table)] = table
    struct.pack_into("<I", out, 446 + 12, min(disk_sectors - 1, 0xFFFFFFFF))  # protective MBR
    struct.pack_into("<QQ", header, 24, disk_sectors - 1, 1)
    struct.pack_into("<Q", header, 72, disk_sectors - 1 - table_sectors)
    backup = bytes(table).ljust(table_sectors * SECTOR, b"\0") + crc_header(header)
    return bytes(out), (disk_sectors - 1 - table_sectors, backup), first, sectors


# --- a FAT32 partition, written in one pass ----------------------------------------------------


@dataclass
class Source:
    """A file to put on the stick: from the disk, or the bytes themselves."""

    size: int
    path: str = ""
    data: bytes = b""
    mtime: float = 0.0


def clean_name(name: str) -> str:
    """A name FAT32 takes."""
    name = re.sub(r'[\x00-\x1f\\/:*?"<>|]', "_", name).rstrip(". ") or "_"
    stem, dot, ext = name.rpartition(".")
    if len(name) > 200:
        name = f"{stem[: 199 - len(ext)]}.{ext}" if dot and len(ext) < 10 else name[:200]
    return name


def put(tree: dict, folders: list[str], name: str, source: Source) -> None:
    """Add a file to a tree of folders; a name that is taken (FAT ignores case) gets a number."""

    def same(where: dict, wanted: str) -> str | None:
        return next((k for k in where if k.casefold() == wanted.casefold()), None)

    for folder in map(clean_name, folders):
        tree = tree.setdefault(same(tree, folder) or folder, {})
    name = clean_name(name)
    stem, dot, ext = name.rpartition(".")
    number = 2
    wanted = name
    while same(tree, wanted):
        wanted = f"{stem} ({number}).{ext}" if dot else f"{name} ({number})"
        number += 1
    tree[wanted] = source


def songs_in(folders: list[str]):
    """(folders, name, path, size, mtime) of every song in the chosen folders."""
    for root in map(Path, folders):
        for where, inside, files in os.walk(root):
            inside.sort()
            for name in sorted(files):
                if not name.lower().endswith(AUDIO) or name.startswith("._"):
                    continue
                path = os.path.join(where, name)
                with contextlib.suppress(OSError):
                    info = os.stat(path)
                    under = [root.name or MUSIC, *Path(where).relative_to(root).parts]
                    yield under, name, path, info.st_size, info.st_mtime


class Fat32:
    """The bytes of a FAT32 partition with a tree of files inside, from start to end. Each file
    takes clusters in a row, so nothing has to be read back or remembered."""

    BIGGEST = (1 << 32) - 1

    def __init__(self, sectors: int, hidden: int = 0):
        self.sectors, self.hidden = sectors, hidden
        size = sectors * SECTOR
        per = 64 if size > 32 << 30 else 32 if size > 16 << 30 else 16 if size > 8 << 30 else 8
        while per > 1 and sectors // per < 70000:
            per //= 2
        self.per = per  # sectors per cluster
        self.fat_sectors = -(-(sectors // per + 2) * 4 // SECTOR)
        reserved = 32
        self.reserved = reserved + -(reserved + 2 * self.fat_sectors) % ALIGN
        self.data = self.reserved + 2 * self.fat_sectors
        self.clusters = (sectors - self.data) // per
        self.cluster = per * SECTOR
        self.skipped: list[str] = []
        self.chains: list[int] = []  # length in clusters of each thing, in order
        self.order: list[tuple] = []
        self.next = 2

    def need(self, size: int) -> int:
        return -(-size // self.cluster)

    def fit(self, songs, tree: dict) -> dict:
        """Put in the tree as many songs as there is room for."""
        left = self.clusters - 64
        for folders, name, path, size, mtime in songs:
            # its clusters, plus its share of the folder it is listed in
            takes = self.need(size) + 1
            if takes > left or size > self.BIGGEST:
                self.skipped.append(path)
                continue
            left -= takes
            put(tree.setdefault(MUSIC, {}), folders, name, Source(size, path, b"", mtime))
        return tree

    def plan(self, tree: dict) -> None:
        self._folder(tree, 0, True)
        if self.next - 2 > self.clusters:
            raise Failure(t("err.room"))

    def _take(self, clusters: int) -> int:
        first = self.next
        self.next += clusters
        self.chains.append(clusters)
        return first

    @staticmethod
    def _entry(short: bytes, kind: int, first: int, size: int, mtime: float) -> bytes:
        now = time.localtime(mtime or time.time())
        year = min(max(now.tm_year - 1980, 0), 127)
        day = year << 9 | now.tm_mon << 5 | now.tm_mday
        clock = now.tm_hour << 11 | now.tm_min << 5 | min(now.tm_sec, 59) // 2
        return struct.pack(
            "<11sBBBHHHHHHHI",
            *(short, kind, 0, 0, clock, day, day, first >> 16, clock, day, first & 0xFFFF, size),
        )

    @staticmethod
    def _long(name: str, short: bytes) -> bytes:
        """The entries with the real name, which go before the short one."""
        check = 0
        for byte in short:
            check = ((check & 1) << 7 | check >> 1) + byte & 0xFF
        raw = name.encode("utf-16-le", "replace")
        if len(raw) % 26:
            raw += b"\0\0"
            raw += b"\xff" * (-len(raw) % 26)
        parts = [raw[i : i + 26] for i in range(0, len(raw), 26)]
        out = b""
        for i in range(len(parts), 0, -1):
            part, last = parts[i - 1], 0x40 if i == len(parts) else 0
            out += struct.pack(
                "<B10sBBB12sH4s", i | last, part[:10], 0x0F, 0, check, part[10:22], 0, part[22:]
            )
        return out

    @staticmethod
    def _short(name: str, number: int) -> bytes:
        stem, dot, ext = name.rpartition(".")
        if not dot:
            stem, ext = name, ""
        plain = [re.sub(r"[^A-Z0-9]", "", x.upper()) for x in (stem, ext)]
        tail = f"~{number}"
        return (plain[0][: 8 - len(tail)] + tail).ljust(8).encode() + plain[1][:3].ljust(3).encode()

    def _folder(self, tree: dict, parent: int, root: bool = False) -> int:
        length = 32 if root else 64  # the volume's name, or "." and ".."
        for name in tree:
            length += 32 + 32 * -(-len(name.encode("utf-16-le", "replace")) // 26)
        first = self._take(max(1, self.need(length)))
        slot = len(self.order)
        self.order.append(())  # keeps its place: its clusters go before those of what it has
        if root:
            text = self._entry(LABEL.ljust(11).encode(), 0x08, 0, 0, 0)
        else:
            text = self._entry(b".".ljust(11), 0x10, first, 0, 0)
            text += self._entry(b"..".ljust(11), 0x10, parent, 0, 0)
        for number, (name, what) in enumerate(tree.items(), 1):
            short = self._short(name, number)
            text += self._long(name, short)
            if isinstance(what, dict):
                inside = self._folder(what, 0 if root else first)
                text += self._entry(short, 0x10, inside, 0, 0)
            else:
                start = self._take(self.need(what.size)) if what.size else 0
                if what.size:
                    self.order.append(("file", what))
                text += self._entry(short, 0x20, start, what.size, what.mtime)
        self.order[slot] = ("folder", text)
        return first

    def _boot(self) -> bytes:
        number = struct.unpack("<I", os.urandom(4))[0]
        sector = struct.pack(
            "<3s8sHBHBHHBHHHIIIHHIHH12sBBBI11s8s",
            *(b"\xeb\x58\x90", b"MSWIN4.1", SECTOR, self.per, self.reserved, 2, 0, 0, 0xF8, 0),
            *(63, 255, self.hidden & 0xFFFFFFFF, self.sectors, self.fat_sectors, 0, 0, 2, 1, 6),
            *(bytes(12), 0x80, 0, 0x29, number, LABEL.ljust(11).encode(), b"FAT32   "),
        )
        info = struct.pack(
            "<I480sIII12sI",
            0x41615252,
            bytes(480),
            0x61417272,
            *(self.clusters - (self.next - 2), self.next, bytes(12), 0xAA550000),
        )
        start = sector.ljust(510, b"\0") + b"\x55\xaa" + info
        start = start.ljust(6 * SECTOR, b"\0") + start
        return start.ljust(self.reserved * SECTOR, b"\0")

    def _table(self) -> bytes:
        fat = array.array("I", [0x0FFFFFF8, 0x0FFFFFFF])
        if fat.itemsize != 4:  # pragma: no cover
            raise Failure("array")
        for length in self.chains:
            fat.extend(range(len(fat) + 1, len(fat) + length))
            fat.append(0x0FFFFFFF)
        if sys.byteorder == "big":  # pragma: no cover
            fat.byteswap()
        return fat.tobytes()

    @property
    def used(self) -> int:
        """Bytes that have to be written: up to the last cluster in use."""
        return (self.data + (self.next - 2) * self.per) * SECTOR

    def blocks(self):
        """The partition's bytes, in blocks of whole sectors, up to the last one that matters."""
        yield self._boot()
        table = self._table()
        for _ in range(2):
            yield table.ljust(-(-len(table) // SECTOR) * SECTOR, b"\0")
            left = self.fat_sectors * SECTOR - -(-len(table) // SECTOR) * SECTOR
            while left:
                yield bytes(min(left, CHUNK))
                left -= min(left, CHUNK)
        for kind, what in self.order:
            if kind == "folder":
                yield what.ljust(max(1, self.need(len(what))) * self.cluster, b"\0")
            else:
                yield from self._file(what)

    def _file(self, what: Source):
        """A file's clusters. The list of files was already written, so one that cannot be read
        to the end, or that changed since, is completed with zeros and counted."""
        left, room = what.size, self.need(what.size) * self.cluster
        if what.data:
            yield what.data.ljust(room, b"\0")
            return
        src = None
        try:
            src = open(what.path, "rb")  # noqa: SIM115
        except OSError:
            self.skipped.append(what.path)
        while room:
            size = min(CHUNK, room)
            block = b""
            if src and left:
                with contextlib.suppress(OSError):
                    block = src.read(min(size, left))
                if len(block) < min(size, left):
                    self.skipped.append(what.path)
                    src.close()
                    src = None
            left -= min(size, left)
            room -= size
            yield block.ljust(size, b"\0")
        if src:
            src.close()


# --- disks -----------------------------------------------------------------------------------


@dataclass
class Disk:
    """A USB stick or a card, with what is inside, to recognize it."""

    path: str  # /dev/sdb, or the number of the disk in Windows
    name: str
    size: int
    sector: int = SECTOR
    inside: list[str] = field(default_factory=list)
    used: int = 0
    blank: bool = False
    mounts: list[str] = field(default_factory=list)

    @property
    def empty(self) -> bool:
        return self.blank and not self.inside

    def contents(self) -> str:
        if self.empty:
            return t("empty")
        names = ", ".join(self.inside[:4])
        used = t("used", size=human(self.used)) if self.used else ""
        return " · ".join(x for x in (names, used) if x) or "?"

    def line(self) -> str:
        return f"{self.name} · {human(self.size)} · {self.contents()}"


OURS = re.compile(r"^/(media|run/media|mnt)/")
NOT_SAID = {"system volume information", "$recycle.bin", "lost+found", ".trash-1000"}


def folders_of(mount: str) -> list[str]:
    with contextlib.suppress(OSError):
        names = sorted(e.name for e in os.scandir(mount))
        return [n for n in names if n.lower() not in NOT_SAID and not n.startswith(".")]
    return []


def disks_from_lsblk(tree: dict, folders=folders_of) -> list[Disk]:
    out = []
    for disk in tree.get("blockdevices", []):
        card = disk["name"].startswith("mmcblk")
        if disk.get("type") != "disk" or not (disk.get("tran") == "usb" or card):
            continue
        if disk.get("ro") or not disk.get("size"):
            continue
        parts, stack = [], [disk]
        while stack:
            node = stack.pop(0)
            parts.append(node)
            stack = node.get("children", []) + stack
        mounts = [m for p in parts for m in (p.get("mountpoints") or [p.get("mountpoint")]) if m]
        # Anything mounted outside the usual places is this computer's own, whatever it plugs to.
        if any(not OURS.match(m) for m in mounts):
            continue
        inside = [x for m in mounts for x in folders(m)]
        labels = [p["label"] for p in parts if p.get("label")]
        used = sum(int(p.get("fsused") or 0) for p in parts)
        files = [p for p in parts if p.get("fstype")]
        # Not mounted, nobody knows how much it has: it is not called empty.
        known = len(files) == len([p for p in files if p.get("fsused") is not None])
        maker = " ".join((disk.get("vendor") or "").split())
        model = " ".join((disk.get("model") or "").split())
        name = " ".join(x for x in (maker, model) if x) or disk["path"]
        out.append(
            Disk(
                path=disk["path"],
                name=name,
                size=int(disk["size"]),
                sector=int(disk.get("log-sec") or SECTOR),
                inside=list(dict.fromkeys(inside or ([] if known and used < EMPTY else labels))),
                used=used,
                blank=not files or known and used < EMPTY,
                mounts=mounts,
            )
        )
    return out


POWERSHELL_DISKS = r"""
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$ErrorActionPreference = 'SilentlyContinue'
$out = Get-Disk | Where-Object { $_.BusType -in 'USB','SD','MMC' -and -not $_.IsSystem -and
    -not $_.IsBoot -and -not $_.IsReadOnly -and $_.Size -gt 0 } | ForEach-Object {
    $d = $_
    $v = @(Get-Partition -DiskNumber $d.Number | Get-Volume | ForEach-Object {
        [pscustomobject]@{ letter = "$($_.DriveLetter)"; label = $_.FileSystemLabel
            fs = $_.FileSystem; size = $_.Size; free = $_.SizeRemaining } })
    [pscustomobject]@{ number = $d.Number; name = $d.FriendlyName; size = $d.Size
        sector = $d.LogicalSectorSize; parts = @(Get-Partition -DiskNumber $d.Number).Count
        volumes = $v }
}
ConvertTo-Json -Depth 4 -InputObject @($out)
"""


def disks_from_powershell(found: list, folders=folders_of) -> list[Disk]:
    out = []
    for disk in found or []:
        volumes = [v for v in disk.get("volumes") or [] if v.get("size")]
        mounts = [f"{v['letter'].strip()}:\\" for v in volumes if v.get("letter", "").strip("\0 ")]
        if any(m[:2].upper() == os.environ.get("SYSTEMDRIVE", "C:").upper() for m in mounts):
            continue
        used = sum(int(v["size"]) - int(v.get("free") or 0) for v in volumes)
        inside = [x for m in mounts for x in folders(m)]
        labels = [v["label"] for v in volumes if v.get("label")]
        # Partitions Windows cannot read (a Linux disk) are not empty either.
        blank = used < EMPTY and int(disk.get("parts") or 0) <= len(volumes)
        out.append(
            Disk(
                path=str(int(disk["number"])),
                name=" ".join((disk.get("name") or "USB").split()),
                size=int(disk["size"]),
                sector=int(disk.get("sector") or SECTOR),
                inside=list(dict.fromkeys(inside or ([] if blank else labels))),
                used=used,
                blank=blank,
                mounts=mounts,
            )
        )
    return out


def quiet() -> dict:
    """No black window for each command, in Windows."""
    return {"creationflags": 0x08000000} if WINDOWS else {}


def powershell(script: str, timeout: float = 60) -> str:
    args = ["powershell", "-NoProfile", "-NonInteractive", "-Command", script]
    r = subprocess.run(args, capture_output=True, timeout=timeout, **quiet())
    return r.stdout.decode("utf-8", "replace")


def list_disks() -> list[Disk]:
    try:
        if WINDOWS:
            found = json.loads(powershell(POWERSHELL_DISKS) or "[]")
            return disks_from_powershell(found if isinstance(found, list) else [found])
        columns = "NAME,PATH,TYPE,SIZE,MODEL,VENDOR,TRAN,LABEL,FSTYPE,MOUNTPOINT,FSUSED,LOG-SEC,RO"
        r = subprocess.run(["lsblk", "-J", "-b", "-o", columns], capture_output=True, text=True)
        return disks_from_lsblk(json.loads(r.stdout or "{}"))
    except (OSError, ValueError, subprocess.SubprocessError):
        return []


# --- writing the stick ---------------------------------------------------------------------------


def not_from(disk: Disk, *paths) -> None:
    """What goes on the stick cannot come from that same stick: it is erased before it is read."""

    def real(path) -> str:
        return os.path.normcase(os.path.realpath(path))

    for path in paths:
        for mount in disk.mounts:
            with contextlib.suppress(ValueError):  # another drive, in Windows
                if os.path.commonpath([real(mount), real(path)]) == real(mount):
                    raise Failure(t("err.inside", path=path))


def run(*args: str) -> None:
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        subprocess.run(args, capture_output=True, timeout=90, **quiet())


@contextlib.contextmanager
def open_disk(disk: Disk):
    """The whole disk, for this program alone."""
    if WINDOWS:
        # Its partitions go first: with one open, Windows does not let anybody write there.
        script = f"select disk {int(disk.path)}\nclean\nexit\n"
        subprocess.run(["diskpart"], input=script.encode(), capture_output=True, **quiet())
        fd = os.open(rf"\\.\PhysicalDrive{int(disk.path)}", os.O_RDWR | os.O_BINARY)
    else:
        for mount in disk.mounts:
            run("umount", "--", mount)
        try:
            fd = os.open(disk.path, os.O_RDWR | os.O_EXCL)
        except OSError as exc:
            raise Failure(t("err.busy")) from exc
    try:
        yield fd
    finally:
        os.close(fd)
        if not WINDOWS:
            run("blockdev", "--rereadpt", disk.path)
            run("udevadm", "settle")


def write_all(fd: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        view = view[os.write(fd, view) :]


def forget_cache(fd: int) -> None:
    """So that checking reads the stick and not the memory of the computer."""
    with contextlib.suppress(OSError):
        os.fsync(fd)
    if hasattr(os, "posix_fadvise"):
        with contextlib.suppress(OSError):
            os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)


def burn(fd: int, size: int, iso: Path, folders: list[str], keys: dict[str, str], report) -> int:
    """Write everything; how many songs were left out. `report(step, part)` says how it goes.

    The first megabyte goes last: until then the disk has no table, so no system mounts it
    half way, and one that was interrupted does not start."""
    disk_sectors, iso_size = size // SECTOR, iso.stat().st_size
    with open(iso, "rb") as src:
        head = src.read(CHUNK)
        start, (backup_at, backup), first, sectors = extend_table(
            head, disk_sectors, -(-iso_size // SECTOR)
        )
        fat = None
        if sectors:
            fat = Fat32(sectors, first)
            tree: dict = {MUSIC: {}, KEYS: {}}
            for name, text in keys.items():
                raw = text.encode()
                put(tree[KEYS], [], name, Source(len(raw), data=raw))
            fat.plan(fat.fit(songs_in(folders), tree))
        elif folders or keys:
            raise Failure(t("err.room"))
        os.lseek(fd, 0, os.SEEK_SET)
        write_all(fd, bytes(CHUNK))
        digest, done = hashlib.sha256(), len(head)
        while block := src.read(CHUNK):
            digest.update(block)
            write_all(fd, block.ljust(-(-len(block) // SECTOR) * SECTOR, b"\0"))
            done += len(block)
            report("iso", done / iso_size)
    if fat:
        os.lseek(fd, first * SECTOR, os.SEEK_SET)
        done, last = 0, 0.0
        for block in fat.blocks():
            write_all(fd, block)
            done += len(block)
            if time.monotonic() - last > 0.2:
                last = time.monotonic()
                report("music", done / fat.used)
    os.lseek(fd, backup_at * SECTOR, os.SEEK_SET)
    write_all(fd, backup)
    forget_cache(fd)
    os.lseek(fd, len(head), os.SEEK_SET)
    check, left = hashlib.sha256(), iso_size - len(head)
    while left > 0:
        block = os.read(fd, min(CHUNK, -(-left // SECTOR) * SECTOR))
        if not block:
            break
        check.update(block[:left])
        left -= len(block)
        report("verify", 1 - max(0, left) / iso_size)
    if check.digest() != digest.digest():
        raise Failure(t("err.verify"))
    os.lseek(fd, 0, os.SEEK_SET)
    write_all(fd, start)
    forget_cache(fd)
    os.lseek(fd, 0, os.SEEK_SET)
    if os.read(fd, len(start)) != start:
        raise Failure(t("err.verify"))
    return len(fat.skipped) if fat else 0


def do_job(job: dict, report) -> int:
    """What the part with permission does. It looks at the disks again by itself: it writes only
    to one that is still offered, with the same name and size."""
    disk = next((d for d in list_disks() if d.path == job["path"]), None)
    if disk is None or (disk.name, disk.size) != (job["name"], job["size"]):
        raise Failure(t("err.changed"))
    if disk.sector != SECTOR:
        raise Failure(t("err.sector", n=disk.sector))
    not_from(disk, job["iso"], *job["folders"])
    if not check_iso(Path(job["iso"])):
        raise Failure(t("iso.bad"))
    with open_disk(disk) as fd:
        return burn(fd, disk.size, Path(job["iso"]), job["folders"], job["keys"], report)


def is_admin() -> bool:
    if WINDOWS:
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    return os.geteuid() == 0


def make_stick(job: dict, report, terminal: bool = False) -> int:
    """Write the stick, asking the system for permission; how many songs were left out."""
    if is_admin():
        return do_job(job, report)
    ask = "sudo" if terminal and shutil.which("sudo") else "pkexec"
    if WINDOWS or not shutil.which(ask):
        raise Failure(t("err.permission"))
    report("permission", 0)
    # The job goes in through a pipe, never through a file somebody else could change.
    args = [
        ask,
        sys.executable,
        "-I",
        os.path.abspath(__file__),
        "--write",
        "es" if not _lang else "en",
    ]
    child = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    skipped, said = 0, ""
    with contextlib.suppress(BrokenPipeError):
        child.stdin.write(json.dumps(job))
        child.stdin.close()
    for line in child.stdout:
        with contextlib.suppress(ValueError):
            news = json.loads(line)
            if "step" in news:
                report(news["step"], news["part"])
            skipped, said = news.get("skipped", skipped), news.get("error", said)
    if child.wait() != 0:
        raise Failure(said or t("err.permission"))
    return skipped


def write_helper() -> int:
    """The part that runs with permission (--write): a job comes in, news go out."""

    def tell(**news) -> None:
        print(json.dumps(news), flush=True)

    try:
        skipped = do_job(json.load(sys.stdin), lambda step, part: tell(step=step, part=part))
    except (Failure, OSError, ValueError, KeyError) as exc:
        tell(error=str(exc))
        return 1
    tell(skipped=skipped)
    return 0


def add_to_stick(
    mount: str, folders: list[str], keys: dict[str, str], report
) -> tuple[int, int, int]:
    """Copy songs and keys to a stick that is open; nothing of what it has is erased.
    (copied, already there, left out)"""
    root = Path(mount)
    songs = list(songs_in(folders))
    total = sum(s[3] for s in songs) or 1
    copied = same = skipped = done = 0
    for under, name, path, size, _mtime in songs:
        there = root / MUSIC / Path(*map(clean_name, under)) / clean_name(name)
        done += size
        if there.is_file() and there.stat().st_size == size:
            same += 1
        else:
            part = there.with_name(there.name + ".part")
            try:
                there.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, part)
                os.replace(part, there)
                copied += 1
            except OSError:
                skipped += 1
                with contextlib.suppress(OSError):
                    part.unlink()
        report("copy", done / total)
    for name, text in keys.items():
        (root / KEYS).mkdir(exist_ok=True)
        (root / KEYS / name).write_text(text, encoding="utf-8", newline="\n")
        copied += 1
    if hasattr(os, "sync"):
        os.sync()
    return copied, same, skipped


# --- keys for the network -----------------------------------------------------------------------

PUBLIC = re.compile(r"^(ssh-(ed25519|rsa)|ecdsa-sha2-\S+|sk-\S+) [A-Za-z0-9+/=]+( .*)?$")


def own_key() -> Path:
    return own_folder("config") / "rocola_ed25519"


def list_keys() -> dict[str, str]:
    """The public keys of this computer: file name -> its line."""
    out = {}
    for path in [own_key().with_suffix(".pub"), *sorted((Path.home() / ".ssh").glob("*.pub"))]:
        with contextlib.suppress(OSError, UnicodeDecodeError):
            line = path.read_text(encoding="utf-8").strip()
            if PUBLIC.match(line):
                out[path.name] = line + "\n"
    return out


def key_title(name: str, line: str) -> str:
    comment = line.split(None, 2)[2].strip() if len(line.split(None, 2)) > 2 else ""
    return comment or name


def make_key() -> None:
    path = own_key()
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    args = [
        "ssh-keygen",
        "-q",
        "-t",
        "ed25519",
        "-N",
        "",
        "-C",
        socket.gethostname(),
        "-f",
        str(path),
    ]
    try:
        subprocess.run(args, check=True, capture_output=True, timeout=30, **quiet())
    except (OSError, subprocess.SubprocessError) as exc:
        raise Failure(t("keys.failed")) from exc


# --- jukeboxes on the network ---------------------------------------------------------------------


@dataclass
class Jukebox:
    address: str
    short: str = ""
    name: str = ""
    version: str = ""
    live: bool = True

    def title(self) -> str:
        return f"Rocola {self.short}".strip() + (f" · {self.name}" if self.name else "")

    def line(self) -> str:
        where = t("net.live") if self.live else t("net.installed")
        return " · ".join(x for x in (self.title(), self.version, where, self.address) if x)


def plain(text, most: int = 40) -> str:
    """What came from the network, fit to show."""
    return "".join(c for c in str(text or "") if c.isprintable())[:most]


def own_addresses() -> set[str]:
    out = set()
    with contextlib.suppress(OSError):
        out |= {x[4][0] for x in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)}
    with contextlib.suppress(OSError), socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.connect(("192.0.2.1", 9))  # sends nothing: it only picks the way out
        out.add(sock.getsockname()[0])
    return {a for a in out if not a.startswith("127.")}


def discover(seconds: float = 2.5, port: int = BEACON_PORT, targets=None) -> list[Jukebox]:
    """Ask the local network who is a jukebox (rocola-beacon answers)."""
    if targets is None:
        near = {a.rsplit(".", 1)[0] + ".255" for a in own_addresses()}
        targets = {"255.255.255.255"} | near
    found: dict[str, Jukebox] = {}
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.settimeout(0.3)
        end, asked = time.monotonic() + seconds, 0.0
        while time.monotonic() < end:
            if time.monotonic() - asked > 0.8:
                asked = time.monotonic()
                for target in targets:
                    with contextlib.suppress(OSError):
                        sock.sendto(b"rocola?".ljust(512, b"\0"), (target, port))
            try:
                data, who = sock.recvfrom(2048)
                said = json.loads(data)
                found[who[0]] = Jukebox(
                    who[0],
                    plain(said["rocola"], 4),
                    plain(said.get("name")),
                    plain(said.get("version"), 20),
                    said.get("live") is True,
                )
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                continue
    return sorted(found.values(), key=lambda j: j.short)


def good_address(text: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.:-]{0,250}", text))


def ask_jukebox(address: str, what: str, text: str = "", timeout: float = 60) -> str:
    """Run rocola-remote on the jukebox, with the keys of this computer.

    The jukebox's own identity is not checked: running from the stick it has a new one each
    time. Nothing secret is sent to it, and what enters is a key, not a password."""
    if not shutil.which("ssh"):
        raise Failure(t("net.no_ssh"))
    if not good_address(address):
        raise Failure(t("net.bad"))
    options = ["BatchMode=yes", "StrictHostKeyChecking=no", "ConnectTimeout=8", "LogLevel=ERROR"]
    options += [f"UserKnownHostsFile={os.devnull}", "ForwardAgent=no", "ServerAliveInterval=10"]
    args = ["ssh", "-T", *(x for o in options for x in ("-o", o))]
    if own_key().exists():
        args += ["-i", str(own_key())]
        args += [x for p in (Path.home() / ".ssh").glob("id_*[!b]") for x in ("-i", str(p))]
    args += [f"root@{address}", "rocola-remote", what]
    try:
        r = subprocess.run(
            args, input=text, capture_output=True, text=True, timeout=timeout, **quiet()
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise Failure(t("net.refused")) from exc
    if r.returncode == 255:
        raise Failure(t("net.refused"))
    if r.returncode:
        raise Failure(plain(r.stderr.strip().splitlines()[-1] if r.stderr.strip() else what, 200))
    return r.stdout


def remote_info(address: str) -> tuple[Jukebox, list[dict]]:
    try:
        said = json.loads(ask_jukebox(address, "info", timeout=120))
        disks = [
            {
                "path": plain(d["path"]),
                "id": d["id"] if DISK_ID.fullmatch(d["id"]) else "",
                "size": int(d["size"]),
                "small": bool(d["small"]),
                "disk": Disk(
                    path=plain(d["path"]),
                    name=plain(d["model"]) or plain(d["path"]),
                    size=int(d["size"]),
                    inside=[plain(w) for w in d.get("what", [])],
                    used=int(d.get("used", 0)),
                    blank=int(d.get("used", 0)) < EMPTY
                    and not any(d.get(k) for k in ("rocola", "what", "unread")),
                ),
                "rocola": d.get("rocola"),
            }
            for d in said["disks"]
        ]
    except (ValueError, KeyError, TypeError) as exc:
        raise Failure(t("net.refused")) from exc
    name = plain(said.get("rocola"), 4)
    return Jukebox(address, name, "", plain(said.get("version"), 20), bool(said.get("live"))), disks


def remote_install(address: str, disk: dict, mode: str, songs: bool, report) -> None:
    """Install and wait until it ends. The jukebox goes on by itself if the network is lost."""
    answers = {
        "TARGET": disk["path"],
        "DISK_ID": disk["id"],
        "MODE": mode,
        "SESSION_MUSIC": "yes" if songs else "no",
        "DISPLAY": "auto",
        "LANG": "en" if _lang else "es",
    }
    ask_jukebox(address, "install", "".join(f"{k}={v}\n" for k, v in answers.items()))
    lost = 0
    while True:
        time.sleep(2)
        try:
            now = json.loads(ask_jukebox(address, "progress", timeout=20))
            lost = 0
        except (Failure, ValueError) as exc:
            lost += 1
            if lost > 10:
                raise Failure(t("net.lost")) from exc
            continue
        if now.get("state") == "failed":
            raise Failure(plain(now.get("error"), 300) or t("failed"))
        if now.get("state") == "done":
            return
        report("install", min(100, int(now.get("percent", 0))) / 100)


# --- in the terminal ----------------------------------------------------------------------------


class Leave(Exception):
    """Back, or Esc."""


class Terminal:
    """Menus with the arrows, in any terminal of Linux or Windows."""

    def __init__(self):
        self.line = -1
        if WINDOWS:
            os.system("")  # turns the escape codes on in the console of Windows

    # what the keys send, in Linux and in Windows
    CODES = {
        "\x1b[A": "up", "\x1bOA": "up", "\xe0H": "up", "\0H": "up", "k": "up",
        "\x1b[B": "down", "\x1bOB": "down", "\xe0P": "down", "\0P": "down", "j": "down",
        "\r": "enter", "\n": "enter", " ": "space", "\x1b": "esc", "q": "esc", "\x03": "stop",
    }  # fmt: skip

    def key(self) -> str:
        if WINDOWS:
            import msvcrt

            code = msvcrt.getwch()
            if code in "\0\xe0":
                code += msvcrt.getwch()
        else:
            import select
            import termios
            import tty

            fd = sys.stdin.fileno()
            before = termios.tcgetattr(fd)
            try:
                tty.setraw(fd)
                raw = os.read(fd, 1)
                while raw[:1] == b"\x1b" and select.select([fd], [], [], 0.05)[0] and len(raw) < 8:
                    raw += os.read(fd, 1)
            finally:
                termios.tcsetattr(fd, termios.TCSADRAIN, before)
            code = raw.decode("utf-8", "replace")
        name = self.CODES.get(code, "")
        if name == "stop":
            raise KeyboardInterrupt
        return name

    def page(self, title: str, lines=()) -> None:
        width = min(78, shutil.get_terminal_size().columns - 2)
        print("\x1b[2J\x1b[H", end="")
        print(f"\x1b[1;33m {t('title')}\x1b[0m\n {'─' * (width - 1)}\n\n \x1b[1m{title}\x1b[0m\n")
        for line in lines:
            print(self._wrap(line, width))
        if lines:
            print()

    @staticmethod
    def _wrap(text: str, width: int) -> str:
        import textwrap

        return "\n".join(f" {x}" for x in textwrap.wrap(text, max(20, width - 2)))

    def pick(self, title: str, options: list[tuple], lines=(), marked: set | None = None):
        """One of the options, (value, text) or (value, text, detail); with `marked`, several."""
        at = 0
        while True:
            self.page(title, lines)
            for i, (value, text, *more) in enumerate(options):
                sign = "" if marked is None else ("[x] " if value in marked else "[ ] ")
                here = i == at
                print(f" {'>' if here else ' '} \x1b[{'7' if here else '0'}m {sign}{text} \x1b[0m")
                for detail in more:
                    print(f"      \x1b[2m{detail}\x1b[0m")
            print(f"\n \x1b[2m{t('tui.keys' if marked is None else 'tui.mark')}\x1b[0m")
            key = self.key()
            if key == "esc":
                raise Leave
            if key in ("up", "down"):
                at = (at + (1 if key == "down" else -1)) % len(options)
            elif key == "space" and marked is not None:
                marked ^= {options[at][0]}
            elif key == "enter":
                return options[at][0] if marked is None else marked

    def ask(self, title: str, question: str, lines=()) -> str:
        self.page(title, lines)
        try:
            return input(f" {question}\n > ").strip().strip("\"'")
        except EOFError:
            raise Leave from None

    def say(self, title: str, *lines: str) -> None:
        self.page(title, lines)
        print(f" \x1b[2m{t('tui.enter')}\x1b[0m")
        while self.key() not in ("enter", "esc"):
            pass

    def report(self, title: str, warning: str):
        self.page(title, [warning])
        last = [""]

        def tell(step: str, part: float) -> None:
            text = t(f"step.{step}") if f"step.{step}" in TEXTS else ""
            if step == "permission":
                print(f" {text}")
                return
            if step != last[0]:
                print("" if not last[0] else "\n")
                last[0] = step
            full = round(max(0, min(1, part)) * 30)
            bar = "█" * full + "░" * (30 - full)
            print(f"\r {text} {bar} {round(part * 100):3d} % ", end="", flush=True)

        return tell


class TextProgram:
    def __init__(self):
        self.term = Terminal()

    def run(self) -> None:
        jobs = {"stick": self.stick, "add": self.add, "net": self.net}
        while True:
            options = [(k, t(f"home.{k}"), t(f"home.{k}_d")) for k in jobs]
            try:
                what = self.term.pick(t("home"), [*options, ("quit", t("quit"))])
            except Leave:
                what = "quit"
            if what == "quit":
                print()
                return
            try:
                jobs[what]()
            except Leave:
                continue
            except (Failure, OSError, subprocess.SubprocessError) as exc:
                self.term.say(t("failed"), str(exc))

    def _music(self) -> list[str]:
        folders: list[str] = []
        while True:
            sizes = [s[3] for s in songs_in(folders)]
            now = t("music.found", n=len(sizes), size=human(sum(sizes))) if folders else ""
            text = self.term.ask(t("music"), t("music.path"), [*folders, now] if folders else [])
            if not text:
                return folders
            path = os.path.abspath(os.path.expanduser(text))
            if os.path.isdir(path):
                folders.append(path)
            else:
                self.term.say(t("music"), t("music.no_folder"))

    def _keys(self) -> dict[str, str]:
        found = list_keys()
        options = [(name, key_title(name, line)) for name, line in found.items()]
        if own_key().with_suffix(".pub").name not in found:
            options.append(("new", t("keys.new")))
        marked = self.term.pick(t("keys"), options, [t("keys.d")], set())
        if "new" in marked:
            make_key()
            marked.add(own_key().with_suffix(".pub").name)
        return {name: line for name, line in list_keys().items() if name in marked}

    def _iso(self) -> dict | Path:
        release = latest()
        options = [("file", t("iso.file"))]
        if release:
            text = t("iso.latest", tag=release["tag"], size=human(release["size"]))
            options.insert(0, ("latest", text))
        if self.term.pick(t("iso"), options, [] if release else [t("iso.none")]) == "latest":
            return release
        path = Path(os.path.expanduser(self.term.ask(t("iso"), t("iso.path"))))
        if not check_iso(path):
            raise Failure(t("iso.bad"))
        return path

    def _erase(self, disk: Disk, title: str) -> None:
        """The last question: nothing that has something inside goes without typing its name."""
        if disk.empty:
            options = [("go", t("write.go")), ("no", t("cancel"))]
            if self.term.pick(title, options, [disk.line(), t("erase.empty")]) != "go":
                raise Leave
            return
        lines = [disk.line(), t("erase") + "."]
        typed = self.term.ask(title, t("erase.type", name=disk.name), lines)
        if not same_name(typed, disk.name):
            raise Failure(t("erase.no"))

    def _disk(self, least: int) -> Disk:
        while True:
            disks = list_disks()
            options = [
                (d, d.line() + ("" if d.size >= least else f" ({t('disk.small')})")) for d in disks
            ]
            options.append((None, t("again")))
            disk = self.term.pick(t("disk"), options, [t("disk.d") if disks else t("disk.none")])
            if disk and disk.size >= least:
                return disk
            if disk:
                self.term.say(t("disk"), t("disk.small_d", size=human(least)))

    def stick(self) -> None:
        iso = self._iso()
        folders, keys = self._music(), self._keys()
        size = iso["size"] if isinstance(iso, dict) else iso.stat().st_size
        disk = self._disk(size + 2 * CHUNK)
        not_from(disk, *folders, *([] if isinstance(iso, dict) else [iso]))
        self._erase(disk, t("home.stick"))
        tell = self.term.report(t("home.stick"), t("dont"))
        if isinstance(iso, dict):
            iso = download(iso, lambda part: tell("download", part))
        skipped = make_stick(stick_job(disk, iso, folders, keys), tell, terminal=True)
        more = [t("skipped", n=skipped)] if skipped else []
        self.term.say(t("done"), t("done.d"), *more)

    def add(self) -> None:
        places = [(m, f"{d.name} · {m}") for d in list_disks() for m in d.mounts]
        if not places:
            raise Failure(t("volume.none"))
        mount = self.term.pick(t("volume"), places)
        folders, keys = self._music(), self._keys()
        if not folders and not keys:
            raise Failure(t("nothing"))
        copied, same, skipped = add_to_stick(
            mount, folders, keys, self.term.report(t("home.add"), t("dont"))
        )
        more = [t("skipped", n=skipped)] if skipped else []
        self.term.say(t("added"), t("added.d", n=copied, same=same), *more)

    def net(self) -> None:
        while True:
            self.term.page(t("net"), [t("net.looking")])
            found = discover()
            options = [(j.address, j.line()) for j in found]
            options += [("manual", t("net.manual")), ("again", t("again"))]
            address = self.term.pick(t("net"), options, [] if found else [t("net.none")])
            if address == "again":
                continue
            if address == "manual":
                address = self.term.ask(t("net"), t("net.address"))
                if not good_address(address):
                    raise Failure(t("net.bad"))
            title = next((j.title() for j in found if j.address == address), address)
            what = self.term.pick(title, [("ring", t("net.ring")), ("go", t("net.install"))])
            if what == "ring":
                ask_jukebox(address, "ring")
                continue
            self._install(address)
            return

    def _install(self, address: str) -> None:
        jukebox, disks = remote_info(address)
        if not jukebox.live:
            raise Failure(t("net.not_live"))
        usable = [d for d in disks if not d["small"]]
        if not usable:
            raise Failure(t("net.no_disks"))
        disk = self.term.pick(t("net.disk"), [(d, d["disk"].line()) for d in usable])
        mode = "new"
        if disk["rocola"]:
            title = t(
                "net.mode", version=disk["rocola"]["version"] or "?", n=disk["rocola"]["songs"]
            )
            options = [("update", t("net.update")), ("new", t("net.new"))]
            mode = self.term.pick(title, options)
        songs = self.term.pick(t("net.songs"), [(True, t("yes")), (False, t("no"))])
        if mode == "new":
            self._erase(disk["disk"], t("net.install"))
        title = t("net.installing", name=jukebox.title())
        remote_install(address, disk, mode, songs, self.term.report(title, t("net.keep_on")))
        options = [(True, t("net.reboot")), (False, t("quit"))]
        if self.term.pick(t("net.done"), options, [t("net.done_d")]):
            ask_jukebox(address, "reboot")


def same_name(typed: str, name: str) -> bool:
    return " ".join(typed.split()).casefold() == " ".join(name.split()).casefold()


def stick_job(disk: Disk, iso: Path, folders: list[str], keys: dict[str, str]) -> dict:
    job = {"path": disk.path, "name": disk.name, "size": disk.size, "iso": str(iso.absolute())}
    return job | {"folders": folders, "keys": keys}


# --- in a window ---------------------------------------------------------------------------

DARK, PANEL, AMBER, CREAM, SOFT = "#23140d", "#321e14", "#ffcf7a", "#f6e7cf", "#b89f84"


class Window:
    """The same steps in a window. What takes time runs apart and tells through a queue, because
    tkinter only takes orders from its own thread."""

    def __init__(self):
        import tkinter as tk
        from tkinter import filedialog, ttk

        self.tk, self.ttk, self.files = tk, ttk, filedialog
        self.root = tk.Tk()
        self.root.title(t("title"))
        self.root.configure(bg=DARK)
        self.root.minsize(720, 520)
        self.news: queue.Queue = queue.Queue()
        self.busy = False
        self.root.protocol("WM_DELETE_WINDOW", self._close)
        self._style()
        self.box = tk.Frame(self.root, bg=DARK, padx=32, pady=24)
        self.box.pack(fill="both", expand=True)
        self.home()
        self.root.after(80, self._listen)

    def run(self) -> None:
        self.root.mainloop()

    def _close(self) -> None:
        if not self.busy:  # a stick half written does not start
            self.root.destroy()

    def _style(self) -> None:
        style = self.ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TProgressbar", troughcolor=PANEL, background=AMBER, bordercolor=SOFT)
        style.configure("TScrollbar", troughcolor=DARK, background=SOFT, bordercolor=DARK)

    def _listen(self) -> None:
        while True:
            try:
                call = self.news.get_nowait()
            except queue.Empty:
                break
            call()
        self.root.after(80, self._listen)

    def _work(self, job, then, warning: str = "") -> None:
        """Run `job(report)` apart and then `then(result)`; a failure has its own page."""

        def report(step: str, part: float) -> None:
            self.news.put(lambda: self._progress(step, part))

        def body() -> None:
            try:
                result = job(report)
            except (Failure, OSError, ValueError, subprocess.SubprocessError) as exc:
                said = str(exc)
                self.news.put(lambda: self._end(lambda: self.message(t("failed"), said)))
            except Exception:
                said = traceback.format_exc(limit=2)
                self.news.put(lambda: self._end(lambda: self.message(t("failed"), said)))
            else:
                self.news.put(lambda: self._end(lambda: then(result)))

        self.busy = bool(warning)
        threading.Thread(target=body, daemon=True).start()

    def _end(self, then) -> None:
        self.busy = False
        then()

    # --- pieces ---
    def page(self, title: str, *lines: str) -> None:
        for child in self.box.winfo_children():
            child.destroy()
        self.bar = None
        self.root.unbind("<Return>")
        self._label(title, 19, AMBER, bold=True).pack(anchor="w", pady=(0, 8))
        for line in lines:
            self._label(line, 11, SOFT).pack(anchor="w", pady=(0, 6))

    def _label(self, text: str, size: int, color: str, bold: bool = False, parent=None):
        parent = parent or self.box
        font = ("TkDefaultFont", size, "bold" if bold else "normal")
        back = parent.cget("bg")
        return self.tk.Label(
            parent, text=text, font=font, fg=color, bg=back, wraplength=640, justify="left"
        )

    def _button(self, parent, text: str, call, main: bool = False):
        colors = {"bg": AMBER, "fg": DARK} if main else {"bg": PANEL, "fg": CREAM}
        font = ("TkDefaultFont", 11, "bold" if main else "normal")
        return self.tk.Button(
            parent, text=text, command=call, font=font,
            activebackground=CREAM, activeforeground=DARK, relief="flat", padx=16, pady=8,
            highlightthickness=2, highlightbackground=DARK, highlightcolor=CREAM,
            disabledforeground=SOFT, **colors,
        )  # fmt: skip

    def foot(self, back=None, go=None, text: str = "", extra=()) -> object:
        """The buttons at the bottom; gives the main one."""
        row = self.tk.Frame(self.box, bg=DARK)
        row.pack(side="bottom", fill="x", pady=(16, 0))
        main = None
        if go:
            main = self._button(row, text or t("next"), go, main=True)
            main.pack(side="right")
            self.root.bind("<Return>", lambda _e: main.invoke())
        for name, call in extra:
            self._button(row, name, call).pack(side="right", padx=(0, 10))
        if back:
            self._button(row, t("back"), back).pack(side="left")
        return main

    def choices(self, options: list[tuple], changed=None):
        """A list to pick one from: (value, text). Gives a function with the chosen value."""
        frame = self.tk.Frame(self.box, bg=PANEL)
        frame.pack(fill="both", expand=True, pady=(8, 0))
        bar = self.ttk.Scrollbar(frame)
        box = self.tk.Listbox(
            frame, font=("TkDefaultFont", 12), bg=PANEL, fg=CREAM, selectbackground=AMBER,
            selectforeground=DARK, relief="flat", highlightthickness=2, highlightcolor=AMBER,
            highlightbackground=PANEL, activestyle="none", exportselection=False,
            yscrollcommand=bar.set, height=6,
        )  # fmt: skip
        bar.configure(command=box.yview)
        for _value, text in options:
            box.insert("end", f"  {text}")
        box.pack(side="left", fill="both", expand=True)
        if len(options) > 6:
            bar.pack(side="right", fill="y")
        if options:
            box.selection_set(0)
        box.focus_set()
        if changed:
            box.bind("<<ListboxSelect>>", lambda _e: changed())
        return lambda: options[box.curselection()[0]][0] if box.curselection() else None

    def message(self, title: str, *lines: str, extra=()) -> None:
        self.page(title)
        for line in lines:
            self._label(line, 12, CREAM).pack(anchor="w", pady=(0, 8))
        self.foot(go=self.home, text=t("next"), extra=extra)

    def _progress(self, step: str, part: float) -> None:
        if self.bar is None:
            self.step = self._label("", 12, CREAM)
            self.step.pack(anchor="w", pady=(24, 6))
            self.bar = self.ttk.Progressbar(self.box, maximum=1.0)
            self.bar.pack(fill="x", ipady=6)
        name = t(f"step.{step}") if f"step.{step}" in TEXTS else ""
        self.step.configure(text=f"{name}  {round(part * 100)} %".strip() if part else name)
        self.bar.configure(value=part)

    # --- pages ---
    def home(self) -> None:
        self.page(t("home"))
        for name, call in (("stick", self.stick), ("add", self.add), ("net", self.net)):
            card = self.tk.Frame(self.box, bg=PANEL, padx=16, pady=12)
            card.pack(fill="x", pady=6)
            self._button(card, t(f"home.{name}"), call, main=name == "stick").pack(anchor="w")
            self._label(t(f"home.{name}_d"), 11, SOFT, parent=card).pack(anchor="w", pady=(6, 0))
        row = self.tk.Frame(self.box, bg=DARK)
        row.pack(side="bottom", fill="x")
        other = "English" if _lang == 0 else "Español"
        self._button(row, other, self._switch).pack(side="left")
        self._button(row, t("quit"), self._close).pack(side="right")

    def _switch(self) -> None:
        set_language("en" if _lang == 0 else "es")
        self.root.title(t("title"))
        self.home()

    def stick(self) -> None:
        self.page(t("iso"), t("net.looking"))
        self._work(lambda _r: latest(), self._iso)

    def _iso(self, release: dict | None) -> None:
        def pick() -> None:
            path = self.files.askopenfilename(filetypes=[("ISO", "*.iso")], parent=self.root)
            if path and check_iso(Path(path)):
                self._music(self.stick, lambda f, k: self._disk(Path(path), f, k))
            elif path:
                self.message(t("failed"), t("iso.bad"))

        self.page(t("iso"), *([] if release else [t("iso.none")]))
        file = (t("iso.file"), pick)
        if release:
            text = t("iso.latest", tag=release["tag"], size=human(release["size"]))
            self._label(text, 13, CREAM).pack(anchor="w", pady=8)
            self.foot(
                self.home,
                lambda: self._music(self.stick, lambda f, k: self._disk(release, f, k)),
                extra=[file],
            )
        else:
            self.foot(self.home, pick, t("iso.file"))

    def _music(self, back, then) -> None:
        folders: list[str] = []

        def show() -> None:
            self.page(t("music"))
            for folder in folders:
                self._label(folder, 11, CREAM).pack(anchor="w")
            count = self._label(t("music.none"), 12, SOFT)
            count.pack(anchor="w", pady=8)
            if folders:
                count.configure(text="…")

                def total(sizes: list[int]) -> None:
                    text = t("music.found", n=len(sizes), size=human(sum(sizes)))
                    if count.winfo_exists():
                        count.configure(text=text)

                self._work(lambda _r: [s[3] for s in songs_in(list(folders))], total)
            extra = [(t("music.add"), more)]
            if folders:
                extra.append((t("music.clear"), clear))
            self.foot(back, lambda: self._keys(show, lambda keys: then(folders, keys)), extra=extra)

        def more() -> None:
            folder = self.files.askdirectory(parent=self.root, mustexist=True)
            if folder and folder not in folders:
                folders.append(folder)
            show()

        def clear() -> None:
            folders.clear()
            show()

        show()

    def _keys(self, back, then) -> None:
        found, own = list_keys(), own_key().with_suffix(".pub").name
        options = [(name, key_title(name, line)) for name, line in found.items()]
        if own not in found:
            options.insert(0, (own, t("keys.new")))
        self.page(t("keys"), t("keys.d"))
        marks = {}
        for name, text in options:
            marks[name] = self.tk.BooleanVar(value=False)
            self.tk.Checkbutton(
                self.box, text=text, variable=marks[name], font=("TkDefaultFont", 12), bg=DARK,
                fg=CREAM, selectcolor=PANEL, activebackground=DARK, activeforeground=AMBER,
                highlightthickness=2, highlightbackground=DARK, highlightcolor=AMBER, anchor="w",
            ).pack(fill="x", pady=3)  # fmt: skip

        def go() -> None:
            chosen = [name for name, mark in marks.items() if mark.get()]
            try:
                if own in chosen and own not in found:
                    make_key()
            except Failure as exc:
                self.message(t("failed"), str(exc))
                return
            then({name: line for name, line in list_keys().items() if name in chosen})

        self.foot(back, go)

    def _disk(self, iso, folders, keys) -> None:
        least = (iso["size"] if isinstance(iso, dict) else iso.stat().st_size) + 2 * CHUNK
        self.page(t("disk"), t("net.looking"))

        def again() -> None:
            self._disk(iso, folders, keys)

        def show(disks: list[Disk]) -> None:
            self.page(t("disk"), t("disk.d") if disks else t("disk.none"))
            if not disks:
                self.foot(self.home, again, t("again"))
                return
            texts = [d.line() + ("" if d.size >= least else f" ({t('disk.small')})") for d in disks]
            chosen = self.choices(list(zip(disks, texts)))

            def go() -> None:
                disk = chosen()
                if disk and disk.size >= least:
                    try:
                        not_from(disk, *folders, *([] if isinstance(iso, dict) else [iso]))
                    except Failure as exc:
                        self.message(t("disk"), str(exc))
                        return
                    self._erase(disk, again, lambda: self._write(disk, iso, folders, keys))

            self.foot(self.home, go, extra=[(t("again"), again)])

        self._work(lambda _r: list_disks(), show)

    def _erase(self, disk: Disk, back, then, verb: str = "") -> None:
        """The last question: nothing that has something inside goes without typing its name."""
        self.page(disk.name, f"{human(disk.size)} · {disk.contents()}")
        if disk.empty:
            self._label(t("erase.empty"), 13, CREAM).pack(anchor="w", pady=8)
            self.foot(back, then, verb or t("write.go"))
            return
        self._label(t("erase"), 15, CREAM, bold=True).pack(anchor="w", pady=8)
        self._label(t("erase.type", name=disk.name), 12, CREAM).pack(anchor="w", pady=(12, 6))
        typed = self.tk.StringVar()
        entry = self.tk.Entry(
            self.box, textvariable=typed, font=("TkDefaultFont", 14), bg=PANEL, fg=CREAM,
            insertbackground=CREAM, relief="flat", highlightthickness=2, highlightcolor=AMBER,
        )  # fmt: skip
        entry.pack(fill="x", ipady=6)
        entry.focus_set()
        main = self.foot(back, then, verb or t("erase.go"))
        main.configure(state="disabled", bg=PANEL)
        typed.trace_add(
            "write",
            lambda *_a: main.configure(
                {"state": "normal", "bg": AMBER}
                if same_name(typed.get(), disk.name)
                else {"state": "disabled", "bg": PANEL}
            ),
        )

    def _write(self, disk: Disk, iso, folders, keys) -> None:
        self.page(t("home.stick"), t("dont"))

        def job(report) -> int:
            path = iso
            if isinstance(iso, dict):
                path = download(iso, lambda part: report("download", part))
            return make_stick(stick_job(disk, path, folders, keys), report)

        def end(skipped: int) -> None:
            self.message(t("done"), t("done.d"), *([t("skipped", n=skipped)] if skipped else []))

        self._work(job, end, t("dont"))

    def add(self) -> None:
        self.page(t("volume"), t("net.looking"))

        def show(disks: list[Disk]) -> None:
            places = [(m, f"{d.name} · {m}") for d in disks for m in d.mounts]
            self.page(t("volume"), *([] if places else [t("volume.none")]))
            if not places:
                self.foot(self.home, self.add, t("again"))
                return
            chosen = self.choices(places)

            def go() -> None:
                mount = chosen()
                if mount:
                    self._music(self.add, lambda f, k: self._copy(mount, f, k))

            self.foot(self.home, go)

        self._work(lambda _r: list_disks(), show)

    def _copy(self, mount: str, folders, keys) -> None:
        if not folders and not keys:
            self.message(t("home.add"), t("nothing"))
            return
        self.page(t("home.add"), t("dont"))

        def end(result) -> None:
            copied, same, skipped = result
            more = [t("skipped", n=skipped)] if skipped else []
            self.message(t("added"), t("added.d", n=copied, same=same), *more)

        self._work(lambda report: add_to_stick(mount, folders, keys, report), end, t("dont"))

    def net(self) -> None:
        self.page(t("net"), t("net.looking"))
        self._work(lambda _r: discover(), self._found)

    def _found(self, found: list[Jukebox]) -> None:
        self.page(t("net"), *([] if found else [t("net.none")]))
        extra = [(t("net.manual"), self._address), (t("again"), self.net)]
        if not found:
            self.foot(self.home, extra=extra)
            return
        chosen = self.choices([(j, j.line()) for j in found])
        said = self._label("", 11, SOFT)
        said.pack(anchor="w", pady=(8, 0))

        def ring() -> None:
            said.configure(text=t("net.ringing"))
            self._work(lambda _r: ask_jukebox(chosen().address, "ring"), lambda _x: None)

        def go() -> None:
            self._look(chosen().address)

        row = self.tk.Frame(self.box, bg=DARK)
        row.pack(fill="x", pady=(8, 0))
        for name, call in [(t("net.ring"), ring), *extra]:
            self._button(row, name, call).pack(side="left", padx=(0, 10))
        self.foot(self.home, go, t("net.install"))

    def _address(self) -> None:
        self.page(t("net.address"))
        typed = self.tk.StringVar()
        entry = self.tk.Entry(self.box, textvariable=typed, font=("TkDefaultFont", 14))
        entry.pack(fill="x", ipady=6)
        entry.focus_set()

        def go() -> None:
            address = typed.get().strip()
            if good_address(address):
                self._look(address)
            else:
                self.message(t("failed"), t("net.bad"))

        self.foot(self.net, go)

    def _look(self, address: str) -> None:
        self.page(t("net.disk"), t("net.looking"))
        self._work(lambda _r: remote_info(address), lambda r: self._remote_disk(address, *r))

    def _remote_disk(self, address: str, jukebox: Jukebox, disks: list[dict]) -> None:
        usable = [d for d in disks if not d["small"]]
        if not jukebox.live or not usable:
            self.message(jukebox.title(), t("net.no_disks") if jukebox.live else t("net.not_live"))
            return
        self.page(t("net.disk"), jukebox.line())
        chosen = self.choices([(d, d["disk"].line()) for d in usable])

        def go() -> None:
            disk = chosen()
            if disk and disk["rocola"]:
                self._mode(address, jukebox, disk)
            elif disk:
                self._songs(address, jukebox, disk, "new")

        self.foot(self.net, go)

    def _mode(self, address: str, jukebox: Jukebox, disk: dict) -> None:
        old = disk["rocola"]
        self.page(t("net.mode", version=old["version"] or "?", n=old["songs"]))
        chosen = self.choices([("update", t("net.update")), ("new", t("net.new"))])
        self.foot(self.net, lambda: self._songs(address, jukebox, disk, chosen() or "update"))

    def _songs(self, address: str, jukebox: Jukebox, disk: dict, mode: str) -> None:
        def then(songs: bool) -> None:
            def go() -> None:
                self._install(address, jukebox, disk, mode, songs)

            if mode == "new":
                self._erase(disk["disk"], self.net, go, t("net.go"))
            else:
                go()

        self.page(t("net.songs"))
        chosen = self.choices([(True, t("yes")), (False, t("no"))])
        self.foot(self.net, lambda: then(bool(chosen())))

    def _install(self, address: str, jukebox: Jukebox, disk: dict, mode: str, songs: bool) -> None:
        self.page(t("net.installing", name=jukebox.title()), t("net.keep_on"))

        def end(_result) -> None:
            def reboot() -> None:
                self._work(lambda _r: ask_jukebox(address, "reboot"), lambda _x: self.home())

            self.message(t("net.done"), t("net.done_d"), extra=[(t("net.reboot"), reboot)])

        self._work(
            lambda report: remote_install(address, disk, mode, songs, report), end, t("net.keep_on")
        )


# --- start ----------------------------------------------------------------------------------------


def as_admin() -> bool:
    """Windows: open again with permission to write disks; False if it already has it."""
    if not WINDOWS or is_admin():
        return False
    import ctypes

    args = (
        sys.argv[1:]
        if getattr(sys, "frozen", False)
        else [os.path.abspath(__file__), *sys.argv[1:]]
    )
    ctypes.windll.shell32.ShellExecuteW(
        None, "runas", sys.executable, subprocess.list2cmdline(args), None, 1
    )
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--tui", action="store_true", help="in the terminal, with no window")
    parser.add_argument("--lang", choices=("es", "en"), help="language")
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--write", choices=("es", "en"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    set_language(args.write or args.lang or guess_language())
    if args.write:
        return write_helper()
    if as_admin():
        return 0
    if not args.tui:
        try:
            window = Window()
        except Exception as exc:  # no tkinter, or no screen to open it on
            print(f"{exc}\n", file=sys.stderr)
        else:
            window.run()
            return 0
    if not sys.stdin or not sys.stdin.isatty():
        print("rocola_pc.py --tui: this needs a terminal", file=sys.stderr)
        return 1
    try:
        TextProgram().run()
    except KeyboardInterrupt:
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
