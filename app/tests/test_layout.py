"""Every scene, with every theme and at every size a jukebox runs at: no text falls off."""

from __future__ import annotations

import time

import pygame
import pytest

from rocola import app as rapp
from rocola import audio, bt, i18n, library, music, panels, setup, system, ui
from rocola import input as rin
from rocola.config import ASSETS_DIR, Config
from rocola.effects import EffectsGovernor
from rocola.jukebox import Coins, Jukebox
from rocola.settings import Settings
from rocola.skin import Skin
from rocola.theme import Theme

# The size each kind of display usually runs at, and the kind.
SCREENS = [((320, 240), "crt15"), ((640, 480), "crt"), ((720, 576), "tv"), ((1280, 720), "lcd")]
THEMES = sorted(p.parent.name for p in (ASSETS_DIR / "themes").glob("*/theme.toml"))
CASES = [(size, display, theme) for theme in THEMES for size, display in SCREENS]
IDS = [f"{theme}-{display}" for _size, display, theme in CASES]

SONGS = [
    {
        "file": f"m/{i}.mp3",
        "Artist": f"Artista con un nombre bastante largo {i % 3}",
        "Album": f"Un disco cuyo título no entra en ninguna pantalla chica {i % 2}",
        "Title": f"Canción número {i} con un título larguísimo para probar el corte",
    }
    for i in range(40)
]


def make_app(size, display, theme):
    app = rapp.RocolaApp.__new__(rapp.RocolaApp)  # no MPD, no loop
    app.theme = Theme.load(ASSETS_DIR / "themes" / theme, display)
    app.skin = Skin(app.theme)
    app.effects = EffectsGovernor()
    app.state = {  # paused, with a next song: the most lines "Now playing" can show
        "song": SONGS[0],
        "status": {"state": "pause", "volume": "100", "elapsed": "61", "duration": "245"},
        "cover": None,
        "next": SONGS[1],
    }
    app.config = Config()
    app.settings = Settings(use="local", name="Un nombre bien largo")  # the most lines
    app.jukebox = Jukebox(app.settings, Coins(ASSETS_DIR / "missing"))
    app.gestures, app.input = rin.Gestures(), rin.InputManager()
    app.scenes = {}
    app.screen = pygame.display.get_surface()
    return app


def scenes(app, monkeypatch):
    monkeypatch.setattr(audio, "available", lambda: True)
    sinks = [
        audio.Sink(f"alsa_output.usb-{i}", f"Salida de audio con descripción muy larga {i}", i == 0)
        for i in range(12)
    ]
    monkeypatch.setattr(audio, "list_sinks", lambda: sinks)
    monkeypatch.setattr(ui.sysinfo, "collect", lambda screen: [("Etiqueta larga", "x" * 200)] * 9)
    monkeypatch.setattr(ui.sysinfo, "is_live", lambda: True)
    monkeypatch.setattr(bt, "available", lambda: False)

    lib = ui.LibraryScene(app)
    lib.songs = SONGS
    lib.stack = library.reopen(SONGS, lib.stack)
    lib.stack.append(library.open_row(lib.view.rows[1]))
    app.scenes["library"] = lib
    queue = [dict(s, duration="200", Id=str(i)) for i, s in enumerate(SONGS)]
    playing = {"state": "play", "song": "0", "nextsong": "1", "elapsed": "20"}

    class MPD:
        def status(self):
            return playing

        def queue(self):
            return queue

    monkeypatch.setattr(app, "mpd_safe", lambda fn: fn(MPD()), raising=False)
    monkeypatch.setattr(music, "room", lambda root: (1_234_567_890, 7_000_000_000))
    empty, broken = ui.LibraryScene(app), ui.LibraryScene(app)
    broken.error = "x"
    out = {"library": lib, "empty": empty, "broken": broken}
    out |= {"nowplaying": ui.NowPlayingScene(app), "menu": panels.MenuScene(app)}
    for name, scene in {
        "owner": panels.OwnerScene,
        "queue": panels.QueueScene,
        "use": panels.UseScene,
        "music": panels.MusicScene,
        "search": panels.SearchScene,
        "name": panels.NameScene,
        "code": panels.CodeScene,
        "wizard": panels.WizardScene,
        "hold": panels.HoldScene,
    }.items():
        out[name] = scene(app)
    for name in ("menu", "owner", "queue", "use", "music", "search", "name", "code", "wizard"):
        out[name].on_enter()
    out["search"].typed("c")
    out["code"].message = i18n.t("code.wait", seconds=30)
    out["wizard"].step = 6  # one that may be skipped, with its long explanation
    lines = [SONGS[0]["Artist"], i18n.t("music.frees", n=1234, size="560 MB")]
    lines.append(i18n.t("music.no_way_back"))
    out["hold"].ask(i18n.t("header.delete"), lines, 3, print, "music", "legend.hold_delete")
    out["owner"].notice = "No se pudo abrir el instalador: " + "motivo largo " * 10
    out["audio"] = ui.AudioScene(app)
    out["info"] = ui.InfoScene(app)
    tester = ui.InputTestScene(app)
    tester.lines = ["Tecla: return  ->  select"] * 12
    out["inputtest"] = tester
    out["btpair"] = ui.BtPairScene(app)
    out |= system_scenes(app, monkeypatch, lib)
    return out


