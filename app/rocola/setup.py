"""The screens that set the jukebox up: installing it on a disk, the type of screen with its test
card, and the keys for network access. A stick and one button are enough for all of them.
"""

from __future__ import annotations

import time

import pygame

from . import input as actions
from . import library, music, system
from .i18n import language, t
from .panels import BACK, ListScene, megabytes
from .ui import PanelScene

# From this many bytes used on, a disk is not "empty" (a formatted one has a little of its own).
EMPTY = 200_000_000


def disk_size(size: int) -> str:
    """As printed on the disk's label: "500 GB", "1 TB"."""
    if size >= 1_000_000_000_000:
        text = f"{size / 1e12:.1f}".rstrip("0").rstrip(".")
        return f"{text.replace('.', ',') if language() == 'es' else text} TB"
    return f"{round(size / 1e9)} GB"


def contents(disk: dict) -> str:
    """What a disk has inside, in words: "Windows, Fotos · 212 GB used"."""
    names = ", ".join(disk.get("what", [])[:4])
    if disk.get("unread"):
        names = f"{names}, {t('install.unread')}" if names else t("install.unread")
    if disk.get("used", 0) < EMPTY and "Windows" not in names:
        return names or t("install.empty")
    used = t("install.used", size=megabytes(disk["used"]))
    return f"{names} · {used}" if names else used


def is_empty(disk: dict) -> bool:
    said = (disk.get(k) for k in ("rocola", "what", "unread"))
    return disk.get("used", 0) < EMPTY and not any(said)


class InstallScene(ListScene):
    """Installing on a disk, a question at a time: which disk, update or start over, and what to
    do with the music loaded while trying it. The last word is holding Choose for five seconds
    with the disk in sight. What touches the disk is installer/rocola-install."""

    TITLE = "header.install"
    WAIT_S = 60.0

    def __init__(self, app):
        super().__init__(app)
        self.step = "looking"
        self.disks: list[dict] = []
        self.disk: dict = {}
        self.mode = "new"
        self.music = False
        self._since = 0.0
        self._old: dict = {}

    def on_enter(self):
        if self.app.came_from == "hold" and self.disk:  # Back from the last question
            self._go("music" if self._loaded() else "disk")
            return
        self.disk, self.step = {}, "looking"
        self._since = time.monotonic()
        self._old = system.read("disks")
        failed = system.ask(system.PROBE, wait=0)
        super().on_enter()
        if failed:
            self.step, self.notice = "disk", t("install.no_probe")

    def _go(self, step: str) -> None:
        self.step, self.index, self.top, self.notice = step, 0, 0, None
        self.reload()

    @property
    def animating(self) -> bool:
        return self.step == "looking"

    fps = 4

    def intro(self) -> str:
        if self.step == "looking":
            return t("install.looking")
        if self.step == "disk":
            return t("install.which") if self.disks else t("install.no_disks")
        if self.step == "mode":
            found = self.disk["rocola"]
            key = "install.found" if found["version"] else "install.found_cut"
            return t(key, version=found["version"], n=found["songs"]) + " " + t("install.keeps")
        return t("install.music", n=len(self._loaded()))

    def rows(self):
        if self.step == "disk":
            out = []
            for i, disk in enumerate(self.disks):
                inside = t("install.small") if disk["small"] else contents(disk)
                name = disk["model"] or disk["path"]
                out.append((f"disk:{i}", name, f"{disk_size(disk['size'])} · {inside}"))
            return out + [("back", t("menu.back"), "")]
        if self.step == "mode":
            return [
                ("update", t("install.update"), t("install.update_detail")),
                ("new", t("install.new"), t("install.new_detail")),
            ]
        if self.step == "music":
            root = self.app.music_root()
            size = music.size_of(root, [s["file"] for s in self._loaded()])
            no = "install.music_no_update" if self.mode == "update" else "install.music_no"
            return [
                ("yes", t("install.music_yes"), megabytes(size)),
                ("no", t(no), ""),
            ]
        return []

    def _loaded(self) -> list[dict]:
        """The songs that came in while trying it, without the sample ones."""
        return [s for s in self.app.scenes["library"].songs if not library.is_sample(s)]

    def leave(self) -> None:
        if self.step == "music" and self.disk.get("rocola"):
            self._go("mode")
        elif self.step in ("music", "mode"):
            self._go("disk")
        else:
            super().leave()

    def choose(self, key):
        if key == "back":
            self.leave()
        elif key.startswith("disk:"):
            self.disk = self.disks[int(key[5:])]
            if self.disk["small"]:
                self.notice = t("install.small_detail")
            else:
                self.mode = "new"
                self._after("disk")
        elif self.step == "mode":
            self.mode = key
            self._after("mode")
        else:
            self.music = key == "yes"
            self._after("music")

    def _after(self, step: str) -> None:
        if step == "disk" and self.disk.get("rocola"):
            self._go("mode")
        elif step in ("disk", "mode") and self._loaded():
            self._go("music")
        else:
            if step != "music":
                self.music = False
            self._confirm()

    def _confirm(self) -> None:
        name = f"{self.disk['model'] or self.disk['path']} · {disk_size(self.disk['size'])}"
        if self.mode == "update":
            lines = [name, t("install.will_update"), t("install.keeps")]
            seconds = 3.0
        elif is_empty(self.disk):
            lines, seconds = [name, t("install.will_use_empty")], 3.0
        else:
            lines = [name, t("install.will_erase"), t("install.inside", what=contents(self.disk))]
            seconds = 5.0
        self.app.ask_hold(
            t("header.install"), lines, seconds, self._start, "install", "legend.hold_install"
        )

    def _start(self) -> None:
        answers = {
            "TARGET": self.disk["path"],
            "DISK_ID": self.disk["id"],
            "MODE": self.mode,
            "SESSION_MUSIC": "yes" if self.music else "no",
            "DISPLAY": system.read("display").get("mode", "auto"),
            "LANG": language(),
        }
        text = "".join(f"{k}={v}\n" for k, v in answers.items())
        self.disk = {}
        self.app.scenes["installing"].begin(system.ask(system.INSTALLER, "install.conf", text))
        self.app.set_scene("installing")

    def draw(self, surface) -> None:
        if self.step == "looking":
            found = system.read("disks")
            late = time.monotonic() - self._since
            # The same disks as last time give the same file: after a moment it is believed.
            if found and (found != self._old or late > 6) or late > self.WAIT_S:
                self.disks = found.get("disks", [])
                self._go("disk")
        super().draw(surface)


