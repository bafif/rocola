"""Escenas de la UI: biblioteca, now-playing, menú y las pantallas del operador.

Cada escena maneja acciones (ver input.py) y se dibuja con skin.py: dice qué va
(una tarjeta, una línea de texto «dim», el cursor) y el tema decide cómo se ve.
Ninguna escena nombra un color, una fuente ni una imagen.
"""

from __future__ import annotations

import io
import math
import threading
import time

import pygame

from . import audio, bt, library, music, sysinfo, system
from . import input as actions
from .i18n import t
from .skin import chase, progress


class Scene:
    # True while something on it moves: the app then draws every frame instead of resting.
    animating = False
    scanlines = False
    shows_time = False  # it says how far the song has gone

    def __init__(self, app):
        self.app = app

    @property
    def skin(self):
        return self.app.skin

    def on_enter(self) -> None: ...

    def handle(self, action: str) -> None:
        """An action this screen has no use of its own for: the music's buttons work here too."""
        self.app.transport(action)

    # What the legend at the bottom shows here: (control, action, text).
    LEGEND: list[tuple[str, str, str]] = []

    def _legend_items(self) -> list[tuple[str, str, str]]:
        return self.app.legend_items(self.LEGEND)

    def draw(self, surface) -> list | None:
        """Draw the scene; the rects that changed, or None when the whole screen did."""


