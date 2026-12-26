"""The screens of the menus: the guests' and the owner's, the queue, the search, the music on
the disk, the use of the jukebox, its buttons, and the ones that ask to hold a button.

Everything here works with a stick and a single button: a list moves with the stick, choosing
does what the row says, and to the left goes back.
"""

from __future__ import annotations

import subprocess
import threading
import time
from pathlib import Path

import pygame

from . import input as actions
from . import jukebox, library, music, sysinfo
from .i18n import language, next_language, t
from .settings import NAME_MAX, Controls
from .ui import PanelScene

MOVE = ("stick_v", actions.UP, "legend.move")
CHOOSE = ("button", actions.SELECT, "legend.choose")
BACK = ("button", actions.BACK, "legend.back")
CHANGE = ("stick_h", actions.LEFT, "legend.change")


def megabytes(size: int) -> str:
    """A size as people say it: "560 MB", "1,2 GB"."""
    if size >= 1_000_000_000:
        text = f"{size / 1_000_000_000:.1f}"
        return f"{text.replace('.', ',') if language() == 'es' else text} GB"
    return f"{max(1, round(size / 1_000_000)) if size else 0} MB"


class ListScene(PanelScene):
    """A panel with a list: `rows()` gives (key, text, value) and `choose(key)` acts."""

    TITLE = "header.menu"
    LEGEND = [MOVE, CHOOSE, BACK]
    PARENT = "library"  # where Back goes

    def __init__(self, app):
        super().__init__(app)
        self.index = 0
        self.top = 0
        self.notice: str | None = None  # why the last option failed, below the list
        self.items: list[tuple[str, str, str]] = []

    def rows(self) -> list[tuple[str, str, str]]:
        raise NotImplementedError

    def choose(self, key: str) -> None: ...

    def change(self, key: str, step: int) -> bool:
        """The stick to a side on a row; False when the row has nothing to change."""
        return False

    def intro(self) -> str:
        return ""

    def reload(self) -> None:
        self.items = self.rows()
        self.index = max(0, min(self.index, len(self.items) - 1))
        self.app.dirty = True

    def on_enter(self) -> None:
        self.index = self.top = 0
        self.notice = None
        self.reload()

    def leave(self) -> None:
        self.app.set_scene(self.PARENT)

    def current(self) -> str:
        return self.items[self.index][0] if self.items else ""

    def handle(self, action: str) -> None:
        count = len(self.items)
        if action == actions.UP and count:
            self.index = (self.index - 1) % count
        elif action == actions.DOWN and count:
            self.index = (self.index + 1) % count
        elif action in (actions.LEFT, actions.RIGHT):
            step = 1 if action == actions.RIGHT else -1
            if count and self.change(self.current(), step):
                self.reload()
            elif action == actions.LEFT:
                self.leave()
        elif action == actions.SELECT and count:
            self.notice = None
            self.choose(self.current())
        elif action in (actions.BACK, actions.MENU):
            self.leave()
        else:
            super().handle(action)

    def draw(self, surface) -> None:
        h = surface.get_height()
        skin = self.skin
        area = self._frame(surface, t(self.TITLE))
        small = max(13, h // 26)
        if self.intro():
            for line in skin.wrap(self.intro(), small, area.w):
                skin.text(surface, line, area.topleft, small, "dim", max_width=area.w)
                step = skin.line_height(small)
                area = pygame.Rect(area.x, area.y + step, area.w, area.h - step)
            area = pygame.Rect(area.x, area.y + 6, area.w, area.h - 6)
        if self.notice:
            size = skin.line_height(small) + 4
            pos = (area.centerx, area.bottom - size + 2)
            skin.text(surface, self.notice, pos, small, "alert", "body", area.w, "center")
            area = pygame.Rect(area.x, area.y, area.w, area.h - size)
        size = max(16, h // 20)
        line = skin.line_height(size)
        # The gaps shrink first and then the list scrolls: letters stay readable on a tube.
        pitch = max(line + 2, min(line + max(6, h // 40), area.h // max(1, len(self.items))))
        fits = max(1, area.h // pitch)
        overflows = fits < len(self.items)
        if overflows:  # room for the marks that say there is more above or below
            mark = max(4, h // 60)
            area = area.inflate(0, -2 * (mark + 3))
            fits = max(1, area.h // pitch)
        self.top = min(max(self.index - fits + 1, min(self.top, self.index)), self.index)
        self.top = max(0, min(self.top, len(self.items) - fits))
        if overflows:
            if self.top:
                skin.more(surface, (area.centerx, area.y - 3), mark, up=True)
            if self.top + fits < len(self.items):
                skin.more(surface, (area.centerx, area.y + fits * pitch + 1), mark, up=False)
        for i in range(self.top, min(self.top + fits, len(self.items))):
            _key, text, value = self.items[i]
            y = area.y + (i - self.top) * pitch
            tone = "normal"
            if i == self.index:
                skin.cursor_bar(surface, pygame.Rect(area.x, y, area.w, pitch - 2))
                tone = "selected"
            y += (pitch - 2 - line) // 2
            right = area.right - 8
            if value:
                spare = skin.text(
                    surface,
                    value,
                    (right, y),
                    size,
                    tone if i == self.index else "dim",
                    max_width=area.w * 11 // 20,
                    align="right",
                )
                right = spare.x - 12
            skin.text(surface, text, (area.x + 8, y), size, tone, max_width=right - area.x - 8)
        self._legend(surface)


class MenuScene(ListScene):
    """The guests' menu: the queue and the search. The owner's opens holding Menu. On the USB
    stick, where whoever is trying it is the owner, it is one more line here."""

    def rows(self):
        out = [("queue", t("menu.queue"), ""), ("search", t("menu.search"), "")]
        manager = self.app.input
        playing = self.app.state["status"].get("state") == "play"
        if manager.device == "buttons":  # what the board has no button for
            if not manager.has(actions.PLAYPAUSE) and self.app.jukebox.allows("pause"):
                out.append(("pause", t("legend.pause" if playing else "legend.play"), ""))
            if not manager.has(actions.PLAYPAUSE) and self.app.jukebox.allows("skip"):
                out.append(("skip", t("legend.next"), ""))
        if self.app.jukebox.allows("volume"):
            out.append(
                ("volume", t("nowplaying.volume"), self.app.state["status"].get("volume", ""))
            )
        if sysinfo.is_live():
            out.append(("owner", t("menu.owner"), ""))
        return out + [("back", t("menu.back"), "")]

    def change(self, key, step):
        if key != "volume":
            return False
        self.app.transport(actions.VOLUP if step > 0 else actions.VOLDOWN)
        return True

    def choose(self, key):
        if key == "pause":
            self.app.transport(actions.PLAYPAUSE)
        elif key == "skip":
            self.app.transport(actions.NEXT)
        elif key == "owner":
            self.app.open_owner()
        elif key == "back":
            self.leave()
        elif key != "volume":
            self.app.set_scene(key)
        if key in ("pause", "skip"):
            self.app.poll_soon()
            self.leave()


class OwnerScene(ListScene):
    """The owner's menu: everything a guest does not even see."""

    TITLE = "header.owner"

    def rows(self):
        app = self.app
        out = [("audio", t("menu.audio"), ""), ("music", t("menu.music"), "")]
        out += [("theme", t("menu.theme"), app.theme_name())]
        out += [("language", t("menu.language"), t("menu.language_name"))]
        use = t("use.venue" if app.settings.venue else "use.home")
        out += [("use", t("menu.use"), use), ("wizard", t("menu.wizard"), "")]
        out += [("inputtest", t("menu.inputtest"), ""), ("screen", t("menu.screen"), "")]
        out += [("info", t("menu.info"), "")]
        if sysinfo.is_live():  # an installed jukebox has nothing to clone from
            out.append(("install", t("menu.install"), ""))
        return out + [("off", t("menu.off"), ""), ("back", t("menu.back"), "")]

    def on_enter(self):
        # Coming back from one of its screens, the cursor is where it was left.
        kept = self.index if self.app.came_from in self.app.OWNER_SCENES else 0
        super().on_enter()
        self.index = min(kept, len(self.items) - 1)

    def change(self, key, step):
        if key == "theme":
            self.app.next_theme(step)
        elif key == "language":
            self.app.change_language(next_language(language()))
        else:
            return False
        return True

    def choose(self, key):
        if self.change(key, 1):
            self.reload()
        elif key == "off":
            self.app.ask_hold(
                t("header.off"),
                [t("off.question"), t("off.detail")],
                2.0,
                self.app.power_off,
                back="owner",
                legend="legend.hold_off",
            )
        elif key == "back":
            self.leave()
        else:
            self.app.set_scene(key)


class QueueScene(ListScene):
    """What is playing and what waits, with when each song starts. Holding Choose takes a song
    out of the queue, where guests may."""

    TITLE = "header.queue"
    PARENT = "nowplaying"
    HOLD_S = 1.0
    wants_hold = True

    def __init__(self, app):
        super().__init__(app)
        self._key: tuple | None = None

    @property
    def LEGEND(self):  # noqa: N802 - the same name as the constant of the other scenes
        remove = ("button", actions.SELECT, "legend.hold_remove")
        return [MOVE, remove, BACK] if self._removable() else [MOVE, BACK]

    def _removable(self) -> bool:
        return self.app.jukebox.allows("remove") and self.index > 0 and len(self.items) > 1

    def rows(self):
        got: list = [[], {}]

        def ask(mpd):
            got[1] = mpd.status()
            got[0] = mpd.queue()

        self.app.mpd_safe(ask)
        songs, status = got
        ahead = jukebox.waiting(songs, status)
        pos = status.get("song", "")
        out = []
        if pos.isdigit() and int(pos) < len(songs):
            now = library.fill_in(songs[int(pos)])
            out.append(("", t("queue.now", song=library.song_label(now)), ""))
        when = jukebox.starts_in(songs, status, ahead)
        for song, seconds in zip(ahead, when):
            minutes = round(seconds / 60)
            text = t("queue.minutes", n=minutes) if minutes else t("queue.soon")
            out.append((song.get("Id", ""), library.song_label(library.fill_in(song)), text))
        return out or [("", t("queue.empty"), "")]

    def draw(self, surface) -> None:
        status = self.app.state["status"]
        key = (status.get("playlist"), status.get("song"), int(time.monotonic()) // 15)
        if key != self._key:  # something was queued, or time went by
            self._key = key
            self.reload()
        held = self.app.gestures.held(actions.SELECT, time.monotonic())
        if held and self._removable() and held >= self.HOLD_S:
            song = self.current()
            self.app.gestures.reset()
            self.app.mpd_safe(lambda c: c.remove_id(song))
            self.app.notify(t("queue.removed"))
            self.reload()
        super().draw(surface)

    @property
    def animating(self) -> bool:
        return self.app.gestures.held(actions.SELECT, time.monotonic()) > 0


class HoldScene(PanelScene):
    """Something that cannot be undone: it says what, and Choose held long enough does it.
    Letting go before, or any other control, does nothing."""

    wants_hold = True

    def ask(self, title, lines, seconds, on_yes, back, legend, on_no=None) -> None:
        self.title, self.lines, self.seconds = title, lines, seconds
        self.on_no = on_no
        self.on_yes, self.back, self.legend = on_yes, back, legend
        self._done = False

    def on_enter(self):
        self._done = False

    def _legend_items(self):
        return self.app.legend_items([("button", actions.SELECT, self.legend), BACK])

    def handle(self, action):
        if action in (actions.BACK, actions.LEFT, actions.MENU) and not self._done:
            if self.on_no is not None:
                self._done = True
                self.on_no()
            else:
                self.app.set_scene(self.back)

    @property
    def animating(self) -> bool:
        return self.app.gestures.held(actions.SELECT, time.monotonic()) > 0

    def draw(self, surface) -> None:
        h = surface.get_height()
        skin = self.skin
        area = self._frame(surface, self.title)
        held = self.app.gestures.held(actions.SELECT, time.monotonic())
        big, body = max(18, h // 14), max(14, h // 22)
        y = area.y + area.h // 12
        for i, line in enumerate(self.lines):
            size, tone = (big, "alert") if i == 0 else (body, "normal")
            for part in skin.wrap(line, size, area.w):
                rect = skin.text(surface, part, (area.centerx, y), size, tone, align="center")
                y = rect.bottom + max(2, h // 100)
            y += max(2, h // 80)
        rail = pygame.Rect(0, 0, area.w * 4 // 5, max(12, h // 24))
        rail.midbottom = (area.centerx, area.bottom - skin.line_height(body) - 6)
        skin.bar(surface, rail, held / self.seconds)
        text = t("hold.release") if held else t("hold.hint", seconds=round(self.seconds))
        skin.text(
            surface, text, (area.centerx, rail.bottom + 2), body, "dim", "body", area.w, "center"
        )
        self._legend(surface)
        if held >= self.seconds and not self._done:
            self._done = True
            self.app.gestures.reset()
            self.on_yes()


class KeyboardScene(PanelScene):
    """Letters to pick with the stick, or to type with a keyboard. Base of the search and of
    the name on the marquee."""

    LETTERS = "ABCDEFGHIJKLMNÑOPQRSTUVWXYZ0123456789"
    COLUMNS = 10
    KEYS = [*LETTERS, " ", "<"]  # and at the end, a space and rub out
    LEGEND = [
        MOVE,
        ("button", actions.SELECT, "legend.letter"),
        ("button", actions.BACK, "legend.back"),
    ]
    LIMIT = 24
    TITLE = "header.search"

    def __init__(self, app):
        super().__init__(app)
        self.text = ""
        self.at = 0

    def changed(self) -> None: ...

    def leave(self) -> None:
        self.app.set_scene("menu")

    def typed(self, char: str) -> bool:
        """A key of a real keyboard; True when it was for the text."""
        if char == "\b":
            if not self.text:
                return False  # with nothing to rub out, it is the Back key
            self.text = self.text[:-1]
        elif char.isalnum() or (char == " " and self.text) or (char in "-.&'!" and self.text):
            self.text = (self.text + char.upper())[: self.LIMIT]
        else:
            return char == " "
        self.changed()
        self.app.dirty = True
        return True

    def _move(self, action: str) -> None:
        count = len(self.KEYS)
        row, column = divmod(self.at, self.COLUMNS)
        if action == actions.LEFT:
            self.at = (self.at - 1) % count
        elif action == actions.RIGHT:
            self.at = (self.at + 1) % count
        else:
            rows = -(-count // self.COLUMNS)
            row = (row + (1 if action == actions.DOWN else -1)) % rows
            self.at = min(row * self.COLUMNS + column, count - 1)

    def _press(self) -> None:
        key = self.KEYS[self.at]
        self.typed("\b" if key == "<" else key)

    def _draw_keys(self, surface, area: pygame.Rect, focus: bool) -> int:
        """The text so far and the letters; the y where they end."""
        h = surface.get_height()
        skin = self.skin
        size = max(18, h // 15)
        shown = self.text + "_"
        drawn = skin.text(surface, shown, area.topleft, size, "alert", max_width=area.w)
        top = drawn.bottom + max(3, h // 100)
        rows = -(-len(self.KEYS) // self.COLUMNS)
        cell_w = area.w // self.COLUMNS
        letter = max(14, h // 22)
        cell_h = max(skin.line_height(letter) + 2, h // 15)
        for i, key in enumerate(self.KEYS):
            row, column = divmod(i, self.COLUMNS)
            box = pygame.Rect(area.x + column * cell_w, top + row * cell_h, cell_w - 2, cell_h - 2)
            on = focus and i == self.at
            if on:
                skin.cursor_bar(surface, box)
            name = {" ": t("keys.space"), "<": t("keys.delete")}.get(key, key)
            fit = letter if len(name) == 1 else skin.shrink_to(letter, box.h)
            y = box.y + (box.h - skin.line_height(fit)) // 2
            tone = "selected" if on else "normal"
            skin.text(surface, name, (box.centerx, y), fit, tone, "body", box.w, "center")
        return top + rows * cell_h


class SearchScene(KeyboardScene):
    """Find an artist or a song by the start of any of its words."""

    def __init__(self, app):
        super().__init__(app)
        self.results: list[library.Row] = []
        self.picked: int | None = None  # the result under the cursor; None on the letters

    def on_enter(self):
        self.text, self.at, self.picked, self.results = "", 0, None, []

    def changed(self):
        self.picked = None
        self.results = library.search(self.app.scenes["library"].songs, self.text)

    def handle(self, action):
        last_row = self.at // self.COLUMNS == (len(self.KEYS) - 1) // self.COLUMNS
        if action in (actions.BACK, actions.MENU):
            if self.picked is not None:
                self.picked = None
            else:
                self.leave()
        elif self.picked is not None:
            if action == actions.DOWN:
                self.picked = min(self.picked + 1, len(self.results) - 1)
            elif action in (actions.UP, actions.LEFT):
                self.picked = self.picked - 1 if self.picked and action == actions.UP else None
            elif action == actions.SELECT:
                self._open(self.results[self.picked])
        elif action == actions.DOWN and last_row and self.results:
            self.picked = 0
        elif action in actions.DIRECTIONS:
            self._move(action)
        elif action == actions.SELECT:
            if self.app.input.device == "keyboard" and self.results:
                self._open(self.results[0])  # typed, and then Enter
            else:
                self._press()
        else:
            super().handle(action)

    def _open(self, row: library.Row) -> None:
        if row.is_folder:
            self.app.scenes["library"].open_artist(row)
            self.app.set_scene("library")
        else:
            self.app.choose([row.song])

    def draw(self, surface) -> None:
        area = self._frame(surface, t(self.TITLE))
        y = self._draw_keys(surface, area, self.picked is None) + 4
        h = surface.get_height()
        size = max(14, h // 22)
        pitch = self.skin.line_height(size) + 2
        fits = max(0, (area.bottom - y) // pitch)
        if self.text and not self.results and fits:
            self.skin.text(surface, t("search.nothing"), (area.x + 8, y), size, "dim")
        first = max(0, (self.picked or 0) - fits + 1)
        for i, row in enumerate(self.results[first : first + fits], first):
            tone = "normal"
            if i == self.picked:
                self.skin.cursor_bar(surface, pygame.Rect(area.x, y, area.w, pitch))
                tone = "selected"
            count = library.card_text(row)[1] if row.is_folder else ""
            right = area.right - 8
            if count:
                mark = tone if i == self.picked else "dim"
                right = self.skin.text(surface, count, (right, y), size, mark, align="right").x - 10
            self.skin.text(
                surface, row.label, (area.x + 8, y), size, tone, max_width=right - area.x - 8
            )
            y += pitch
        self._legend(surface)


class NameScene(KeyboardScene):
    """The name on the marquee, for a jukebox that is somebody's."""

    TITLE = "header.name"
    LIMIT = NAME_MAX
    KEYS = [*KeyboardScene.LETTERS, " ", "<", "ok"]

    def on_enter(self):
        self.text, self.at = self.app.settings.name, 0

    def leave(self):
        self.app.set_scene("use")

    def _save(self) -> None:
        self.app.settings.set("name", " ".join(self.text.split()))
        self.app.set_scene("use")

    def handle(self, action):
        if action in (actions.BACK, actions.MENU):
            self.leave()
        elif action in actions.DIRECTIONS:
            self._move(action)
        elif action == actions.SELECT:
            if self.KEYS[self.at] == "ok" or self.app.input.device == "keyboard":
                self._save()
            else:
                self._press()

    def draw(self, surface) -> None:
        area = self._frame(surface, t(self.TITLE))
        y = self._draw_keys(surface, area, True)
        size = max(13, surface.get_height() // 26)
        if y + self.skin.line_height(size) <= area.bottom:
            text = t("name.hint")
            self.skin.text(surface, text, (area.x, y + 4), size, "dim", max_width=area.w)
        self._legend(surface)


class CodeScene(PanelScene):
    """Four digits picked with the stick: up and down change one, to the right goes to the
    next. It opens the owner's menu, or sets the code that will."""

    LEGEND = [
        ("stick_v", actions.UP, "legend.digit"),
        ("stick_h", actions.LEFT, "legend.next_digit"),
        BACK,
    ]
    WAIT_S = 30.0  # after three wrong tries

    def __init__(self, app):
        super().__init__(app)
        self.digits = [0, 0, 0, 0]
        self.at = 0
        self.setting = False
        self.wrong = 0
        self.locked_until = 0.0
        self.message = ""

    def on_enter(self):
        self.digits, self.at, self.message = [0, 0, 0, 0], 0, ""

    def handle(self, action):
        if action in (actions.BACK, actions.MENU):
            self.app.set_scene("use" if self.setting else "library")
            return
        if time.monotonic() < self.locked_until:
            return
        if action == actions.UP:
            self.digits[self.at] = (self.digits[self.at] + 1) % 10
        elif action == actions.DOWN:
            self.digits[self.at] = (self.digits[self.at] - 1) % 10
        elif action == actions.LEFT:
            self.at = max(0, self.at - 1)
        elif action in (actions.RIGHT, actions.SELECT):
            if self.at < 3:
                self.at += 1
            else:
                self._enter("".join(map(str, self.digits)))

    def typed(self, char: str) -> bool:
        if not (char.isascii() and char.isdecimal()) or time.monotonic() < self.locked_until:
            return False
        self.digits[self.at] = int(char)
        self.handle(actions.RIGHT)
        self.app.dirty = True
        return True

    def _enter(self, code: str) -> None:
        if self.setting:
            self.app.settings.set("code", code)
            self.app.set_scene("use")
            self.app.notify(t("code.saved"), t("code.saved_detail"), 8)
        elif code == self.app.settings.code:
            self.wrong = 0
            self.app.enter_owner()
        else:
            self.wrong += 1
            self.on_enter()
            self.message = t("code.wrong")
            if self.wrong >= 3:
                self.wrong = 0
                self.locked_until = time.monotonic() + self.WAIT_S
                self.message = t("code.wait", seconds=round(self.WAIT_S))

    def draw(self, surface) -> None:
        h = surface.get_height()
        area = self._frame(surface, t("header.code"))
        body = max(14, h // 22)
        text = t("code.set" if self.setting else "code.ask")
        y = area.y + area.h // 10
        for line in self.skin.wrap(text, body, area.w):
            rect = self.skin.text(surface, line, (area.centerx, y), body, "dim", align="center")
            y = rect.bottom
        size = max(28, h // 7)
        cell = area.w // 6
        y += max(6, h // 30)
        for i, digit in enumerate(self.digits):
            box = pygame.Rect(
                area.centerx + (i - 2) * cell, y, cell - 6, self.skin.line_height(size)
            )
            tone = "normal"
            if i == self.at:
                self.skin.cursor_bar(surface, box)
                tone = "selected"
            self.skin.text(surface, str(digit), (box.centerx, y), size, tone, align="center")
        y += self.skin.line_height(size) + max(6, h // 30)
        if self.message:
            self.skin.text(
                surface, self.message, (area.centerx, y), body, "alert", "body", area.w, "center"
            )
        self._legend(surface)


class UseScene(ListScene):
    """How the jukebox is used: at home or in a venue, and everything that depends on it."""

    TITLE = "header.use"
    PARENT = "owner"
    LEGEND = [MOVE, CHANGE, CHOOSE, BACK]

    def rows(self):
        s = self.app.settings
        yes = {True: t("yes"), False: t("no")}
        out = [("use", t("use.use"), t("use.venue" if s.venue else "use.home"))]
        if s.venue:
            out += [
                ("songs_per_coin", t("use.songs_per_coin"), str(s.songs_per_coin)),
                ("guests_skip", t("use.guests_skip"), yes[s.guests_skip]),
                ("guests_pause", t("use.guests_pause"), yes[s.guests_pause]),
                ("guests_volume", t("use.guests_volume"), yes[s.guests_volume]),
                ("coins", t("use.coins"), str(self.app.jukebox.coins.total)),
            ]
        limit = str(s.queue_limit) if s.queue_limit else t("use.no_limit")
        out += [
            ("queue_limit", t("use.queue_limit"), limit),
            ("after_queue", t("use.after_queue"), t(f"use.after_{s.after_queue}")),
            ("start_sound", t("use.start_sound"), yes[s.start_sound]),
            ("name", t("use.name"), s.name or t("use.name_theme")),
            ("code", t("use.code"), t("use.code_set") if s.code else t("no")),
        ]
        return out + [("back", t("menu.back"), "")]

    def intro(self):
        return t("use.venue_note") if self.app.settings.venue else ""

    def change(self, key, step):
        if key in ("back", "name", "code", "coins"):
            return False
        self.app.settings.cycle(key, step)
        return True

    def choose(self, key):
        if self.change(key, 1):
            self.reload()
        elif key == "name":
            self.app.set_scene("name")
        elif key == "code":
            if self.app.settings.code:  # taking it out is choosing it again
                self.app.settings.set("code", "")
                self.reload()
            else:
                self.app.scenes["code"].setting = True
                self.app.set_scene("code")
        elif key == "back":
            self.leave()


class MusicScene(ListScene):
    """The artists on the disk with what each one takes, and the room that is left. Choosing
    one shows its records, and choosing one of those asks before deleting it."""

    TITLE = "header.music"
    PARENT = "owner"

    def __init__(self, app):
        super().__init__(app)
        self.artist: str | None = None  # whose records are shown; None for the artists
        self.groups: dict[str, list[str]] = {}
        self._sizes: dict[str, int] = {}
        self._work: threading.Thread | None = None
        self._result: tuple[int, int] | None = None

    @property
    def root(self) -> Path:
        return self.app.music_root()

    def on_enter(self):
        if self.app.came_from != "hold":
            self.artist = None
        super().on_enter()

    def _measure(self, songs) -> int:
        """Bytes, asked once per song: a big library on an old disk takes a while."""
        for song in songs:
            uri = song["file"]
            if uri not in self._sizes:
                self._sizes[uri] = music.size_of(self.root, [uri])
        return sum(self._sizes[s["file"]] for s in songs)

    def rows(self):
        if self._work is not None:
            return [("", t("music.deleting"), "")]
        songs = self.app.scenes["library"].songs
        self.groups = {}
        out = []
        if self.artist is None:
            groups = [(n or t("library.unknown_artist"), n, s) for n, s in library.by_artist(songs)]
            out.append(("update", t("music.update"), ""))
        else:
            mine = [s for s in songs if library.artist_of(s) == self.artist]
            groups = [
                (t("music.record", name=n or t("library.unknown_album")), n, s)
                for n, s in library.by_album(mine)
            ]
            if len(groups) != 1:
                groups.insert(0, (t("music.everything"), None, mine))
        for label, name, group in groups:
            key = f"{'artist' if self.artist is None else 'record'}:{name}"
            self.groups[key] = [s["file"] for s in group]
            count = t("library.one_song") if len(group) == 1 else t("library.songs", n=len(group))
            out.append((key, label, f"{count} · {megabytes(self._measure(group))}"))
        return out + [("back", t("menu.back"), "")]

    def intro(self):
        free, total = music.room(self.root)
        if not total:
            return ""
        songs = len(self._sizes) or 1
        average = max(1_000_000, sum(self._sizes.values()) // songs) if self._sizes else 5_000_000
        return t(
            "music.room", free=megabytes(free), total=megabytes(total), songs=round(free / average)
        )

    def leave(self):
        if self.artist is not None:
            self.artist = None
            self.index = 0
            self.reload()
        else:
            super().leave()

    def choose(self, key):
        if key == "back":
            self.leave()
        elif key == "update":
            self.app.mpd_safe(lambda c: c.update())
            self.app.notify(t("music.updating"))
        elif key.startswith("artist:"):
            self.artist = key.partition(":")[2]
            self.index = 0
            self.reload()
        elif key in self.groups:
            self._confirm(self.groups[key], self.items[self.index][1])

    def _confirm(self, uris: list[str], name: str) -> None:
        size = megabytes(sum(self._sizes.get(u, 0) for u in uris))
        artist = self.artist or t("library.unknown_artist")
        self.app.ask_hold(
            t("header.delete"),
            [artist, name, t("music.frees", n=len(uris), size=size), t("music.no_way_back")],
            3.0,
            lambda: self._delete(uris),
            back="music",
            legend="legend.hold_delete",
        )

    def _delete(self, uris: list[str]) -> None:
        self._result = None

        def work() -> None:
            self._result = music.delete(self.root, uris)

        self._work = threading.Thread(target=work, daemon=True)
        self._work.start()
        self.app.set_scene("music")

    @property
    def animating(self) -> bool:
        return self._work is not None

    def draw(self, surface) -> None:
        if self._work is not None and not self._work.is_alive():
            self._work = None
            done, failed = self._result or (0, 0)
            self.app.mpd_safe(lambda c: c.update())
            text = t("music.deleted", n=done)
            self.app.notify(text, t("music.not_deleted", n=failed) if failed else "")
            self.artist = None
            self.app.scenes["library"].forget(self._gone())
            self.reload()
        super().draw(surface)

    def _gone(self) -> set[str]:
        """Songs of the library that are not on the disk any more: MPD takes a while to say."""
        songs = self.app.scenes["library"].songs
        return {s["file"] for s in songs if not (self.root / s["file"]).exists()}


class WizardScene(PanelScene):
    """«Configurar botones»: it asks for each control and learns whatever is touched, the stick
    included. A stick and one button are enough: what is not there is skipped by waiting."""

    STEPS = [
        actions.UP,
        actions.DOWN,
        actions.LEFT,
        actions.RIGHT,
        actions.SELECT,
        actions.BACK,
        actions.MENU,
        actions.PLAYPAUSE,
        actions.VOLDOWN,
        actions.VOLUP,
        actions.COIN,
        actions.OWNER,
    ]
    NEEDED = (actions.UP, actions.DOWN, actions.SELECT)
    SKIP_S = 10.0

    def __init__(self, app):
        super().__init__(app)
        self.back = "owner"
        self._restart()

    def _restart(self) -> None:
        self.learned = Controls()
        self.step = 0
        self.since = time.monotonic()
        self.message = ""

    def on_enter(self):
        self._restart()

    @property
    def animating(self) -> bool:
        return True  # the countdown

    fps = 4

    @property
    def asking(self) -> str:
        return self.STEPS[self.step]

    def control(self, control: tuple, pressed: bool) -> None:
        """Whatever was touched, as InputManager names it."""
        if not pressed:
            return
        self.app.dirty = True
        if self.learned.knows(control):
            self.message = t("wizard.taken")
            self.since = time.monotonic()
            return
        self.learned.learn(control, self.asking)
        self._next()

    def _next(self) -> None:
        self.message = ""
        self.since = time.monotonic()
        self.step += 1
        if self.step >= len(self.STEPS):
            self.step = len(self.STEPS) - 1
            self._finish(True)

    def _finish(self, ok: bool) -> None:
        if ok:
            self.app.learn_controls(self.learned)
            self.app.notify(t("wizard.saved"), self._how(), 10)
        else:
            self.app.notify(t("wizard.nothing"))
        self.app.set_scene(self.back)

    def _how(self) -> str:
        """What to hold for what the board has no button for."""
        if self.app.gestures.one_button:
            return t("wizard.one_button")
        return t("wizard.no_menu") if self.app.gestures.no_menu else ""

    def draw(self, surface) -> None:
        left = self.SKIP_S - (time.monotonic() - self.since)
        if left <= 0:
            if self.asking in self.NEEDED:
                self._finish(False)
                return
            self._next()
            if self.app.scene is not self:
                return
            left = self.SKIP_S
        h = surface.get_height()
        skin = self.skin
        area = self._frame(surface, t("header.wizard"))
        body = max(14, h // 22)
        y = area.y
        asked = t("wizard.push" if self.step < 4 else "wizard.press")
        y = skin.text(
            surface, asked, (area.centerx, y), body, "dim", "body", area.w, "center"
        ).bottom
        big = skin.fit_size(max(20, h // 9), area.w, "title", 16)
        name = t(f"wizard.{self.asking}")
        y = skin.text(
            surface, name, (area.centerx, y), big, "alert", "title", area.w, "center"
        ).bottom
        if self.message:
            text, tone = self.message, "alert"
        elif self.asking in self.NEEDED:
            text, tone = t("wizard.cancel", seconds=max(1, round(left))), "dim"
        else:
            text, tone = t("wizard.skip", seconds=max(1, round(left))), "dim"
        said = skin.wrap(text, body, area.w)
        foot = area.bottom - skin.line_height(body) * len(said)
        for i, line in enumerate(said):
            at = (area.centerx, foot + i * skin.line_height(body))
            skin.text(surface, line, at, body, tone, "body", area.w, "center")
        # The controls, with the ones already done lit and marked OK.
        columns = 6
        rows = -(-len(self.STEPS) // columns)
        small = max(11, h // 32)
        cell_w, cell_h = area.w // columns, max(1, (foot - y - 6) // rows)
        for i, step in enumerate(self.STEPS):
            row, column = divmod(i, columns)
            x, top = area.x + column * cell_w + cell_w // 2, y + 6 + row * cell_h
            r = max(5, min(cell_w // 5, (cell_h - skin.line_height(small)) // 2 - 1))
            done = i < self.step
            has = step in {
                *self.learned.buttons.values(),
                *self.learned.stick.values(),
                *self.learned.keys.values(),
            }
            row_rect = pygame.Rect(x - r, top, 2 * r, 2 * r)
            skin.lamps(surface, row_rect, [has or i == self.step])
            mark = "OK" if has else ("—" if done else "")
            if mark:
                size = skin.shrink_to(small, 2 * r)
                at = (x, top + r - skin.line_height(size) // 2)
                skin.text(surface, mark, at, size, "selected" if has else "dim", align="center")
            tone = "normal" if i == self.step or has else "dim"
            label = t(f"wizard.short.{step}")
            skin.text(surface, label, (x, top + 2 * r), small, tone, "body", cell_w - 4, "center")


def power_off(verb: str = "poweroff") -> str | None:
    """Turn the PC off (or restart it: "reboot"); what went wrong, or None when it is on its
    way."""
    try:
        r = subprocess.run(
            ["systemctl", verb, "--no-ask-password"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return str(exc)
    return None if r.returncode == 0 else ((r.stderr or r.stdout).strip() or str(r.returncode))
