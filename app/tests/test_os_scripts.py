"""The Python scripts of the system image (os/rootfs-overlay/usr/local/bin), without root."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
from importlib.machinery import SourceFileLoader
from pathlib import Path

import pytest

BIN = Path(__file__).resolve().parents[2] / "os/rootfs-overlay/usr/local/bin"


def load(name):
    loader = SourceFileLoader(name.replace("-", "_"), str(BIN / name))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


# --- rocola-keys ---------------------------------------------------------------

needs_keygen = pytest.mark.skipif(not shutil.which("ssh-keygen"), reason="no ssh-keygen here")


@pytest.fixture
def keys(tmp_path, monkeypatch):
    monkeypatch.setenv("ROCOLA_ROOT", str(tmp_path / "root"))
    (tmp_path / "root/run/rocola").mkdir(parents=True)
    return load("rocola-keys")


@pytest.fixture
def stick(tmp_path):
    folder = tmp_path / "stick/Claves"
    folder.mkdir(parents=True)
    for name, comment in (("yo", "bauti@notebook"), ("amigo", "")):
        args = ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", comment]
        subprocess.run([*args, "-f", str(folder / name)], check=True)
        (folder / name).rename(tmp_path / f"{name}.private")
    return folder.parent


def state(keys):
    return json.loads(keys.STATE.read_text())


@needs_keygen
def test_a_key_is_offered_and_enters_only_when_accepted(keys, stick):
    keys.main(["offer", str(stick)])
    offered = state(keys)["offered"]
    assert sorted(k["name"] for k in offered) == ["amigo", "bauti@notebook"]
    assert not keys.AUTHORIZED.exists()
    mark = next(k["fp"] for k in offered if k["name"] == "bauti@notebook")
    keys.REQUEST.write_text(f"accept {mark}")
    keys.main(["apply"])
    now = state(keys)
    assert [k["name"] for k in now["accepted"]] == ["bauti@notebook"]
    assert [k["name"] for k in now["offered"]] == ["amigo"]
    assert oct(keys.AUTHORIZED.stat().st_mode & 0o777) == "0o600"
    keys.REQUEST.write_text(f"refuse {now['offered'][0]['fp']}")
    keys.main(["apply"])
    assert state(keys)["offered"] == []
    keys.main(["offer", str(stick)])  # plugged again: only the one that is not in
    assert [k["name"] for k in state(keys)["offered"]] == ["amigo"]
    keys.REQUEST.write_text(f"remove {mark}")
    keys.main(["apply"])
    assert state(keys)["accepted"] == [] and "ssh-" not in keys.AUTHORIZED.read_text()


@needs_keygen
def test_the_boot_sticks_own_keys_enter_by_themselves(keys, stick):
    keys.AUTHORIZED.parent.mkdir(parents=True)
    keys.AUTHORIZED.write_text("# a note, and no newline at the end")
    for _ in range(2):
        keys.main(["trust", str(stick)])
        assert len(state(keys)["accepted"]) == 2
    assert len(keys.AUTHORIZED.read_text().splitlines()) == 3


@needs_keygen
def test_what_is_not_a_plain_key_never_enters(keys, stick, tmp_path):
    good = (stick / "Claves/yo.pub").read_text().strip()
    kind, body, _ = good.split()
    bad = {
        "options": f'command="rm -rf /" {good}',
        "private": (tmp_path / "yo.private").read_text(),
        "cut": f"{kind} {body[:40]} yo",
        "text": "hola",
    }
    for name, text in bad.items():
        (stick / f"Claves/{name}.pub").write_text(text)
    (stick / "Claves/link.pub").symlink_to("/etc/passwd")
    assert len(keys.in_folder(stick)) == 2
    assert keys.parse(f"{good}\x07\x1b[2J")[2] == "bauti@notebook[2J"  # nothing odd on screen


def test_the_app_can_only_ask_by_fingerprint(keys, tmp_path):
    for text in (
        "accept ssh-ed25519 AAAA",
        "accept SHA256:../../x",
        "delete SHA256:" + "a" * 43,
        "",
    ):
        keys.REQUEST.write_text(text)
        assert keys.request() is None, text
    keys.REQUEST.unlink()
    (tmp_path / "other").write_text("accept SHA256:" + "a" * 43)
    keys.REQUEST.symlink_to(tmp_path / "other")
    assert keys.request() is None


# --- rocola-disk-probe -----------------------------------------------------------


@pytest.fixture
def probe():
    return load("rocola-disk-probe")


def part(label=None, fstype="ext4", kind=None):
    return {
        "type": "part",
        "path": "/dev/x",
        "label": label,
        "fstype": fstype,
        "parttypename": kind,
    }


def disk(*parts, size=500_000_000_000):
    base = {"path": "/dev/sda", "type": "disk", "size": size, "model": "Seagate  Barracuda "}
    return base | {"serial": "S1", "children": list(parts)}


def test_what_would_be_lost_is_said_in_words(probe):
    found = {"System": {"what": "Windows", "used": 212}, "Data": {"folders": ["Fotos"], "used": 8}}
    efi = part("ESP", "vfat", "EFI System")
    out = probe.describe(
        disk(efi, part("System"), part("Data")),
        lambda p: found.get(p["label"], {"folders": ["EFI"]}),
    )
    assert (out["model"], out["what"], out["used"]) == (
        "Seagate Barracuda",
        ["Windows", "Fotos"],
        220,
    )
    assert not out["small"] and "rocola" not in out
    empty = probe.describe(disk(size=8_000_000_000), None, lambda d: 0)
    assert empty["small"] and empty["parts"] == 0 and not empty["unread"]


def test_what_could_not_be_looked_at_is_never_called_empty(probe):
    assert probe.describe(disk(), None, lambda d: 4)["unread"]  # the kernel sees partitions
    assert probe.describe(disk(part(None, None)), lambda p: {}, lambda d: 1)["unread"]
    boot = part(None, None, "BIOS boot")
    assert not probe.describe(disk(boot), lambda p: {}, lambda d: 1)["unread"]


@pytest.mark.skipif(not list(Path("/sys/class/block").glob("*/*/partition")), reason="no disks")
def test_lsblk_says_the_partitions_inside_their_disk(probe):
    """With this machine's own disks: a made up answer hid that they came apart."""
    disks = [d for d in probe.listing() if d["type"] == "disk"]
    assert disks and all(len(d.get("children") or []) >= probe.kernel_parts(d) for d in disks)


