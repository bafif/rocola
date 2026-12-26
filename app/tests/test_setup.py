"""Installing on a disk, the type of screen, the network keys and the copy of a stick: the app's
side of the files in /run, driven with real events."""

from __future__ import annotations

import json

import pytest
from test_panels import BACK, SELECT, app, button, stick  # noqa: F401

from rocola import library, setup, system

FP = "SHA256:" + "x" * 43
DISK = {"path": "/dev/sda", "id": "ata-1", "model": "WD Blue", "size": 500_107_862_016}
DISK |= {"small": False, "used": 212_000_000_000, "what": ["Windows", "Fotos"], "rocola": None}


@pytest.fixture
def pc(app, monkeypatch, tmp_path):  # noqa: F811
    """The app with a pretend system: what it asked for, and what root answers."""
    monkeypatch.setattr(system, "RUN", tmp_path / "app")
    monkeypatch.setattr(system, "SYSTEM", tmp_path / "root")
    monkeypatch.setattr(setup, "time", app.clock_)
    app.asked, app.reopened, app.restarted = [], 0, 0

    def ask(unit, name="", text="", wait=0.0):
        app.asked.append((unit, name, text))
        return app.fails

    def tell(name, **data):
        folder = system.RUN if name == "import" else system.SYSTEM
        folder.mkdir(exist_ok=True)
        (folder / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
        app.clock_.now += 1
        app._check_system(app.clock_.now)
        app._draw()

    app.fails = None
    app.tell = tell
    monkeypatch.setattr(system, "ask", ask)
    monkeypatch.setattr(app, "reopen", lambda: setattr(app, "reopened", 1))
    monkeypatch.setattr(app, "restart_pc", lambda: setattr(app, "restarted", 1))
    return app


def look(pc, *disks):
    pc.scenes["library"].songs = []
    pc.set_scene("install")
    pc._draw()
    assert pc.scene.step == "looking"
    pc.tell("disks", disks=list(disks))


def answers(pc):
    unit, name, text = pc.asked[-1]
    assert (unit, name) == (system.INSTALLER, "install.conf")
    return dict(line.split("=", 1) for line in text.splitlines())


def test_a_disk_in_use_takes_five_seconds_of_choose(pc):
    look(pc, DISK)
    button(pc, SELECT)
    assert pc.scene_name() == "hold"
    assert any("Windows" in line for line in pc.scene.lines)
    button(pc, SELECT, 4.5)
    assert pc.scene_name() == "hold"
    button(pc, SELECT, 5.3)
    assert pc.scene_name() == "installing"
    got = answers(pc)
    assert (got["TARGET"], got["DISK_ID"], got["MODE"]) == ("/dev/sda", "ata-1", "new")
    assert got["SESSION_MUSIC"] == "no"


def test_an_empty_disk_asks_for_less(pc):
    look(pc, DISK | {"used": 0, "what": []})
    button(pc, SELECT)
    assert pc.scene.seconds == 3.0


def test_back_from_the_last_question_returns_to_the_disks(pc):
    look(pc, DISK)
    button(pc, SELECT)
    button(pc, BACK)
    assert (pc.scene_name(), pc.scene.step) == ("install", "disk")


def test_a_disk_with_a_jukebox_offers_to_update_it(pc):
    look(pc, DISK | {"rocola": {"version": "0.1.3", "songs": 40}})
    button(pc, SELECT)
    assert pc.scene.step == "mode"
    button(pc, SELECT)
    button(pc, SELECT, 3.3)
    assert answers(pc)["MODE"] == "update"


def test_the_music_of_the_trial_is_only_copied_if_told(pc):
    look(pc, DISK)
    pc.scenes["library"].songs = [{"file": "Muestra/a.ogg"}, {"file": "Pendrive/b.mp3"}]
    button(pc, SELECT)
    assert pc.scene.step == "music"
    assert len(pc.scene._loaded()) == 1
    button(pc, SELECT)
    button(pc, SELECT, 5.3)
    assert answers(pc)["SESSION_MUSIC"] == "yes"


def test_a_small_disk_is_not_used(pc):
    look(pc, DISK | {"small": True})
    button(pc, SELECT)
    assert pc.scene_name() == "install" and pc.scene.notice


def test_no_disks_and_no_answer(pc):
    look(pc)
    assert [k for k, *_ in pc.scene.items] == ["back"]
    pc.set_scene("library")
    pc.fails = "denied"
    pc.set_scene("install")
    assert pc.scene.step == "disk" and pc.scene.notice


def test_the_end_of_the_installation(pc):
    pc.tell("install", state="done", percent=100)  # of another try: not believed
    pc.scenes["installing"].begin(None)
    pc.set_scene("installing")
    assert pc.scene.status()["state"] == "running"
    button(pc, BACK)
    assert pc.scene_name() == "installing"
    pc.tell("install", state="done", percent=100, started=5)
    button(pc, SELECT)
    assert pc.restarted


def test_a_failed_installation_goes_back_to_the_menu(pc):
    pc.scenes["installing"].begin("Access denied")
    pc.set_scene("installing")
    pc._draw()
    button(pc, SELECT)
    assert pc.scene_name() == "owner"


def test_an_installer_that_never_starts_is_said(pc):
    pc.scenes["installing"].begin(None)
    pc.clock_.now += 31
    assert pc.scenes["installing"].status()["state"] == "failed"


def test_installing_from_another_computer_takes_the_screen(pc):
    pc.tell("install", state="running", percent=3, step="copy", remote=False)
    assert pc.scene_name() == "library"
    pc.tell("install", state="running", percent=4, step="copy", remote=True)
    assert pc.scene_name() == "installing"
    assert pc.scene.status()["percent"] == 4


def test_a_key_from_a_stick_is_accepted_holding_choose(pc):
    pc.tell("keys", accepted=[], offered=[{"fp": FP, "name": "notebook"}])
    assert pc.scene_name() == "hold"
    button(pc, SELECT, 5.3)
    assert pc.asked == [(system.KEYS, "keys.request", f"accept {FP}")]
    assert pc.scene_name() == "library"


def test_a_key_is_refused_with_back(pc):
    pc.tell("keys", accepted=[], offered=[{"fp": FP, "name": ""}])
    button(pc, BACK)
    assert pc.asked == [(system.KEYS, "keys.request", f"refuse {FP}")]


def test_a_key_waits_while_installing(pc):
    pc.set_scene("installing")
    pc.tell("keys", accepted=[], offered=[{"fp": FP, "name": ""}])
    assert pc.scene_name() == "installing"
    pc.set_scene("library")
    pc._check_system(pc.clock_.now)
    assert pc.scene_name() == "hold"


def test_information_leads_to_the_keys_and_takes_them_out(pc):
    pc.tell("keys", accepted=[{"fp": FP, "name": "notebook"}], offered=[])
    pc.set_scene("info")
    assert any("notebook" in value for _label, value in pc.scene.rows)
    button(pc, SELECT)
    assert pc.scene_name() == "keys"
    button(pc, SELECT)
    button(pc, SELECT, 2.3)
    assert pc.asked == [(system.KEYS, "keys.request", f"remove {FP}")]


def test_changing_the_screen_opens_the_app_again(pc):
    pc.tell("display", kind="lcd", mode="auto", kms=True)
    pc.set_scene("screen")
    stick(pc, y=1)
    button(pc, SELECT)
    assert pc.asked == [(system.SCREEN, "display.request", "try vga")]
    assert pc.reopened


def test_a_screen_that_could_not_change_is_said(pc):
    pc.set_scene("screen")
    pc.fails = "denied"
    button(pc, SELECT)
    assert pc.scene.notice and not pc.reopened


def test_the_test_card_goes_back_by_itself(pc):
    pc.set_scene("testcard")
    pc._draw()
    pc.clock_.now += 15.1
    pc._draw()
    pc._draw()
    assert pc.asked == [(system.SCREEN, "display.request", "revert")]
    assert pc.reopened


def test_any_button_keeps_the_screen(pc):
    pc.set_scene("testcard")
    button(pc, 6)
    assert pc.asked == [(system.SCREEN, "display.request", "confirm")]
    assert pc.scene_name() == "library"


@pytest.mark.parametrize("state", ["done", "full", "removed", "nothing"])
def test_the_copy_of_a_stick_is_told(pc, state):
    pc.tell("import", state="copying", done=3, total=10)
    assert pc.overlay and pc._import_shown
    pc.tell("import", state=state, done=10, total=10, new=8, same=2, failed=0)
    assert pc.overlay and not pc._import_shown


def test_the_copy_does_not_cover_another_notice(pc):
    pc.notify("otra cosa")
    shown = pc.overlay
    pc.tell("import", state="copying", done=3, total=10)
    assert pc.overlay is shown


def test_samples_leave_when_there_is_own_music():
    sample, own = {"file": "Muestra/a.ogg"}, {"file": "Queen/b.mp3"}
    assert library.without_samples([sample]) == [sample]
    assert library.without_samples([sample, own]) == [own]


def test_a_broken_status_file_is_nothing(pc):
    system.SYSTEM.mkdir()
    (system.SYSTEM / "install.json").write_text('{"state": "run', encoding="utf-8")
    assert system.read("install") == {}
    (system.SYSTEM / "name").write_text("7F\n", encoding="utf-8")
    assert system.short_name() == "7F"


def test_the_end_of_a_copy_is_told_once_even_if_the_app_opens_again(tmp_path, monkeypatch):
    monkeypatch.setattr(system, "RUN", tmp_path)
    (tmp_path / "import.json").write_text(json.dumps({"id": 7, "state": "done", "new": 3}))
    assert "import" in system.Watch().news(10.0)
    assert "import" not in system.Watch().news(10.0)
    (tmp_path / "import.json").write_text(json.dumps({"id": 8, "state": "done", "new": 1}))
    assert "import" in system.Watch().news(10.0)


def test_a_disk_that_could_not_be_read_is_not_empty():
    unread = {"used": 0, "what": [], "unread": True}
    assert not setup.is_empty(unread) and setup.contents(unread) != setup.contents({"used": 0})
    assert setup.is_empty({"used": 0, "what": [], "unread": False})