class InstallingScene(PanelScene):
    """The disk being written: how far it is, how long is left, and not to turn it off."""

    LOST_S = 30.0  # with no news this long from the start, it did not start
    fps = 2

    def __init__(self, app):
        super().__init__(app)
        self.begin(None)

    def begin(self, failed: str | None) -> None:
        self.failed = failed
        self.since = time.monotonic()
        self.old = system.read("install")  # of another try

    def status(self) -> dict:
        now = system.read("install")
        if self.failed is not None:
            return {"state": "failed", "error": self.failed}
        if now and now != self.old:
            self.old = {}
            return now
        if time.monotonic() - self.since > self.LOST_S:
            return {"state": "failed", "error": t("install.no_start")}
        return {"state": "running", "percent": 0, "step": "partition"}

    @property
    def animating(self) -> bool:
        return self.status().get("state") == "running"

    def _legend_items(self):
        state = self.status().get("state")
        if state == "done":
            return self.app.legend_items([("button", actions.SELECT, "legend.restart")])
        return self.app.legend_items([BACK]) if state == "failed" else []

    def handle(self, action):
        state = self.status().get("state")
        if state == "done" and action == actions.SELECT:
            self.app.restart_pc()
        elif state == "failed" and action in (actions.SELECT, actions.BACK, actions.MENU):
            self.app.set_scene("owner")

    def draw(self, surface) -> None:
        now = self.status()
        h = surface.get_height()
        skin = self.skin
        state = now.get("state")
        titles = {"done": "header.installed", "failed": "header.install"}
        area = self._frame(surface, t(titles.get(state, "header.installing")))
        body, big = max(14, h // 21), max(20, h // 11)
        if state == "failed":
            lines = [
                (t("install.failed"), big * 3 // 4, "alert"),
                (t("install.failed_do"), body, "normal"),
            ]
            lines.append((str(now.get("error", "")), max(12, h // 28), "dim"))
        elif state == "done":
            lines = [
                (t("install.done"), big * 3 // 4, "alert"),
                (t("install.done_do"), body, "normal"),
            ]
        else:
            step = t(f"install.step.{now.get('step') or 'partition'}")
            extra = system.read("install-music") if now.get("step") == "music" else {}
            if extra.get("total"):
                step = t("install.step.music_n", done=extra["done"], total=extra["total"])
            first = t("install.remote") if now.get("remote") else step
            lines = [(first, body, "normal"), (t("install.keep_on"), big, "alert")]
        y = area.y + area.h // 12
        for text, size, tone in lines:
            for part in skin.wrap(text, size, area.w):
                rect = skin.text(surface, part, (area.centerx, y), size, tone, align="center")
                y = rect.bottom
            y += max(4, h // 40)
        if state in ("failed", "done"):
            self._legend(surface)
            return
        percent = max(0, min(100, int(now.get("percent", 0))))
        rail = pygame.Rect(0, y + h // 30, area.w * 4 // 5, max(12, h // 20))
        rail.centerx = area.centerx
        skin.bar(surface, rail, percent / 100)
        text = f"{percent} %"
        minutes = self._left(now, percent)
        if minutes:
            text += " · " + (
                t("install.left_one") if minutes == 1 else t("install.left", n=minutes)
            )
        rect = skin.text(
            surface, text, (area.centerx, rail.bottom + 4), body, "dim", align="center"
        )
        short = system.short_name()
        if now.get("remote") and short:
            skin.text(
                surface,
                t("install.short_name", name=short),
                (area.centerx, rect.bottom + 4),
                body,
                align="center",
            )

    @staticmethod
    def _left(now: dict, percent: int) -> int:
        """Minutes left, from how long it took so far; 0 while it is too soon to say."""
        gone = time.time() - now.get("started", time.time())
        if percent < 12 or gone < 20:
            return 0
        return max(1, round(gone * (100 - percent) / percent / 60))


class ScreenScene(ListScene):
    """«Tipo de pantalla». Changing it puts the new signal on trial: the jukebox opens again with
    the test card, and with no button in 15 seconds the signal of before comes back."""

    TITLE = "header.screen"
    TYPES = (
        ("auto", "auto"),
        ("vga", "vga"),
        ("crt15 ntsc", "crt15_60"),
        ("crt15 pal", "crt15_50"),
        ("tv", "tv"),
    )

    def intro(self):
        return t("screen.intro")

    def rows(self):
        now = system.read("display")
        out = []
        for key, name in self.TYPES:
            mine = key.split()[0] == now.get("mode") and (now.get("mode") != "crt15")
            out.append((key, t(f"screen.{name}"), t("screen.current") if mine else ""))
        return out + [("back", t("menu.back"), "")]

    def choose(self, key):
        if key == "back":
            self.leave()
            return
        kms = system.read("display").get("kms", True)
        failed = system.ask(system.SCREEN, "display.request", f"try {key}", wait=30)
        if failed:
            self.notice = t("screen.failed")
        elif key.startswith("crt15") and not kms:
            self.notice = t("screen.safe_mode")
        else:
            self.app.reopen()


class TestCardScene:
    """A card to see if the picture is right: a frame at the edges, a circle that must be round
    and a grey scale. Any button keeps the signal."""

    __test__ = False  # its name is not a pytest class
    SECONDS = 15.0
    animating = True
    fps = 4

    def __init__(self, app):
        self.app = app
        self.since = 0.0
        self._answered = False

    def on_enter(self) -> None:
        self.since = time.monotonic()
        self._answered = False

    def control(self, _control, down: bool) -> None:
        if down and not self._answered:
            self._answered = True
            system.ask(system.SCREEN, "display.request", "confirm")
            self.app.set_scene("library")

    def handle(self, action) -> None: ...

    def draw(self, surface) -> None:
        left = self.SECONDS - (time.monotonic() - self.since)
        if left <= 0 and not self._answered:
            self._answered = True
            system.ask(system.SCREEN, "display.request", "revert", wait=30)
            self.app.reopen()
        lines = [t("screen.card"), t("screen.card_wait", seconds=max(0, round(left)))]
        self.app.skin.test_card(surface, lines)


class KeysScene(ListScene):
    """The keys that may enter over the network; holding Choose on one takes it out."""

    TITLE = "header.keys"
    PARENT = "info"

    def intro(self):
        return t("keys.intro") if len(self.items) > 1 else t("keys.none")

    def rows(self):
        found = system.read("keys").get("accepted", [])
        out = [(k["fp"], k["name"] or k["fp"][-12:], t("keys.remove")) for k in found]
        return out + [("back", t("menu.back"), "")]

    def choose(self, key):
        if key == "back":
            self.leave()
            return
        name = next(text for k, text, _v in self.items if k == key)
        lines = [name, t("keys.remove_detail")]
        yes = lambda: self._remove(key)  # noqa: E731
        self.app.ask_hold(t("header.keys"), lines, 2.0, yes, "keys", "legend.hold_remove_key")

    def _remove(self, key: str) -> None:
        failed = system.ask(system.KEYS, "keys.request", f"remove {key}", wait=10)
        self.app.set_scene("info")
        self.app.notify(t("keys.failed") if failed else t("keys.removed"))


def offer_key(app, key: dict) -> None:
    """A stick brought a key: on screen, whose it is and what it can do; five seconds of
    Choose accept it, and Back does not."""
    app.gestures.reset()  # Choose may be down already, for something else
    back = app.scene_name() if app.scene_name() != "hold" else "library"

    def answer(verb: str, says: str) -> None:
        failed = system.ask(system.KEYS, "keys.request", f"{verb} {key['fp']}", wait=10)
        app.set_scene(back)
        app.notify(t("keys.failed") if failed else t(says))

    lines = [key["name"] or key["fp"][-12:], t("keys.offer"), t("keys.offer_detail")]
    app.ask_hold(
        t("header.keys"),
        lines,
        5.0,
        lambda: answer("accept", "keys.accepted"),
        back,
        "legend.hold_accept",
        on_no=lambda: answer("refuse", "keys.refused"),
    )