def test_a_jukebox_is_known_by_its_partitions(probe):
    found = {"rocola-root": {"what": "Rocola", "version": "0.1.3"}, "music": {"songs": 1240}}
    parts = [part(None, None), part("ESP"), part("rocola-root"), part("music")]
    look = lambda p: found.get(p["label"], {})  # noqa: E731
    assert probe.describe(disk(*parts), look)["rocola"] == {"version": "0.1.3", "songs": 1240}
    del found["rocola-root"]  # an update cut half way: the music is still there
    assert probe.describe(disk(*parts), look)["rocola"] == {"version": "", "songs": 1240}
    assert "rocola" not in probe.describe(disk(part("music")), look)  # another layout


def test_the_id_changes_with_the_disk(probe):
    one = probe.disk_id(disk())
    assert one == probe.disk_id(disk() | {"path": "/dev/sdb"})
    assert one != probe.disk_id(disk() | {"serial": "S2"}) and len(one) == 16


def test_looking_inside_a_partition(probe, tmp_path):
    (tmp_path / "Fotos").mkdir()
    (tmp_path / ".hidden").mkdir()
    (tmp_path / "System Volume Information").mkdir()
    assert probe.look_inside(tmp_path) == {"folders": ["Fotos"]}
    (tmp_path / "etc").mkdir()
    (tmp_path / "etc/os-release").write_text('PRETTY_NAME="x"\nNAME="Debian GNU/Linux"\n')
    assert probe.look_inside(tmp_path) == {"what": "Debian GNU/Linux"}
    (tmp_path / "Windows/System32").mkdir(parents=True)
    assert probe.look_inside(tmp_path) == {"what": "Windows"}


# --- rocola-beacon and rocola-hostname ---------------------------------------------


def test_the_beacon_never_answers_more_than_it_is_asked():
    beacon = load("rocola-beacon")
    assert set(json.loads(beacon.answer())) == {"rocola", "name", "version", "live"}
    assert len(beacon.answer()) < beacon.SIZE


def test_each_jukebox_has_its_own_short_name(tmp_path):
    def name(*macs):
        root = tmp_path / "-".join(m[-2:] for m in macs)
        for i, mac in enumerate(macs):
            card = root / f"sys/class/net/eth{i}"
            (card / "device").mkdir(parents=True)
            (card / "address").write_text(mac + "\n")
        (root / "sys/class/net/lo").mkdir()
        (root / "etc").mkdir()
        env = {"ROCOLA_ROOT": str(root), "PATH": "/usr/bin:/bin"}
        subprocess.run(["bash", str(BIN / "rocola-hostname")], env=env, check=True)
        short = (root / "run/rocola-system/name").read_text().strip()
        assert (root / "etc/hostname").read_text() == f"rocola-{short.lower()}\n"
        assert f"rocola-{short.lower()}" in (root / "etc/hosts").read_text()
        return short

    one = name("52:54:00:00:00:01")
    assert len(one) == 2 and one != name("52:54:00:00:00:02")
