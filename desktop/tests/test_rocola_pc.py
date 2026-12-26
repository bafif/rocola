"""The program for Windows and Linux: what it writes, checked by reading it back, which disks it
offers, and how it talks to a jukebox."""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import threading
import zlib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rocola_pc as pc

S = 512


@pytest.fixture(autouse=True)
def spanish(monkeypatch):
    pc.set_language("es")
    monkeypatch.setattr(pc.os, "sync", lambda: None, raising=False)  # the whole computer's


def fake_iso(path: Path, size: int = 3 * pc.CHUNK + 2048) -> Path:
    """Something like the ISO: GPT table at sector 20 with 176 entries, and a volume name."""
    data = bytearray(os.urandom(1 << 16) * (size // (1 << 16) + 1))[:size]
    data[: 64 * S] = bytes(64 * S)
    data[446:462] = bytes.fromhex("00000200ee30989f0100000017fe1400")
    data[510:512] = b"\x55\xaa"
    table = bytearray(176 * 128)
    table[:16] = pc.BASIC_DATA
    struct.pack_into("<QQQ", table, 32, 64, 291, 1 << 60 | 1)
    header = bytearray(S)
    header[:8] = b"EFI PART"
    struct.pack_into("<II", header, 8, 65536, 92)
    struct.pack_into("<QQQQ", header, 24, 1, size // S - 1, 64, size // S - 46)
    struct.pack_into("<QIII", header, 72, 20, 176, 128, zlib.crc32(table))
    data[S : 2 * S] = pc.crc_header(bytes(header))
    data[20 * S : 64 * S] = table
    data[32768 : 32768 + 72] = b"\x01CD001\x01\0" + b"LINUX".ljust(32) + b"ROCOLA".ljust(32)
    path.write_bytes(data)
    return path


def read_fat(raw, at: int) -> dict:
    """path -> bytes of every file of a FAT32 partition, read with the standard in hand."""
    raw.seek(at)
    boot = raw.read(S)
    per, reserved, fats = struct.unpack_from("<BHB", boot, 13)
    fat_sectors, root = struct.unpack_from("<I4xI", boot, 36)
    raw.seek(at + reserved * S)
    fat = raw.read(fat_sectors * S)
    assert raw.read(fat_sectors * S) == fat, "the two tables are not the same"

    def chain(cluster: int) -> bytes:
        out = b""
        while cluster < 0x0FFFFFF8:
            raw.seek(at + (reserved + fats * fat_sectors + (cluster - 2) * per) * S)
            out += raw.read(per * S)
            cluster = struct.unpack_from("<I", fat, cluster * 4)[0] & 0x0FFFFFFF
        return out

    out = {}

    def folder(cluster: int, path: str) -> None:
        text, long = chain(cluster), ""
        for i in range(0, len(text), 32):
            e = text[i : i + 32]
            if e[0] == 0:
                break
            if e[11] == 0x0F:
                part = (e[1:11] + e[14:26] + e[28:32]).decode("utf-16-le", "surrogatepass")
                long = part.split("\0")[0] + long
                continue
            name, long = long, ""
            first = struct.unpack_from("<H", e, 20)[0] << 16 | struct.unpack_from("<H", e, 26)[0]
            if e[11] == 0x10 and e[0:1] != b".":
                folder(first, f"{path}{name}/")
            elif e[11] == 0x20:
                size = struct.unpack_from("<I", e, 28)[0]
                out[path + name] = chain(first)[:size] if size else b""

    folder(root, "")
    return out


@pytest.fixture
def music(tmp_path):
    root = tmp_path / "Mis temas"
    (root / "Soda" / "Signos").mkdir(parents=True)
    songs = {
        "Soda/Signos/01 - Signos.mp3": os.urandom(70_001),
        f"Soda/Signos/Prófugos{'' if os.name == 'nt' else ':?'}.mp3": os.urandom(4096),
        "Ñoquis del 29 con un nombre largo que no entra en ocho letras 🎵.ogg": os.urandom(10),
        "vacía.mp3": b"",
    }
    for name, data in songs.items():
        (root / name).write_bytes(data)
    (root / "tapa.jpg").write_bytes(b"x")
    return root, songs


def burned(tmp_path, folders, size=600 << 20):
    iso, disk = fake_iso(tmp_path / "r.iso"), tmp_path / "disk"
    with open(disk, "wb") as out:
        out.truncate(size)
    fd = os.open(disk, os.O_RDWR | getattr(os, "O_BINARY", 0))
    steps = []
    left = pc.burn(
        fd, size, iso, folders, {"pc.pub": "ssh-ed25519 AAAA pc\n"}, lambda *a: steps.append(a)
    )
    os.close(fd)
    return iso, disk, left, steps


def partition(disk: Path) -> tuple[int, int]:
    with open(disk, "rb") as raw:
        raw.seek(21 * S - 384)
        entry = raw.read(128)
    first, last = struct.unpack_from("<QQ", entry, 32)
    return first, last - first + 1


def test_the_stick_has_the_iso_the_music_and_the_keys(tmp_path, music):
    root, songs = music
    iso, disk, left, steps = burned(tmp_path, [str(root)])
    assert left == 0
    assert {s for s, _part in steps} == {"iso", "music", "verify"}
    original = iso.read_bytes()
    with open(disk, "rb") as raw:
        assert raw.read(len(original))[64 * S :] == original[64 * S :]
        first, sectors = partition(disk)
        assert first % 2048 == 0 and first * S >= len(original)
        found = read_fat(raw, first * S)
    wanted = {
        f"Música/Mis temas/{k.replace(':', '_').replace('?', '_')}": v for k, v in songs.items()
    }
    assert found == wanted | {"claves/pc.pub": b"ssh-ed25519 AAAA pc\n"}


def test_the_partition_table_is_whole(tmp_path):
    _iso, disk, _left, _steps = burned(tmp_path, [])
    size = disk.stat().st_size // S
    with open(disk, "rb") as raw:
        for where, other in ((1, size - 1), (size - 1, 1)):
            raw.seek(where * S)
            header = raw.read(S)
            assert header[:8] == b"EFI PART"
            assert pc.crc_header(header) == header
            assert struct.unpack_from("<QQ", header, 24) == (where, other)
            at, count, each, crc = struct.unpack_from("<QIII", header, 72)
            raw.seek(at * S)
            assert zlib.crc32(raw.read(count * each)) == crc


@pytest.mark.skipif(not shutil.which("fsck.vfat"), reason="needs dosfstools")
@pytest.mark.parametrize("size", [200 << 20, 9 << 30, 40 << 30])
def test_fsck_finds_nothing_wrong(tmp_path, music, size):
    _iso, disk, _left, _steps = burned(tmp_path, [str(music[0])], size)
    first, sectors = partition(disk)
    part = tmp_path / "part"
    with open(disk, "rb") as raw, open(part, "wb") as out:
        raw.seek(first * S)
        out.write(raw.read(64 << 20))
        out.truncate(sectors * S)
    r = subprocess.run(["fsck.vfat", "-n", "-v", str(part)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_what_does_not_fit_is_counted(tmp_path):
    fat = pc.Fat32(200 << 11)
    songs = [(["a"], f"{i}.mp3", f"/{i}.mp3", 60 << 20, 0.0) for i in range(5)]
    songs.append((["a"], "enorme.flac", "/enorme.flac", 5 << 30, 0.0))
    fat.plan(fat.fit(songs, {}))
    assert fat.skipped == ["/3.mp3", "/4.mp3", "/enorme.flac"]


def test_a_song_that_shrinks_or_goes_away_does_not_move_the_rest(tmp_path):
    fat = pc.Fat32(100 << 11)
    (tmp_path / "a").write_bytes(b"a" * 100)
    tree = {
        "a.mp3": pc.Source(5000, str(tmp_path / "a")),
        "b.mp3": pc.Source(9, str(tmp_path / "no")),
    }
    tree["c.mp3"] = pc.Source(3, data=b"ccc")
    fat.plan(tree)
    raw = tmp_path / "raw"
    raw.write_bytes(b"".join(fat.blocks()))
    with open(raw, "rb") as src:
        found = read_fat(src, 0)
    assert found["a.mp3"] == b"a" * 100 + bytes(4900)
    assert found["c.mp3"] == b"ccc"
    assert len(fat.skipped) == 2


def test_names_that_fat_cannot_tell_apart():
    tree: dict = {}
    for folders, name in ((["Queen"], "A.mp3"), (["QUEEN"], "a.MP3"), ([".."], "con?.mp3")):
        pc.put(tree, folders, name, pc.Source(1))
    assert tree["Queen"].keys() == {"A.mp3", "a (2).MP3"}
    assert ".." not in tree and "con_.mp3" in tree["_"]


def test_a_stick_that_reads_back_wrong_is_refused(tmp_path, monkeypatch):
    real = os.read
    monkeypatch.setattr(pc.os, "read", lambda fd, n: bytes(len(real(fd, n))))
    with pytest.raises(pc.Failure, match="fallando"):
        burned(tmp_path, [])
    with open(tmp_path / "disk", "rb") as raw:
        assert raw.read(1 << 16) == bytes(1 << 16), "it must not start"


def test_the_iso_is_recognized(tmp_path):
    assert pc.check_iso(fake_iso(tmp_path / "a.iso"))
    (tmp_path / "b.iso").write_bytes(bytes(100_000))
    assert not pc.check_iso(tmp_path / "b.iso")
    assert not pc.check_iso(tmp_path / "missing.iso")


def usb(**changes) -> dict:
    part = {"name": "sdb1", "label": "FOTOS", "fstype": "vfat", "fsused": "5000000000"}
    part["mountpoint"] = "/run/media/yo/FOTOS"
    disk = {"name": "sdb", "path": "/dev/sdb", "type": "disk", "size": 16_000_000_000}
    disk |= {"vendor": "Kingston ", "model": "DataTraveler", "tran": "usb", "ro": False}
    return disk | {"log-sec": 512, "children": [part | changes.pop("part", {})]} | changes


def offered(*disks) -> list[pc.Disk]:
    return pc.disks_from_lsblk({"blockdevices": list(disks)}, lambda mount: ["Fotos 2009"])


def test_only_sticks_are_offered():
    assert offered(usb(tran="sata")) == []
    assert offered(usb(tran="nvme")) == []
    assert offered(usb(ro=True)) == []
    assert offered(usb(size=0)) == []
    disk = offered(usb())[0]
    assert disk.name == "Kingston DataTraveler"
    assert disk.line() == "Kingston DataTraveler · 16 GB · Fotos 2009 · 5 GB ocupados"
    assert not disk.empty


@pytest.mark.parametrize("mount", ["/", "/home", "/boot", "[SWAP]"])
def test_the_disk_of_this_computer_is_never_offered(mount):
    deep = {"name": "luks", "fstype": "btrfs", "mountpoint": mount}
    assert offered(usb(part={"mountpoint": None, "children": [deep]})) == []


def test_empty_is_only_what_is_known_to_be():
    none = lambda mount: []  # noqa: E731
    new = pc.disks_from_lsblk({"blockdevices": [usb(part={"fsused": "4096"})]}, none)[0]
    assert new.empty
    closed = usb(part={"fsused": None, "mountpoint": None})
    assert not pc.disks_from_lsblk({"blockdevices": [closed]}, none)[0].empty
    assert pc.disks_from_lsblk({"blockdevices": [usb(children=[])]}, none)[0].empty


def test_disks_of_windows(monkeypatch):
    monkeypatch.setenv("SYSTEMDRIVE", "C:")
    volume = {"letter": "E", "label": "MUSICA", "fs": "FAT32", "size": 16e9, "free": 6e9}
    disk = {"number": 2, "name": "SanDisk Ultra", "size": 16e9, "sector": 512, "parts": 1}
    found = pc.disks_from_powershell([disk | {"volumes": [volume]}], lambda m: [])
    assert (found[0].path, found[0].mounts, found[0].inside) == ("2", ["E:\\"], ["MUSICA"])
    linux = disk | {"volumes": [], "parts": 3}
    assert not pc.disks_from_powershell([linux], lambda m: [])[0].empty
    assert pc.disks_from_powershell([disk | {"volumes": [], "parts": 0}], lambda m: [])[0].empty
    system = disk | {"volumes": [volume | {"letter": "C"}]}
    assert pc.disks_from_powershell([system], lambda m: []) == []


def test_a_job_for_another_disk_is_refused(monkeypatch, tmp_path):
    disk = offered(usb())[0]
    monkeypatch.setattr(pc, "list_disks", lambda: [disk])
    monkeypatch.setattr(pc, "open_disk", lambda disk: pytest.fail("it opened it"))
    job = pc.stick_job(disk, fake_iso(tmp_path / "r.iso"), [], {})
    for wrong in ({"size": 1}, {"name": "otro"}, {"path": "/dev/sda"}):
        with pytest.raises(pc.Failure, match="ya no es el mismo"):
            pc.do_job(job | wrong, print)


@pytest.mark.parametrize("what", ["music", "iso", "link"])
def test_what_is_on_the_stick_itself_is_refused_before_erasing(monkeypatch, tmp_path, what):
    stick, here = tmp_path / "stick", tmp_path / "stick 2"  # a name that starts the same
    (stick / "rock").mkdir(parents=True)
    here.mkdir()
    (tmp_path / "link").symlink_to(stick / "rock")
    disk = pc.Disk("/dev/sdb", "Kingston", 16_000_000_000, mounts=[str(stick)])
    monkeypatch.setattr(pc, "list_disks", lambda: [disk])
    monkeypatch.setattr(pc, "open_disk", lambda disk: pytest.fail("it opened it"))
    iso = fake_iso((stick if what == "iso" else here) / "r.iso")
    folders = {"music": [str(stick / "rock")], "iso": [], "link": [str(tmp_path / "link")]}[what]
    with pytest.raises(pc.Failure, match="adentro de ese pendrive"):
        pc.do_job(pc.stick_job(disk, iso, folders, {}), print)
    pc.not_from(disk, str(here))


def test_adding_to_a_stick_erases_nothing(tmp_path, music):
    root, songs = music
    stick = tmp_path / "stick"
    stick.mkdir()
    (stick / "tesis.doc").write_text("no")
    keys = {"pc.pub": "ssh-ed25519 AAAA pc\n"}
    assert pc.add_to_stick(str(stick), [str(root)], keys, lambda *a: None) == (5, 0, 0)
    assert pc.add_to_stick(str(stick), [str(root)], {}, lambda *a: None) == (0, 4, 0)
    assert (stick / "tesis.doc").read_text() == "no"
    song = stick / "Música/Mis temas/Soda/Signos/01 - Signos.mp3"
    assert song.read_bytes() == songs["Soda/Signos/01 - Signos.mp3"]


def test_jukeboxes_are_found_with_the_real_beacon():
    """Against os/rootfs-overlay/usr/local/bin/rocola-beacon, on this machine only."""
    root = Path(__file__).resolve().parents[2]
    code = (root / "os/rootfs-overlay/usr/local/bin/rocola-beacon").read_text(encoding="utf-8")
    space: dict = {"__name__": "beacon"}
    exec(compile(code, "rocola-beacon", "exec"), space)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    space["PORT"] = port
    space["text_of"] = lambda path: {"/run/rocola-system/name": "7F"}.get(path, "NAME=Bar\n")
    threading.Thread(target=space["main"], daemon=True).start()
    found = pc.discover(1.2, port, {"127.0.0.1"})
    assert [(j.short, j.name, j.address) for j in found] == [("7F", "Bar", "127.0.0.1")]


def test_installing_over_the_network(monkeypatch):
    said, answers = [], iter(['{"state": "starting", "percent": 0}', "", '{"state": "done"}'])

    def ask(address, what, text="", timeout=0):
        said.append((what, text))
        return next(answers) if what == "progress" else ""

    monkeypatch.setattr(pc, "ask_jukebox", ask)
    monkeypatch.setattr(pc.time, "sleep", lambda s: None)
    disk = {"path": "/dev/sda", "id": "0123456789abcdef"}
    pc.remote_install("10.0.0.5", disk, "update", True, lambda *a: None)
    lines = said[0][1].splitlines()
    assert lines[:4] == [
        "TARGET=/dev/sda",
        "DISK_ID=0123456789abcdef",
        "MODE=update",
        "SESSION_MUSIC=yes",
    ]
    # The same answers rocola-install takes, none more.
    script = (Path(__file__).resolve().parents[2] / "installer/rocola-install").read_text(
        encoding="utf-8"
    )
    for line in lines:
        assert line.split("=")[0] + "=" in script


def test_an_address_is_not_an_option_of_ssh():
    assert pc.good_address("192.168.0.23") and pc.good_address("rocola-7f.local")
    for bad in ("-oProxyCommand=x", "a b", "", "a;b", "root@x"):
        assert not pc.good_address(bad)


def test_the_disks_a_jukebox_tells_about(monkeypatch):
    disk = {"path": "/dev/sda", "id": "0123456789abcdef", "model": "WD\x1b[2J Blue", "size": 5e11}
    disk |= {"small": False, "used": 9e9, "what": ["Windows"], "rocola": None}
    info = {"rocola": "7F", "version": "0.2.0", "live": True, "disks": [disk]}
    monkeypatch.setattr(pc, "ask_jukebox", lambda *a, **k: json.dumps(info))
    jukebox, disks = pc.remote_info("10.0.0.5")
    assert jukebox.title() == "Rocola 7F"
    assert "\x1b" not in disks[0]["disk"].name and not disks[0]["disk"].empty


def test_texts_are_in_both_languages_and_used():
    code = Path(pc.__file__).read_text(encoding="utf-8")
    body = code.split("_lang = 0", 1)[1]
    for key, texts in pc.TEXTS.items():
        assert len(texts) == 2 and all(texts), key
        built = key.startswith(("step.", "home."))
        assert built or re.search(rf"""["']{re.escape(key)}["']""", body), f"{key} is not used"


def test_the_window_opens_and_goes_through_its_pages(monkeypatch):
    tk = pytest.importorskip("tkinter")
    monkeypatch.setattr(pc, "list_disks", lambda: [])
    try:
        window = pc.Window()
    except tk.TclError:
        pytest.skip("no screen")
    window.root.withdraw()
    disk = pc.Disk("/dev/sdb", "Kingston", 16_000_000_000, inside=["Fotos"], used=5_000_000_000)
    pages = [
        lambda: window._iso({"tag": "v1", "size": 7e8}),
        lambda: window._music(window.home, print),
        lambda: window._keys(window.home, print),
        lambda: window._erase(disk, window.home, print),
        lambda: window._found([pc.Jukebox("10.0.0.5", "7F")]),
        window._switch,
    ]
    for page in pages:
        page()
        window.root.update()
        assert window.box.winfo_children()
    window.root.destroy()


@pytest.mark.skipif(os.name == "nt", reason="needs a pseudo terminal")
def test_the_terminal_version_goes_from_the_menu_to_the_last_question(tmp_path):
    """The real program in a real terminal: an ISO, music, no keys, and a wrong name for the
    stick. What writes is replaced, so nothing can be written."""
    import pty
    import select
    import time

    iso = fake_iso(tmp_path / "r.iso")
    script = tmp_path / "run.py"
    script.write_text(
        f"""import sys
sys.path.insert(0, {str(Path(pc.__file__).parent)!r})
import rocola_pc as pc
pc.latest = lambda: None
disk = pc.Disk("/dev/none", "Kingston X", 16_000_000_000, inside=["Fotos"], used=5_000_000_000)
pc.list_disks = lambda: [disk]
pc.make_stick = lambda job, report, terminal: print("WRITES", job["name"], job["folders"]) or 0
sys.argv = ["rocola_pc.py", "--tui", "--lang", "es"]
pc.main()
"""
    )
    child, fd = pty.fork()
    if child == 0:
        os.environ["TERM"] = "xterm"
        os.execv(sys.executable, [sys.executable, str(script)])
    seen = ""

    def until(text: str) -> None:
        nonlocal seen
        end = time.monotonic() + 10
        while text not in seen:
            assert time.monotonic() < end, seen[-600:]
            if select.select([fd], [], [], 0.2)[0]:
                seen += os.read(fd, 65536).decode("utf-8", "replace")
        seen = seen.split(text, 1)[1]

    def send(text: str) -> None:
        time.sleep(0.1)  # the terminal changes how it reads between one question and the next
        os.write(fd, text.encode())

    def up_to_the_name() -> None:
        until("Preparar un pendrive")
        until("Flechas")
        send("\r")
        until("Un ISO que ya bajé")
        until("Flechas")
        send("\r")
        until("Ruta del ISO")
        send(f"{iso}\r")
        until("Carpeta con música")
        send(f"{tmp_path}\r")
        until("0 canciones")
        until("Carpeta con música")
        send("\r")
        until("Espacio para marcar")
        send("\r")
        until("Kingston X · 16 GB · Fotos · 5 GB ocupados")
        until("Flechas")
        send("\r")
        until("escribí su nombre: Kingston X")

    up_to_the_name()
    send("otro\r")
    until("Ese no es el nombre")
    send("\r")
    up_to_the_name()
    send("kingston x\r")
    until("WRITES Kingston X")
    until("El pendrive está listo")
    send("\r")
    until("Flechas")
    send("\x1b")
    assert os.waitpid(child, 0)[1] == 0
    os.close(fd)