def system_scenes(app, monkeypatch, lib):
    """Installing, the type of screen and the network keys, with the longest of everything."""
    disk = {"path": "/dev/sda", "id": "x", "model": "Un disco de marca larga 1234", "size": 5e11}
    disk |= {"small": False, "used": 212e9, "what": ["Windows", "Fotos 2009", "Música", "Backup"]}
    old = disk | {"rocola": {"version": "0.1.3", "songs": 4321}}
    key = {"fp": "SHA256:" + "x" * 43, "name": "notebook-de-alguien"}
    files = {
        "disks": {"disks": [disk | {"rocola": None}, old, disk | {"small": True}] * 3},
        "display": {"kind": "lcd", "mode": "auto"},
        "keys": {"accepted": [key] * 3},
        "install": {"state": "running", "percent": 63, "step": "music", "remote": True}
        | {"started": time.time() - 300},
        "install-music": {"done": 1234, "total": 4321},
    }
    monkeypatch.setattr(system, "read", lambda name: files.get(name, {}))
    monkeypatch.setattr(system, "ask", lambda *a, **k: None)
    monkeypatch.setattr(system, "short_name", lambda: "7F")
    monkeypatch.setattr(music, "size_of", lambda root, files: 5_600_000_000)
    out = {}
    for step in ("looking", "disk", "mode", "music"):
        scene = out[f"install-{step}"] = setup.InstallScene(app)
        scene.on_enter()
        scene.disks, scene.disk = files["disks"]["disks"], old
        scene._old = files["disks"]
        scene._go(step)
    out["install-disk"].notice = i18n.t("install.small_detail")
    for name in ("running", "done", "failed"):
        scene = out[f"installing-{name}"] = setup.InstallingScene(app)
        scene.old = {}
        if name != "running":
            told = {"state": name, "error": "rsync: write failed on /mnt: No space left (28)"}
            monkeypatch.setattr(scene, "status", lambda told=told: told)
    for name, scene in {"screen": setup.ScreenScene, "keys": setup.KeysScene}.items():
        out[name] = scene(app)
        out[name].on_enter()
    out["testcard"] = setup.TestCardScene(app)
    out["testcard"].on_enter()
    for name, start in {
        "hold-install": lambda: out["install-mode"].choose("new"),
        "hold-update": lambda: out["install-mode"].choose("update"),
        "hold-key": lambda: setup.offer_key(app, key),
        "hold-remove": lambda: out["keys"].choose(key["fp"]),
    }.items():
        lib.songs = []  # straight to the last question
        scene = out[name] = panels.HoldScene(app)
        ask = lambda *a, on_no=None, scene=scene: scene.ask(*a, on_no)  # noqa: E731
        monkeypatch.setattr(app, "ask_hold", ask, raising=False)
        monkeypatch.setattr(app, "scene_name", lambda: "library", raising=False)
        start()
        lib.songs = SONGS
    return out