class PanelScene(Scene):
    """A screen of the operator panel (menu, audio, information, controls, Bluetooth): the same
    theme in its sober version, with a plain background, the text font, no artwork and no
    effects, and everything inside the display's safe area."""

    @staticmethod
    def _hint_size(surface) -> int:
        return max(13, surface.get_height() // 26)

    def _frame(self, surface, title: str, hint: bool = True) -> pygame.Rect:
        """The background and the header; the rect left for the scene (above the hint line)."""
        h = surface.get_height()
        safe = self.skin.safe_rect(surface)
        head = pygame.Rect(safe.x, safe.y, safe.w, max(28, h // 12))
        self.skin.panel(surface)
        self.skin.panel_header(surface, head, title, self.app.marquee_title())
        top = head.bottom + max(4, h // 60)
        bottom = safe.bottom
        if hint:
            bottom -= self.skin.line_height(self._hint_size(surface)) + max(4, h // 60)
        return pygame.Rect(safe.x, top, safe.w, bottom - top)

    def _legend(self, surface) -> None:
        """What each key or button does here, at the bottom."""
        safe = self.skin.safe_rect(surface)
        height = self.skin.line_height(self._hint_size(surface))
        rect = pygame.Rect(safe.x, safe.bottom - height, safe.w, height)
        self.skin.legend(surface, rect, self._legend_items())


def _basename(path: str) -> str:
    return path.rsplit("/", 1)[-1] if path else t("library.unknown_song")


class JukeboxScene(Scene):
    """A screen of the jukebox itself (the selector, now playing), not of the operator panel:
    the cabinet, and on top the marquee with a row of lamps that run for a moment when a song
    starts. Everything sits inside the display's safe area."""

    scanlines = True  # a theme may lay the lines of an old monitor over it

    # How long the lamps run fast when a song starts, by effects level (effects.py); the
    # rest of the time they keep running, IDLE_SLOW times slower.
    CHASE_S = {"completo": 4.0, "suave": 2.0, "apagado": 0.0}
    IDLE_SLOW = 4
    # Frames a second for what moves of each theme, by effects level ("apagado": still).
    BUBBLES_FPS = {"completo": 15, "suave": 8}
    BARS_FPS = {"completo": 12, "suave": 8}
    BREATHE_FPS = {"completo": 10, "suave": 6}
    GLINT_FPS = {"completo": 20, "suave": 10}

    _marquee_shown = ("", "")  # what the marquee said in the last whole frame
    _glinting = False  # the glint was on the marquee in the last frame

    def _layout(self, surface) -> tuple[pygame.Rect, pygame.Rect, pygame.Rect, list]:
        """Where the marquee, its lamps, the rest of the screen and the bubble tubes at its
        sides go (the rest ends above the legend, which is `_legend_rect`)."""
        h = surface.get_height()
        safe = self.skin.safe_rect(surface)
        total = max(40, h // 7)
        lamps_h = max(8, total // 5)
        gap = max(4, h // 60)
        marquee = pygame.Rect(safe.x, safe.y, safe.w, total - lamps_h)
        lamps = pygame.Rect(safe.x, marquee.bottom, safe.w, lamps_h)
        top = lamps.bottom + gap
        rest = pygame.Rect(safe.x, top, safe.w, self._legend_rect(surface).y - gap - top)
        tubes = []
        if self.skin.bubbles()[0] or self.skin.bars():
            width = max(8, safe.w // 32)
            tubes = [pygame.Rect(rest.x, rest.y, width, rest.h)]
            tubes.append(pygame.Rect(rest.right - width, rest.y, width, rest.h))
            rest = rest.inflate(-2 * (width + gap), 0)
        return marquee, lamps, rest, tubes

    def _legend_rect(self, surface) -> pygame.Rect:
        safe = self.skin.safe_rect(surface)
        height = max(14, surface.get_height() // 22)
        return pygame.Rect(safe.x, safe.bottom - height, safe.w, height)

    def _moving(self) -> bool:
        return self.app.effects.level != "apagado"

    def _fast(self) -> float | None:
        """How long the lamps have been running fast, or None when they go at their ease:
        fast for a moment when a song starts and for as long as the attraction mode lasts."""
        now = time.monotonic()
        if self.app.attract:
            return now
        started = self.app.song_started
        if started is None:
            return None
        elapsed = now - started
        return elapsed if 0 <= elapsed < self.CHASE_S.get(self.app.effects.level, 0.0) else None

    def _chase_step(self) -> int | None:
        """The step the running lamps are on, or None with the effects off (all lit)."""
        if not self._moving():
            return None
        fast = self._fast()
        if fast is not None:
            return int(fast * 1000) // self.skin.chaser()[1]
        return int(time.monotonic() * 1000) // (self.skin.chaser()[1] * self.IDLE_SLOW)

    def _lighting(self) -> float | None:
        """How lit the marquee is in the first second after the jukebox starts (0 to 1), or
        None once it is (the app drops the start then, or when a button skips it)."""
        started = self.app.booted_at
        if started is None:
            return None
        return max(0.0, min(1.0, (time.monotonic() - started) / max(0.001, self.app.BOOT_S)))

    def _bubbling(self) -> bool:
        return bool(self.skin.bubbles()[0]) and self.app.effects.level in self.BUBBLES_FPS

    def _bubbles(self, side: int) -> list[tuple[float, float]]:
        """Where the bubbles of one tube are now: they rise by the clock, each at its pace,
        wobbling a little; with the effects off they stay where they start."""
        count = self.skin.bubbles()[1]
        now = time.monotonic() if self._bubbling() else 0.0
        out = []
        for i in range(count):
            phase = (i / count + side * 0.37) % 1.0
            speed = 0.10 + 0.04 * ((i * 7 + side * 3) % 5) / 4  # tubes a second
            up = (now * speed + phase) % 1.0
            across = 0.5 + 0.3 * math.sin(now * 2.3 + i * 1.7 + side)
            out.append((across, up))
        return out

    def _bar_levels(self, side: int) -> list[float]:
        """How high each column of the meter of one side stands (0 to 1), by the clock: it
        jumps with the music and only sways when nothing plays."""
        now = time.monotonic() if self._moving() else 0.0
        playing = self.app.state.get("status", {}).get("state") == "play"
        base, swing = (0.5, 0.45) if playing else (0.2, 0.15)
        out = []
        for i in range(2):
            k = side * 2 + i
            wave = math.sin(now * (5.3 + k) + k) * 0.6 + math.sin(now * (2.1 + k * 0.7)) * 0.4
            out.append(base + swing * wave)
        return out

    def _side(self, surface, side: int, rect: pygame.Rect) -> pygame.Rect:
        """What stands at one side of the cards: a tube of bubbles or a level meter."""
        if self.skin.bars():
            return self.skin.meter(surface, rect, self._bar_levels(side))
        return self.skin.tube(surface, rect, self._bubbles(side))

    def _glint(self) -> float | None:
        """How far across the marquee its glint is (0 to 1), or None between two of them."""
        spec = self.skin.glint_spec()
        if spec is None or not self._moving():
            return None
        every, sweep = spec
        at = time.monotonic() % every
        return at / sweep if at < sweep else None

    def _breathing(self) -> bool:
        return self.skin.breathe_spec() is not None and self._moving()

    @property
    def animating(self) -> bool:
        return self._lighting() is not None or self._moving()

    @property
    def fps(self) -> int | None:
        """Frames a second when only the decoration moves: two per step of the lamps, and
        what the theme's own needs. None for the app's own (30)."""
        if self._lighting() is not None:
            return None
        level = self.app.effects.level
        if not self._moving():
            return None
        step = self.skin.chaser()[1] * (1 if self._fast() is not None else self.IDLE_SLOW)
        rates = [-(-2000 // step)]
        if self._bubbling():
            rates.append(self.BUBBLES_FPS[level])
        if self.skin.bars():
            rates.append(self.BARS_FPS[level])
        if self._breathing():
            rates.append(self.BREATHE_FPS[level])
        if self._glint() is not None:
            rates.append(self.GLINT_FPS[level])
        return max(rates)

    def _lamps(self) -> list[bool]:
        count = self.skin.chaser()[0]
        lighting = self._lighting()
        if lighting is not None:  # lighting up: one lamp after the other
            return progress(count, lighting)
        step = self._chase_step()
        return [True] * count if step is None else chase(count, step)

    def _marquee_text(self, subtitle: str) -> tuple[str, str]:
        """The marquee's title and subtitle; in the attraction mode, the invitation is the title."""
        if self.app.attract:
            return t("attract.invite"), self.app.marquee_title()
        return self.app.marquee_title(), subtitle

    def _draw_marquee(self, surface, rect: pygame.Rect, text: tuple[str, str]) -> pygame.Rect:
        drawn = self.skin.marquee(surface, rect, *text)
        glint = self._glint()
        self._glinting = glint is not None
        if glint is not None:
            self.skin.glint(surface, rect, glint)
        if self._breathing():
            self.skin.breathe(surface, rect, time.monotonic())
        lighting = self._lighting()
        if lighting is not None:
            self.skin.shade(surface, rect, 1.0 - self.skin.ignition(lighting))
        return drawn

    def _frame(self, surface, subtitle: str) -> pygame.Rect:
        """The cabinet, the marquee and its lamps, the tubes; the rect left for the scene."""
        marquee, lamps, rest, tubes = self._layout(surface)
        self._marquee_shown = self._marquee_text(subtitle)
        self.skin.backdrop(surface)
        self._draw_marquee(surface, marquee, self._marquee_shown)
        self.skin.lamps(surface, lamps, self._lamps())
        for side, tube in enumerate(tubes):
            self._side(surface, side, tube)
        self._draw_legend(surface, self._legend_rect(surface))
        return rest

    def _draw_legend(self, surface, rect: pygame.Rect) -> pygame.Rect:
        return self.skin.legend(surface, rect, self._legend_items())

    def _motion(self, surface) -> list:
        """A frame where only the lamps moved (and the marquee, while it lights up): they alone
        are drawn and sent to the screen."""
        marquee, lamps, _rest, tubes = self._layout(surface)
        rects = []
        glint = self._glinting or self._glint() is not None  # once more to wipe it off
        if self._lighting() is not None or self._breathing() or glint:
            rects.append(self._draw_marquee(surface, marquee, self._marquee_shown))
        self.skin.restore(surface, lamps)
        rects.append(self.skin.lamps(surface, lamps, self._lamps()))
        if self._bubbling() or (self.skin.bars() and self._moving()):
            rects += [self._side(surface, i, tube) for i, tube in enumerate(tubes)]
        return rects


WELCOME = ("welcome.plug", "welcome.kinds", "welcome.speakers", "welcome.owner")


class LibraryScene(JukeboxScene):
    """The selector: the library by artist and album (library.py builds the views) as cards
    in two columns, a page at a time, each with its code (A1, A2…). ↑↓ move one card, ←→ a
    whole page; selecting a song plays it. Back goes up one level, and from the top to the
    now playing screen."""

    LEGEND = [
        ("stick_v", actions.UP, "legend.move"),
        ("stick_h", actions.LEFT, "legend.page"),
        ("button", actions.SELECT, "legend.choose"),
        ("button", actions.BACK, "legend.back"),
        ("button", actions.MENU, "legend.menu"),
    ]

    heard = False  # MPD answered at least once since the jukebox was turned on

    def __init__(self, app):
        super().__init__(app)
        self.songs: list[dict] = []
        self.stack: list[library.View] = [library.View("", [])]
        self.error: str | None = None

    @property
    def view(self) -> library.View:
        return self.stack[-1]

    def on_enter(self) -> None:
        # Only when nothing is loaded yet (or the last load failed). Reloads come from
        # the app, on (re)connecting and when MPD's db_update changes; re-reading the
        # whole listallinfo on every visit would freeze old hardware for a moment.
        if not self.songs or self.error:
            self.refresh()

    def refresh(self) -> None:
        self.error = None
        try:
            found = library.without_samples(self.app.mpd.all_files())
            self.songs = [library.fill_in(s) for s in found]
            self.heard = True
        except Exception as exc:  # noqa: BLE001 - mostrar cualquier fallo en pantalla
            self.songs = []
            self.error = str(exc) or type(exc).__name__
            return  # keep the place: the next refresh reopens it
        self.stack = library.reopen(self.songs, self.stack)

    def relabel(self) -> None:
        """Rebuild the views from the songs already loaded (after a language switch)."""
        if self.songs:
            self.stack = library.reopen(self.songs, self.stack)

    def handle(self, action: str) -> None:
        view = self.view
        count = len(view.rows)
        if action in (actions.UP, actions.DOWN, actions.LEFT, actions.RIGHT) and count:
            if action == actions.UP:
                view.index = (view.index - 1) % count
            elif action == actions.DOWN:
                view.index = (view.index + 1) % count
            else:
                delta = -1 if action == actions.LEFT else 1
                view.index = library.flip_page(view.index, count, self._per_page(), delta)
        elif action == actions.SELECT and count:
            self._select(view.rows[view.index])
        elif action in (actions.JUMP_LEFT, actions.JUMP_RIGHT) and count:
            self._jump(1 if action == actions.JUMP_RIGHT else -1)
        elif action == actions.SELECT and not self.songs and not self.error:
            self.app.set_scene("audio")  # with no music, try the speakers meanwhile
        elif action == actions.BACK:
            if len(self.stack) > 1:
                self.stack.pop()
            else:
                self.app.set_scene("nowplaying")
        elif action == actions.MENU:
            self.app.open_menu()
        else:
            super().handle(action)

    def _jump(self, delta: int) -> None:
        """The stick held to a side: letter by letter where the names are in order, with the
        letter big on the screen, and page by page anywhere else."""
        view = self.view
        if not view.in_order:
            pages = -(-len(view.rows) // self._per_page())
            page = view.index // self._per_page() + delta
            if 0 <= page < pages:  # held, it stops at the ends instead of going around
                view.index = library.flip_page(view.index, len(view.rows), self._per_page(), delta)
            return
        view.index = library.jump_letter(view.rows, view.index, delta)
        row = view.rows[view.index]
        if row.kind == "artist":
            self.app.show_letter(library.initial(row.label))

    def _select(self, row: library.Row) -> None:
        if row.is_folder:
            self.stack.append(library.open_row(row))
        elif row.kind == "mix":
            self.app.choose(self.app.jukebox.mixed(row.songs))
        elif row.kind == "play":
            self.app.choose(row.songs)
        elif row.song:
            self.app.choose([row.song])  # and we stay here, to go on choosing

    def open_artist(self, row: library.Row) -> None:
        """Go to an artist found by the search, as if opened from the first screen."""
        root = library.root_view(self.songs)
        root.index = next((i for i, r in enumerate(root.rows) if r.key == row.key), 0)
        self.stack = [root]
        if root.rows and root.rows[root.index].key == row.key:
            self.stack.append(library.open_row(root.rows[root.index]))

    def forget(self, uris: set[str]) -> None:
        """Songs that were just deleted: out of the screens before MPD notices."""
        if uris:
            self.songs = [s for s in self.songs if s["file"] not in uris]
            self.stack = library.reopen(self.songs, self.stack)

    def _per_page(self) -> int:
        columns, rows = self.skin.grid()
        return columns * rows

    def draw(self, surface) -> list | None:
        if self.app.motion_only:
            return self._motion(surface)
        h = surface.get_height()
        skin = self.skin
        # The marquee says where in the library we are.
        where = " / ".join(v.title for v in self.stack[1:]) or t("header.library")
        area = self._frame(surface, where)

        if self.error:
            what = "waiting" if self.heard else "starting"
            skin.sign(surface, area, t(f"library.{what}"), [t(f"library.{what}_detail")])
            return None
        if not self.songs:
            skin.sign(surface, area, t("library.empty"), [t(key) for key in WELCOME])
            return None

        view = self.view
        columns, rows = skin.grid()
        per_page = columns * rows
        gap = max(4, h // 60)
        card_w = (area.w - gap * (columns - 1)) // columns
        card_h = (area.h - gap * (rows - 1)) // rows

        page = view.index // per_page
        view.top = page * per_page
        for i in range(view.top, min(view.top + per_page, len(view.rows))):
            column, place = divmod(i - view.top, rows)  # down the left column, then the right
            rect = pygame.Rect(
                area.x + column * (card_w + gap), area.y + place * (card_h + gap), card_w, card_h
            )
            row = view.rows[i]
            title, subtitle = library.card_text(row)
            kind = "index" if row.is_folder else "strip"
            code = library.code(i, per_page)
            skin.card(surface, rect, code, title, subtitle, i == view.index, kind)

        return None

    def _legend_items(self) -> list[tuple[str, str, str]]:
        if self.error or not self.songs:  # nothing to move around in
            legend = [("button", actions.SELECT, "legend.speakers")] if not self.error else []
            return self.app.legend_items([*legend, ("button", actions.MENU, "legend.menu")])
        return super()._legend_items()

    def _draw_legend(self, surface, rect: pygame.Rect) -> pygame.Rect:
        """The legend, with the page at the right when there is more than one."""
        per_page = self._per_page()
        pages = -(-len(self.view.rows) // per_page) if self.songs and not self.error else 0
        if pages > 1:
            text = t("library.page", page=self.view.index // per_page + 1, pages=pages)
            size = self.skin.shrink_to(max(10, rect.h * 3 // 5), rect.h)
            y = rect.centery - self.skin.line_height(size) // 2
            drawn = self.skin.text(surface, text, (rect.right, y), size, "dim", align="right")
            rect = pygame.Rect(rect.x, rect.y, drawn.x - rect.x - rect.h, rect.h)
        return super()._draw_legend(surface, rect)


def _load_cover(data: bytes, side: int):
    """Decode a cover and crop it to a `side` x `side` square (the record's label); None if
    it cannot be read."""
    try:
        img = pygame.image.load(io.BytesIO(data))
        if pygame.display.get_surface() is not None:
            img = img.convert()  # display format: faster blits on old hardware
    except (pygame.error, ValueError, OSError):
        return None
    iw, ih = img.get_size()
    if not iw or not ih:
        return None
    crop = min(iw, ih)  # the middle of a cover that is not square
    img = img.subsurface(((iw - crop) // 2, (ih - crop) // 2, crop, crop))
    try:
        return pygame.transform.smoothscale(img, (side, side))
    except ValueError:  # smoothscale only takes 24/32-bit surfaces
        return pygame.transform.scale(img, (side, side))


def _clock(seconds: float) -> str:
    seconds = max(0, int(seconds))
    return f"{seconds // 60}:{seconds % 60:02d}"


def _seconds(status: dict) -> tuple[float, float]:
    """How far the song has gone and how long it is, in seconds (0 when MPD does not say)."""
    old = (status.get("time") or "").split(":")  # "elapsed:duration", from MPDs before 0.20
    values = []
    for key, i in (("elapsed", 0), ("duration", 1)):
        value = status.get(key) or (old[i] if len(old) == 2 else "")
        try:
            values.append(max(0.0, float(value)))
        except ValueError:
            values.append(0.0)
    return values[0], values[1]


class NowPlayingScene(JukeboxScene):
    """What is playing: a 45 that turns with the cover as its label (still when paused or with
    the effects off), the title, the artist and the album, lamps for how far the song has gone
    and for the volume, and the song that comes next."""

    LEGEND = [
        ("button", actions.PLAYPAUSE, "legend.pause"),
        ("button", actions.SELECT, "legend.queue"),
        ("button", actions.BACK, "legend.library"),
        ("button", actions.MENU, "legend.menu"),
    ]

    def __init__(self, app):
        super().__init__(app)
        self._cover_src: bytes | None = None  # the bytes the record's label came from
        self._cover_img = None
        self._record = None
        self._record_d = 0
        self._record_rect: pygame.Rect | None = None
        self._turned = 0.0  # seconds the record turned before it last stopped
        self._turning_since: float | None = None

    def handle(self, action: str) -> None:
        if action == actions.BACK:
            self.app.set_scene("library")
        elif action == actions.SELECT:
            self.app.set_scene("queue")
        elif action == actions.MENU:
            self.app.open_menu()
        elif action in (actions.UP, actions.DOWN):  # a board with no volume buttons
            self.app.transport(actions.VOLUP if action == actions.UP else actions.VOLDOWN)
        elif action == actions.JUMP_RIGHT:  # nor one to skip
            self.app.transport(actions.NEXT)
        else:
            super().handle(action)

    def _legend_items(self) -> list[tuple[str, str, str]]:
        playing = self.app.state.get("status", {}).get("state") == "play"
        pause = "legend.pause_skip" if self.app.jukebox.allows("skip") else "legend.pause"
        first = ("button", actions.PLAYPAUSE, pause if playing else "legend.play")
        allowed = [first] if self.app.jukebox.allows("pause") else []
        return self.app.legend_items([*allowed, *self.LEGEND[1:]])

    shows_time = True
    TURN_FPS = {"suave": 15}  # "completo": the app's own

    def _turning(self) -> bool:
        playing = self.app.state.get("status", {}).get("state") == "play"
        return playing and self.app.effects.level != "apagado"

    @property
    def animating(self) -> bool:
        return self._turning() or super().animating

    @property
    def fps(self) -> int | None:
        return self.TURN_FPS.get(self.app.effects.level) if self._turning() else super().fps

    def _angle(self) -> int:
        """Which of the record's rotated labels shows now: by the clock, not by the frame, so it
        turns at its speed at 50 and at 60 Hz, and stays where it was while paused."""
        now = time.monotonic()
        if self._turning():
            if self._turning_since is None:
                self._turning_since = now
            seconds = self._turned + now - self._turning_since
        else:
            if self._turning_since is not None:
                self._turned += now - self._turning_since
                self._turning_since = None
            seconds = self._turned
        return self._record.index(seconds, self.skin.rpm())

    def restyle(self) -> None:
        """The theme changed: the record was drawn with the old one."""
        self._record = None

    def _record_for(self, diameter: int):
        """The record with this song's cover as its label, built once per song and size."""
        data = self.app.state.get("cover") if self.app.state.get("song") else None
        if self._record is None or data is not self._cover_src or diameter != self._record_d:
            self._cover_src, self._record_d = data, diameter
            label_d = int(diameter * 0.19) * 2  # what Record makes of it
            self._cover_img = _load_cover(data, max(1, label_d)) if data else None
            self._record = self.skin.record(diameter, self._cover_img)
        return self._record

    def _motion(self, surface) -> list:
        rects = super()._motion(surface)
        if self._turning() and self._record is not None and self._record_rect is not None:
            center = self._record_rect.center
            rects.append(self._record.turn(surface, center, self._angle()))
        return rects

    def draw(self, surface) -> list | None:
        if self.app.motion_only:
            return self._motion(surface)
        h = surface.get_height()
        area = self._frame(surface, t("header.nowplaying"))
        gap = max(8, h // 40)
        diameter = min(area.h, area.w * 2 // 5)
        record = self._record_for(diameter)
        center = (area.x + diameter // 2, area.centery)
        self._record_rect = record.draw(surface, center, self._angle())
        x = area.x + diameter + gap
        self._details(surface, pygame.Rect(x, area.y, area.right - x, area.h))
        return None

    def _details(self, surface, box: pygame.Rect) -> None:
        """Title, artist, album, the lamps and what comes next, centered in `box`; what does
        not fit leaves out the album first and then what comes next."""
        skin = self.skin
        h = surface.get_height()
        song = library.fill_in(self.app.state.get("song", {}))
        status = self.app.state.get("status", {})
        upcoming = library.fill_in(self.app.state.get("next") or {})
        big, body = skin.fit_size(max(22, h // 12), box.w, "title"), max(16, h // 20)
        line = skin.line_height(body)
        gap = max(3, h // 80)
        title = song.get("Title") or (_basename(song["file"]) if song.get("file") else "—")
        state = status.get("state", "stop")
        volume = status.get("volume", "")

        # (what, height, how important: 0 always, then the order to leave them out)
        rows = [("title", skin.line_height(big, "title"), 0)]
        rows += [("artist", line, 0)] if song.get("Artist") else []
        rows += [("album", line, 2)] if song.get("Album") else []
        rows += [("progress", line, 0)] if song.get("file") else []
        rows += [("volume", line, 0)] if volume.isdigit() else []  # MPD says -1 with no mixer
        rows += [("state", line, 0)] if state != "play" else []
        picked = song.get("file") and song.get("file") == self.app.jukebox.picked
        rows += [("next", line, 1)] if upcoming.get("file") or picked else []
        for level in (2, 1):
            if sum(r[1] + gap for r in rows) - gap <= box.h:
                break
            rows = [r for r in rows if r[2] != level]

        y = box.y + max(0, (box.h - (sum(r[1] + gap for r in rows) - gap)) // 2)
        for what, height, _level in rows:
            if what == "title":
                skin.text(surface, title, (box.x, y), big, "normal", "title", box.w)
            elif what in ("artist", "album"):
                text = song.get("Artist" if what == "artist" else "Album", "")
                skin.text(surface, text, (box.x, y), body, "dim", max_width=box.w)
            elif what == "progress":
                elapsed, duration = _seconds(status)
                clock = _clock(elapsed) + (f" / {_clock(duration)}" if duration else "")
                drawn = skin.text(surface, clock, (box.right, y), body, "dim", align="right")
                fraction = elapsed / duration if duration else 0.0
                self._lamp_row(surface, box.x, drawn.x - gap, y, height, fraction)
            elif what == "volume":
                drawn = skin.text(surface, t("nowplaying.volume"), (box.x, y), body, "dim")
                self._lamp_row(surface, drawn.right + gap, box.right, y, height, int(volume) / 100)
            elif what == "state":
                skin.text(surface, t(_STATES.get(state, "status.stop")), (box.x, y), body, "alert")
            else:
                text = t("nowplaying.picked")
                if upcoming.get("file"):
                    text = t("nowplaying.next", song=library.song_label(upcoming))
                skin.text(surface, text, (box.x, y), body, "dim", max_width=box.w)
            y += height + gap

    def _lamp_row(self, surface, left: int, right: int, y: int, height: int, fraction: float):
        width = right - left
        lamp = max(6, height * 3 // 5)  # smaller than the letters beside them
        if width >= 24:
            count = max(4, min(20, width // lamp))
            row = pygame.Rect(left, y + (height - lamp) // 2, width, lamp)
            self.skin.lamps(surface, row, progress(count, fraction))


_STATES = {"play": "status.play", "pause": "status.pause", "stop": "status.stop"}


class AudioScene(PanelScene):
    """Selector de salida de audio: lista los *sinks* de PipeWire y permite elegir uno
    (lo prueba con un tono). Incluye un acceso para emparejar un dispositivo Bluetooth.
    """

    LEGEND = [
        ("stick_v", actions.UP, "legend.move"),
        ("button", actions.SELECT, "legend.choose_test"),
        ("button", actions.BACK, "legend.back"),
    ]

    def __init__(self, app):
        super().__init__(app)
        self.sinks: list[audio.Sink] = []
        self.index = 0
        self.top = 0
        self.available = True

    def on_enter(self) -> None:
        self.refresh()

    def refresh(self) -> None:
        self.available = audio.available()
        self.sinks = audio.list_sinks() if self.available else []
        self.index = max(0, min(self.index, self._count() - 1))

    def _count(self) -> int:
        # sinks + la fila "Emparejar Bluetooth…" (siempre presente)
        return len(self.sinks) + 1

    def _is_pair_row(self, i: int) -> bool:
        return i == len(self.sinks)

    def handle(self, action: str) -> None:
        if not self.available:
            # draw() corta acá mostrando "PipeWire no responde… Reintentá": damos a
            # Enter ese sentido (re-chequear) y a Esc volver. Sin esta guarda, Enter
            # caía en _select() y, con la lista de sinks vacía, la fila "Emparejar
            # Bluetooth" es el índice 0 → saltaba a emparejar sin que nadie lo pidiera.
            if action in (actions.BACK, actions.MENU):
                self.app.leave_panel()
            elif action == actions.SELECT:
                self.refresh()
            else:
                super().handle(action)
            return
        if action == actions.UP:
            self.index = (self.index - 1) % self._count()
        elif action == actions.DOWN:
            self.index = (self.index + 1) % self._count()
        elif action == actions.SELECT:
            self._select()
        elif action in (actions.BACK, actions.LEFT, actions.MENU):
            self.app.leave_panel()
        else:
            super().handle(action)

    def _select(self) -> None:
        if self._is_pair_row(self.index):
            self.app.set_scene("btpair")
            return
        if 0 <= self.index < len(self.sinks):
            sink = self.sinks[self.index]
            if audio.set_default(sink.name):
                audio.play_test_tone(sink.name)
            self.refresh()

    def draw(self, surface) -> None:
        h = surface.get_height()
        skin = self.skin
        area = self._frame(surface, t("header.audio"))

        size = max(16, h // 18)
        line_h = skin.line_height(size) + 8
        rows = max(1, area.h // line_h)

        if not self.available:
            text = t("audio.unavailable")
            skin.text(surface, text, area.topleft, size, "alert", max_width=area.w)
            return

        if self.index < self.top:
            self.top = self.index
        elif self.index >= self.top + rows:
            self.top = self.index - rows + 1

        total = self._count()
        for i in range(self.top, min(self.top + rows, total)):
            y = area.y + (i - self.top) * line_h
            selected = i == self.index
            if selected:
                skin.cursor_bar(surface, pygame.Rect(area.x, y - 2, area.w, line_h))
            tone = "selected" if selected else "normal"
            if self._is_pair_row(i):
                text = t("audio.pair")
            else:
                s = self.sinks[i]
                # Marcador ASCII para el sink actual: el tema puede no traer una
                # fuente con glifos no-ASCII (●/○ tofu con la fuente de fallback).
                marker = "* " if s.is_default else "  "
                text = f"{marker}[{s.kind}] {s.description}"
            skin.text(surface, text, (area.x + 8, y), size, tone, max_width=area.w - 16)

        self._legend(surface)


class InfoScene(PanelScene):
    """Información / diagnóstico del sistema (sólo lectura)."""

    KEYS = ("button", actions.SELECT, "legend.keys")

    @property
    def LEGEND(self):  # noqa: N802 - the same name as the constant of the other scenes
        back = ("button", actions.BACK, "legend.back")
        return [self.KEYS, back] if self.keys else [back]

    def __init__(self, app):
        super().__init__(app)
        self.rows: list[tuple[str, str]] = []
        self.keys: list[dict] = []

    def on_enter(self) -> None:
        self.keys = system.read("keys").get("accepted", [])
        names = ", ".join(k["name"] or k["fp"][-12:] for k in self.keys)
        access = [(t("info.access"), t("info.access_on", names=names) if names else t("info.off"))]
        self.rows = access + self._music() + sysinfo.collect(self.app.screen)

    def _music(self) -> list[tuple[str, str]]:
        from .panels import megabytes  # panels.py builds on this module

        free, total = music.room(self.app.music_root())
        if not total:
            return []
        text = t("info.room_left", free=megabytes(free), total=megabytes(total))
        return [(t("info.room"), text)]

    def handle(self, action: str) -> None:
        if action == actions.SELECT and self.keys:
            self.app.set_scene("keys")
        elif action in (actions.BACK, actions.LEFT, actions.SELECT, actions.MENU):
            self.app.leave_panel()
        else:
            super().handle(action)

    def draw(self, surface) -> None:
        h = surface.get_height()
        skin = self.skin
        area = self._frame(surface, t("header.info"))

        size = max(15, h // 22)
        line_h = skin.line_height(size) + 10
        line_h = min(line_h, max(skin.line_height(size), area.h // max(1, len(self.rows))))
        col = max(area.w // 3, min(180, area.w // 2))
        y = area.y
        for label, value in self.rows:
            if y + skin.line_height(size) > area.bottom:
                break  # a short screen shows the first ones
            skin.text(surface, f"{label}:", (area.x, y), size, "alert", max_width=col - 8)
            skin.text(surface, str(value), (area.x + col, y), size, max_width=area.w - col)
            y += line_h

        self._legend(surface)


def describe_event(event) -> str | None:
    """What an input event is, in the words rocola.toml uses ([keys] names, [buttons] indexes)."""
    if event.type == pygame.KEYDOWN:
        return t("input.key", name=pygame.key.name(event.key))
    if event.type == pygame.JOYBUTTONDOWN:
        return t("input.button", joy=event.joy, button=event.button)
    if event.type == pygame.JOYHATMOTION:
        if tuple(event.value) == (0, 0):
            return None
        return t("input.hat", joy=event.joy, value=event.value)
    if event.type == pygame.JOYAXISMOTION:
        return t("input.axis", joy=event.joy, axis=event.axis, value=event.value)
    return None


class InputTestScene(PanelScene):
    """Muestra qué manda cada tecla o botón y qué acción le toca, para armar [keys]/[buttons].

    Recibe TODOS los eventos de input por record() (la app no le pasa acciones), así se
    puede probar también Atrás. Se sale con Atrás dos veces seguidas o tras IDLE_EXIT_S
    sin tocar nada: con un encoder mal mapeado nadie tiene que quedar atrapado acá.
    """

    IDLE_EXIT_S = 15.0
    MAX_LINES = 8

    def __init__(self, app):
        super().__init__(app)
        self.lines: list[str] = []
        self.last_action: str | None = None
        self.last_input = time.monotonic()

    def on_enter(self) -> None:
        self.lines = []
        self.last_action = None
        self.last_input = time.monotonic()

    def record(self, event, action: str | None) -> None:
        desc = describe_event(event)
        if desc is None or (event.type == pygame.JOYAXISMOTION and action is None):
            return  # centro de la cruceta, o un eje que sigue apretado
        self.last_input = time.monotonic()
        self.lines.append(f"{desc}  ->  {action or t('input.no_action')}")
        del self.lines[: -self.MAX_LINES]
        if action == actions.BACK and self.last_action == actions.BACK:
            self.app.leave_panel()
        self.last_action = action

    def draw(self, surface) -> None:
        if time.monotonic() - self.last_input > self.IDLE_EXIT_S:
            self.app.leave_panel()
            return
        h = surface.get_height()
        skin = self.skin
        area = self._frame(surface, t("header.inputtest"))

        size = max(15, h // 22)
        line_h = skin.line_height(size) + 8
        y = area.y
        skin.text(surface, t("input.intro"), (area.x, y), size, "dim", max_width=area.w)
        y += line_h + 6
        fits = max(0, (area.bottom - y - skin.line_height(size)) // line_h + 1)
        for line in (self.lines or [t("input.waiting")])[-fits:] if fits else []:
            skin.text(surface, line, (area.x, y), size, max_width=area.w)
            y += line_h

        safe = skin.safe_rect(surface)
        size = self._hint_size(surface)
        text = t("input.hint", seconds=round(self.IDLE_EXIT_S))
        y = safe.bottom - skin.render(text, size, "dim", max_width=safe.w).get_height()
        skin.text(surface, text, (safe.x, y), size, "dim", max_width=safe.w)


class BtPairScene(PanelScene):
    """Emparejamiento Bluetooth con los controles de arcade (flechas + Enter).

    Escanea con `bluetoothctl` (vía bt.py), lista los dispositivos y empareja/conecta
    el elegido — sin VT ni root (reemplaza al viejo botón que abría una TUI con openvt).
    Máquina de estados manejada por tiempo en draw() (no hay hook de update por frame).
    """

    SCAN_SECS = 12
    LEGEND = [
        ("stick_v", actions.UP, "legend.move"),
        ("button", actions.SELECT, "legend.pair"),
        ("button", actions.BACK, "legend.back"),
    ]

    def __init__(self, app):
        super().__init__(app)
        self.state = "init"
        self.devices: list[tuple[str, str]] = []
        self.index = 0
        self.top = 0
        self.scan_proc = None
        self.scan_start = 0.0
        self.last_poll = 0.0
        self.pending = ("", "")  # (mac, nombre) a emparejar
        self.pair_thread = None  # emparejado en background (no congela el loop)
        self.pair_result = None  # resultado de bt.pair_connect (lo setea el thread)
        self.pair_start = 0.0
        self.result_msg = ""
        self._area = pygame.Rect(0, 0, 0, 0)  # where the scene draws, set by draw()

    def on_enter(self) -> None:
        self.devices = []
        self.index = 0
        self.top = 0
        self.pending = ("", "")
        self.pair_thread = None
        self.pair_result = None
        self.result_msg = ""
        if not bt.available():
            self.state = "noadapter"
            return
        bt.power_on()
        self.scan_proc = bt.start_scan(self.SCAN_SECS)
        self.scan_start = time.time()
        self.last_poll = 0.0
        self.state = "scanning"

    def _finish_scan(self) -> None:
        bt.stop_scan(self.scan_proc)
        self.scan_proc = None

    def handle(self, action: str) -> None:
        if self.state in ("scanning", "list"):
            if action in (actions.BACK, actions.MENU):
                self._finish_scan()
                self.app.set_scene("audio")
            elif not self.devices:
                return
            elif action == actions.UP:
                self.index = (self.index - 1) % len(self.devices)
            elif action == actions.DOWN:
                self.index = (self.index + 1) % len(self.devices)
            elif action == actions.SELECT:
                self._finish_scan()
                self.pending = self.devices[self.index]
                self.pair_thread = None
                self.pair_result = None
                self.state = "pairing"
        elif self.state in ("done", "empty", "noadapter") and action in (
            actions.SELECT,
            actions.BACK,
            actions.MENU,
        ):
            self.app.set_scene("audio")
        # en "pairing" ignoramos el input (está conectando / transicionando)

    @property
    def animating(self) -> bool:  # the countdown and the pairing advance in draw()
        return self.state in ("scanning", "pairing")

    def draw(self, surface) -> None:
        self._area = self._frame(surface, t("header.bluetooth"), self.state in ("scanning", "list"))
        now = time.time()

        if self.state == "scanning":
            if now - self.last_poll > 1.0:
                self.last_poll = now
                self.devices = bt.devices()
                self.index = min(self.index, max(0, len(self.devices) - 1))
            if now - self.scan_start >= self.SCAN_SECS:
                self.devices = bt.devices()
                self._finish_scan()
                self.state = "list" if self.devices else "empty"
            remaining = max(0, int(self.SCAN_SECS - (now - self.scan_start)))
            self._draw_list(surface, t("bt.scanning", seconds=remaining))
        elif self.state == "list":
            self._draw_list(surface, t("bt.choose"))
        elif self.state == "pairing":
            # Emparejar en un thread aparte: bt.pair_connect (bluetoothctl pair+trust+
            # connect) tarda 5–30 s y, llamado acá, congelaría el loop de pygame (sin
            # repaint ni input) — parece un cuelgue. Lo corremos en background y vamos
            # mostrando un contador mientras tanto; el loop sigue vivo.
            if self.pair_thread is None:
                mac = self.pending[0]

                def _worker():
                    self.pair_result = bt.pair_connect(mac)

                self.pair_thread = threading.Thread(target=_worker, daemon=True)
                self.pair_thread.start()
                self.pair_start = now
            elapsed = int(now - self.pair_start)
            name = self.pending[1]
            self._draw_message(surface, t("bt.connecting", name=name, seconds=elapsed))
            if not self.pair_thread.is_alive():
                ok = self.pair_result
                self.result_msg = t("bt.connected" if ok else "bt.failed", name=name)
                self.state = "done"
                self.pair_thread = None
        elif self.state == "empty":
            self._draw_message(surface, t("bt.empty"))
        elif self.state == "noadapter":
            self._draw_message(surface, t("bt.noadapter"))
        elif self.state == "done":
            self._draw_message(surface, self.result_msg)

    def _draw_list(self, surface, status: str) -> None:
        h = surface.get_height()
        skin = self.skin
        area = self._area
        size = max(16, h // 18)
        line_h = skin.line_height(size) + 8
        skin.text(surface, status, area.topleft, size, "dim", max_width=area.w)
        list_y = area.y + line_h
        rows = max(1, (area.bottom - list_y) // line_h)

        if self.index < self.top:
            self.top = self.index
        elif self.index >= self.top + rows:
            self.top = self.index - rows + 1

        for i in range(self.top, min(self.top + rows, len(self.devices))):
            y = list_y + (i - self.top) * line_h
            selected = i == self.index
            if selected:
                skin.cursor_bar(surface, pygame.Rect(area.x, y - 2, area.w, line_h))
            tone = "selected" if selected else "normal"
            name = self.devices[i][1]
            skin.text(surface, name, (area.x + 8, y), size, tone, max_width=area.w - 16)

        self._legend(surface)

    def _draw_message(self, surface, text: str) -> None:
        h = surface.get_height()
        area = self._area
        size = max(18, h // 16)
        y = area.y + area.h // 6
        for line in text.split("\n"):
            drawn = self.skin.text(
                surface, line, (area.centerx, y), size, max_width=area.w, align="center"
            )
            y += drawn.height + 8