@pytest.mark.parametrize("lang", i18n.LANGUAGES)
@pytest.mark.parametrize("device", ["keyboard", "buttons"])
@pytest.mark.parametrize(("size", "display", "theme"), CASES, ids=IDS)
def test_no_scene_cuts_text(size, display, theme, device, lang, monkeypatch):
    i18n.set_language(lang)
    pygame.init()
    screen = pygame.display.set_mode(size)
    app = make_app(size, display, theme)
    app.input.device = device
    bounds = app.theme.safe_rect(size)  # inside the margin of the display, not just the screen
    cut = []
    real, real_legend = app.skin.text, app.skin.legend

    def recorded(surface, text, *args, **kwargs):
        rect = real(surface, text, *args, **kwargs)
        if not bounds.contains(rect):
            cut.append(f"{name}: {text[:30]!r} at {tuple(rect)}")
        return rect

    def legend(surface, rect, items):
        drawn = real_legend(surface, rect, items)
        if not bounds.contains(drawn) or len(items) and not drawn.w:
            cut.append(f"{name}: legend at {tuple(drawn)}")
        return drawn

    app.skin.text = recorded
    app.skin.legend = legend
    for name, scene in scenes(app, monkeypatch).items():
        if name in ("audio", "info", "btpair"):
            scene.on_enter()
        scene.draw(screen)
    pygame.quit()
    assert not cut


@pytest.mark.parametrize(("size", "display", "theme"), CASES, ids=IDS)
def test_the_selector_shows_a_page_of_cards_inside_the_safe_area(size, display, theme, monkeypatch):
    pygame.init()
    screen = pygame.display.set_mode(size)
    app = make_app(size, display, theme)
    safe = app.theme.safe_rect(size)
    cards = []
    real = app.skin.card

    def recorded(surface, rect, code, *args, **kwargs):
        cards.append((code, pygame.Rect(rect)))
        return real(surface, rect, code, *args, **kwargs)

    app.skin.card = recorded
    lib = scenes(app, monkeypatch)["library"]
    lib.stack = lib.stack[:1]  # the artists: "All songs" and three of them
    lib.songs = SONGS * 3  # and on an album, more songs than fit on a page
    lib.stack = library.reopen(lib.songs, lib.stack)
    lib.stack.append(library.open_row(lib.view.rows[0]))
    lib.view.index = 0
    lib.draw(screen)
    pygame.quit()
    columns, rows = app.theme.profile.cards
    assert [code for code, _r in cards] == [f"A{i}" for i in range(1, columns * rows + 1)]
    rects = [r for _c, r in cards]
    assert all(safe.contains(r) for r in rects)
    assert not any(a.colliderect(b) for i, a in enumerate(rects) for b in rects[i + 1 :])
    assert len({r.x for r in rects}) == columns  # two columns, A1 at the top of the left one
    assert rects[1].y > rects[0].y and rects[rows].x > rects[0].x


@pytest.mark.parametrize("lang", i18n.LANGUAGES)
@pytest.mark.parametrize(("size", "display", "theme"), CASES, ids=IDS)
def test_the_signs_fit_over_any_screen(size, display, theme, lang):
    i18n.set_language(lang)
    pygame.init()
    screen = pygame.display.set_mode(size)
    skin = make_app(size, display, theme).skin
    safe = skin.safe_rect(screen)
    long = "Agregada: Un artista con un nombre largo — Una canción que tampoco entra"
    signs = [
        skin.notice(screen, long, i18n.t("notice.board_detail"), 0.4),
        skin.volume_sign(screen, i18n.t("nowplaying.volume"), 100),
        skin.letter_sign(screen, "Ñ"),
    ]
    pygame.quit()
    assert all(safe.contains(r) for r in signs)
