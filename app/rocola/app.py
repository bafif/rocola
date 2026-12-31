"""RocolaApp — orquestador: inicializa SDL, conecta MPD y corre el loop principal."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pygame

from . import config, i18n, library, panels, setup, sysinfo, system, ui
from . import input as rin
from .config import Config
from .effects import EffectsGovernor
from .jukebox import Jukebox
from .mpdclient import MPDClient, MPDError
from .settings import Controls, Settings
from .skin import Skin
from .theme import Theme

_INPUT = (
    pygame.KEYDOWN,
    pygame.KEYUP,
    pygame.JOYBUTTONDOWN,
    pygame.JOYBUTTONUP,
    pygame.JOYAXISMOTION,
    pygame.JOYHATMOTION,
)

# Expose events: the window has to be drawn again although nothing in it changed.
_EXPOSE = {getattr(pygame, n) for n in ("VIDEOEXPOSE", "WINDOWEXPOSED") if hasattr(pygame, n)}


# The keys the legends show for each action, the best known first.
_KEYS = {
    rin.SELECT: "Enter",
    rin.BACK: "Esc",
    rin.MENU: "F10",
    rin.PLAYPAUSE: "legend.key_space",
    rin.NEXT: "N",
    rin.VOLUP: "+",
}


class Overlay:
    """What is shown for a moment over any screen: a notice, the volume or a letter."""

    def __init__(self, draw, until: float) -> None:
        self.draw = draw
        self.until = until


class RocolaApp:
    # With nothing moving, the loop waits for input this long between turns (it wakes at
    # once on a button) and draws again at least once a HEARTBEAT_S, for the scenes that
    # count seconds (Bluetooth, the controls test).
    IDLE_WAIT_MS = 250
    HELD_WAIT_MS = 15  # while something is held: what it does goes by the clock
    HEARTBEAT_S = 1.0

    # When the song playing now started (time.monotonic()): the marquee's lamps run for a
    # moment after it. None until a song starts.
    song_started: float | None = None
    # The queue's version and the place of the next song when it was last asked for.
    _next_key: tuple | None = None
    # MPD was reading the music folder when last asked.
    _scanning = False
    # True while a frame is drawn only because something moves (no input, nothing new from
    # MPD): a scene may then draw again just what moves and send only that to the screen.
    motion_only = False

    # When the jukebox started (time.monotonic()): the marquee lights up over the first
    # second. None once it is lit, or when a button skipped it.
    booted_at: float | None = None
    # Nobody touching anything this long: with music, the now playing screen; without it,
    # the attraction mode (lamps that run, a marquee that invites to pick a song).
    IDLE_S = 300.0
    BOOT_S = 1.0
    # Screens that run something of their own and are never left by themselves.
    NO_IDLE = ("inputtest", "btpair", "wizard", "install", "installing", "testcard")
    # The owner's screens: Back from them returns to the owner's menu.
    OWNER_SCENES = (
        *("audio", "music", "use", "wizard", "inputtest", "screen", "info", "keys", "hold"),
        *("btpair", "install", "installing", "testcard"),
    )
    # Any two buttons held this long open «Configurar botones», whatever they are wired to.
    COMBO_S = 5.0
    # With the controls as they came, a single one held this long does it too: a cabinet with a
    # stick and one button has no second one to hold.
    LONE_S = 8.0
    overlay: Overlay | None = None
    scene: ui.Scene | None = None
    _combo_since: float | None = None
    _combo: tuple = ()  # the buttons that are held
    _told_samples = False
    _import_shown = False  # the sign on screen is the one of a copy in progress
    _offered: list = []
    # When to say that this start went well: the app has been on the screen for a while.
    OK_S = 8.0
    _ok_at: float | None = None
    came_from = ""  # the screen before this one
    last_input = 0.0
    attract = False
    # The screen to go back to with the first button after the jukebox went somewhere by
    # itself; that button does nothing else.
    _resume: str | None = None

    def __init__(self) -> None:
        self.config = Config.load()
        i18n.set_language(i18n.detect())
        self.mpd = MPDClient(self.config.mpd_host, self.config.mpd_port)
        self.input = rin.InputManager()
        self.gestures = rin.Gestures()
        self.settings = Settings.load()
        self.controls = Controls()  # what «Configurar botones» learned
        self.jukebox = Jukebox(self.settings)
        self.watch = system.Watch()
        self.theme: Theme | None = None
        self.skin: Skin | None = None
        self.dirty = True  # something changed since the last frame drawn
        self.effects = EffectsGovernor(self.config.effects)
        self.screen = None
        self.clock = None
        self.scenes: dict = {}
        self.state: dict = {"song": {}, "status": {}, "cover": None, "next": {}}
        self._cover_uri: str | None = None  # song whose cover is in state["cover"]
        self.running = False
        self._last_poll = 0.0
        # MPD's `db_update` seen last; when it changes (music imported from a USB
        # stick, auto_update, "Actualizar biblioteca") the library is reloaded.
        self._db_update: str | None = None
        self._last_stats = 0.0

    def _draw_boot_logo(self) -> None:
        """Keep the boot sign on the screen while the theme loads (seconds on an old PC)."""
        try:
            logo = pygame.image.load(str(config.BOOT_LOGO / f"{i18n.language()}.png"))
        except (OSError, pygame.error):
            return  # not in the jukebox's system
        self.screen.fill(config.BOOT_LOGO_BG)
        self.screen.blit(logo, logo.get_rect(center=self.screen.get_rect().center))
        pygame.display.flip()

    # --- ciclo de vida ----------------------------------------------------
    def run(self) -> None:
        # En el SO la app corre como cliente único de Xorg; en dev, ventana.
        if self.config.windowed:
            os.environ.setdefault("SDL_VIDEO_CENTERED", "1")
        pygame.init()
        pygame.font.init()

        size = self.config.resolution or (0, 0)  # (0,0) = resolución nativa
        flags = 0 if self.config.windowed else pygame.FULLSCREEN
        self.screen = pygame.display.set_mode(size, flags)
        pygame.display.set_caption("Rocola")
        pygame.mouse.set_visible(False)
        self.clock = pygame.time.Clock()
        self._draw_boot_logo()

        self.theme = Theme.load(self.config.theme_dir, self.config.display)
        self.skin = Skin(self.theme)
        # Los nombres de tecla de rocola.toml se resuelven con SDL: después de pygame.init().
        self.input.keymap = rin.build_keymap(self.config.keys)
        self.input.buttonmap = rin.build_buttonmap(self.config.buttons)
        self.controls = Controls.load()
        self.controls.apply(self.input)
        if self.input.init_joysticks():
            self.input.device = "buttons"
        self._fit_gestures()
        # En runtime no bloqueamos esperando a MPD: la UI tiene que dibujar de
        # inmediato (si no, el arranque queda en NEGRO hasta que MPD responde, ~30s
        # en hardware lento). El loop conecta en segundo plano y _on_mpd_connected
        # puebla la biblioteca al conectar. En modo captura sí intentamos 1 vez.
        self._connect_mpd(retries=1 if self.config.screenshot else 0)

        self.scenes = self.build_scenes()
        shot = self.config.screenshot_scene if self.config.screenshot else ""
        self.attract = shot == "attract"  # the capture of the attraction mode
        self.set_scene("library" if shot in ("", "attract") else shot)
        self.last_input = time.monotonic()
        lit = shot or self.effects.level == "apagado"
        self.booted_at = None if lit else time.monotonic()

        # Modo captura: render de unos frames, guardar PNG y salir (dev/CI).
        if self.config.screenshot:
            self._render_screenshot(self.config.screenshot)
            self._shutdown()
            return

        if system.read("display").get("confirm"):  # a signal on trial: can anybody see it?
            self.booted_at = None
            self.set_scene("testcard")

        self.running = True
        self._ok_at = time.monotonic() + self.OK_S
        last_draw = next_frame = 0.0
        was_animating = False
        while self.running:
            animating = bool(self.scene and self.scene.animating)
            if was_animating and not animating:
                self.dirty = True  # the last moving frame is on screen: draw the still one
            was_animating = animating
            # Until the next frame of what moves, or for a while with everything still: a
            # button wakes the loop at once either way.
            wait = self.IDLE_WAIT_MS
            if self.dirty:
                wait = 0
            elif animating:
                wait = max(0, int((next_frame - time.monotonic()) * 1000))
            if self.gestures.active:
                wait = min(wait, self.HELD_WAIT_MS)
            self._handle_events(wait)
            self._check_held(time.monotonic())
            # Dibujar PRIMERO: la UI aparece desde el primer frame, sin esperar a
            # MPD. Recién después sondeamos/(re)conectamos MPD, así un MPD lento o
            # caído no deja la pantalla en negro al arrancar (sólo la congela un
            # instante mientras reintenta, ya con la UI visible).
            now = time.monotonic()
            due = animating and now >= next_frame
            if self.dirty or due or now - last_draw >= self.HEARTBEAT_S:
                self.motion_only = animating and not self.dirty
                self.dirty = False  # before draw(): a scene that switches sets it again
                last_draw = now
                started = time.perf_counter()
                self._present(self._draw())
                if animating and self.effects.frame((time.perf_counter() - started) * 1000):
                    self.dirty = True  # another level: all of it is drawn again
                # Lamps alone step a few times a second: no need for 30 frames.
                next_frame = now + 1 / (getattr(self.scene, "fps", None) or self.config.fps)
            self._poll_state()
            self._check_system(time.monotonic())
            self._check_boot(time.monotonic())
            self._check_idle(time.monotonic())
        self._shutdown()

    def build_scenes(self) -> dict:
        return {
            "library": ui.LibraryScene(self),
            "nowplaying": ui.NowPlayingScene(self),
            "menu": panels.MenuScene(self),
            "owner": panels.OwnerScene(self),
            "queue": panels.QueueScene(self),
            "search": panels.SearchScene(self),
            "music": panels.MusicScene(self),
            "use": panels.UseScene(self),
            "name": panels.NameScene(self),
            "code": panels.CodeScene(self),
            "hold": panels.HoldScene(self),
            "wizard": panels.WizardScene(self),
            "audio": ui.AudioScene(self),
            "info": ui.InfoScene(self),
            "inputtest": ui.InputTestScene(self),
            "btpair": ui.BtPairScene(self),
            "install": setup.InstallScene(self),
            "installing": setup.InstallingScene(self),
            "screen": setup.ScreenScene(self),
            "testcard": setup.TestCardScene(self),
            "keys": setup.KeysScene(self),
        }

    def _draw(self) -> list | None:
        """The scene, with the theme's scanlines over what it drew; the rects that changed."""
        rects = self.scene.draw(self.screen) if self.scene else None
        if self.overlay is not None:
            rects = self._draw_overlay(rects)
        if getattr(self.scene, "scanlines", False) and self.effects.level != "apagado":
            self.skin.scanlines(self.screen, rects)
        return rects

    def _draw_overlay(self, rects: list | None) -> list | None:
        """The overlay on top of the frame; over a frame where only a few things moved, again
        only when one of them went over it."""
        where = getattr(self.overlay, "rect", None)
        apart = where is not None and not any(where.colliderect(r) for r in rects or ())
        if rects is not None and apart:
            return rects
        self.overlay.rect = self.overlay.draw(self.screen)
        return None if rects is None else [*rects, self.overlay.rect]

    @staticmethod
    def _present(rects: list | None) -> None:
        """Send the frame to the screen: all of it, or only the rects a scene says changed."""
        if rects is None:
            pygame.display.flip()
        elif rects:
            pygame.display.update(rects)

    def _render_screenshot(self, path: str) -> None:
        """Dibuja la escena y guarda un PNG. Tolera que MPD no esté disponible."""
        self._poll_state()
        for _ in range(3):  # un par de frames para asentar layout/estado
            self._draw()
            pygame.display.flip()
            self.clock.tick(self.config.fps)
        try:
            pygame.image.save(self.screen, path)
            print(f"[rocola] screenshot guardado en {path}")
        except (OSError, pygame.error) as exc:
            print(f"[rocola] no se pudo guardar screenshot: {exc}")

    def _handle_events(self, wait_ms: int = 0) -> None:
        events = pygame.event.get()
        if not events and wait_ms > 0:  # resting: sleep until input or the timeout
            first = pygame.event.wait(wait_ms)
            events = ([first] if first.type != pygame.NOEVENT else []) + pygame.event.get()
        for event in events:
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type in _INPUT:
                self._handle_input(event, time.monotonic())
            elif event.type in (pygame.JOYDEVICEADDED, pygame.JOYDEVICEREMOVED):
                self._board_changed(event.type == pygame.JOYDEVICEADDED)
            elif event.type in _EXPOSE:
                self.dirty = True

    def _handle_input(self, event, now: float) -> None:
        """A control pressed or let go. The screens that show or learn the controls get them as
        they are; the rest get actions, after the gestures say what holding them means."""
        changes = self.input.changes(event)
        pressed = any(down for _c, _a, down in changes)
        self._watch_combo(now)
        if self._took_coin(changes):
            return
        if pressed or event.type == pygame.KEYDOWN:
            self.dirty = True
            if self._wake():
                self.gestures.reset()
                return  # the first button only wakes the jukebox
        if pressed and event.type == pygame.KEYDOWN and self._typed(event):
            return
        scene = self.scene
        if hasattr(scene, "control"):  # «Configurar botones»
            for control, _action, down in changes:
                scene.control(control, down)
            return
        if hasattr(scene, "record"):  # the controls test gets everything, raw
            if pressed or event.type in (pygame.JOYAXISMOTION, pygame.JOYHATMOTION):
                scene.record(event, next((a for _c, a, down in changes if down), None))
            return
        for _control, action, down in changes:
            if action is None:
                continue
            turn = self.gestures.press if down else self.gestures.release
            for what in turn(action, now):
                self.act(what)

    def _took_coin(self, changes) -> bool:
        """A coin always counts in a venue: also the one that wakes the jukebox, and on a screen
        where its key would be written. The screens that show or learn the controls are apart."""
        scene = self.scene
        raw = hasattr(scene, "control") or hasattr(scene, "record")
        if raw or not self.settings.venue:
            return False
        if not any(action == rin.COIN and down for _c, action, down in changes):
            return False
        if self._wake():
            self.gestures.reset()
        self.act(rin.COIN)
        return True

    def _typed(self, event) -> bool:
        """A key of a real keyboard, on a screen where one writes."""
        typed = getattr(self.scene, "typed", None)
        char = getattr(event, "unicode", "")
        return bool(typed and char and typed("\b" if event.key == pygame.K_BACKSPACE else char))

    def act(self, action: str) -> None:
        """Do what a control means, on whatever screen this is."""
        self.dirty = True
        if action == rin.OWNER:
            if self.scene_name() not in ("owner", "code", "hold", *self.OWNER_SCENES):
                self.open_owner()
        elif action == rin.COIN:
            self._coin()
        elif self.scene is not None:
            self.scene.handle(action)

    def _check_held(self, now: float) -> None:
        self.gestures.confirming = getattr(self.scene, "wants_hold", False)
        for action in self.gestures.poll(now):
            self.act(action)
        lone = len(self._combo) == 1
        if lone and not self._may_be_alone(self._combo):
            self._combo_since, self._combo = None, ()  # the screen changed under it
        needed = self.LONE_S if lone else self.COMBO_S
        if self._combo_since is not None and now - self._combo_since >= needed:
            self._combo_since = None
            self.gestures.reset()
            if self.scene_name() != "wizard":
                self._guarded("wizard")
        if self.overlay is not None and now >= self.overlay.until:
            self.overlay, self._import_shown = None, False
            self.dirty = True

    def _watch_combo(self, now: float) -> None:
        held = self.input.held_buttons()
        if len(held) != 2 and not (len(held) == 1 and self._may_be_alone(held)):
            self._combo_since, self._combo = None, ()
        elif self._combo_since is None or self._combo != held:
            self._combo_since, self._combo = now, held

    def _may_be_alone(self, held: tuple) -> bool:
        """This could be the only button of a board nobody has set up."""
        scene = self.scene
        if self.controls.taught() or self.config.buttons or self.config.keys:
            return False
        if self.input.action_of(held[0]) in (*rin.DIRECTIONS, rin.COIN):
            return False
        if any(hasattr(scene, own) for own in ("control", "record", "typed", "wants_hold")):
            return False
        return self._speakers_only or self.scene_name() not in self.OWNER_SCENES

    def _board_changed(self, added: bool) -> None:
        """A board was plugged in or out."""
        had = len(self.input.joysticks)
        now = self.input.init_joysticks()
        self.gestures.reset()
        self.dirty = True
        if added and now > had:
            self.input.device = "buttons"
            if not Controls.load().buttons:  # nobody said which button is which
                self.notify(i18n.t("notice.board"), i18n.t("notice.board_detail"), 10)
        elif not now:
            self.input.device = "keyboard"

    def _fit_gestures(self) -> None:
        """What a board has no button for goes to the ones it has, held."""
        there = self.controls.taught() or set(self.input.buttonmap.values())
        self.gestures.one_button = rin.SELECT in there and rin.BACK not in there
        self.gestures.no_menu = rin.BACK in there and rin.MENU not in there

    def learn_controls(self, controls: Controls) -> None:
        """What «Configurar botones» learned: from now on, and for the next start."""
        controls.save()
        self.controls = controls
        self.input.keymap = rin.build_keymap(self.config.keys)
        self.input.buttonmap = rin.build_buttonmap(self.config.buttons)
        controls.apply(self.input)
        self._fit_gestures()

    def _shutdown(self) -> None:
        try:
            self.mpd.close()
        finally:
            pygame.quit()

    # --- escenas ----------------------------------------------------------
    def set_scene(self, name: str) -> None:
        scene = self.scenes.get(name)
        if scene is not None:
            self.came_from = self.scene_name()
            self.scene = scene
            self.gestures.reset()
            scene.on_enter()
            self.dirty = True

    def open_menu(self) -> None:
        self.set_scene("menu")

    def open_owner(self) -> None:
        self._guarded("owner")

    def _guarded(self, name: str) -> None:
        """Go to one of the owner's screens, through the code when there is one."""
        self._after_code = name
        if self.settings.code:
            self.scenes["code"].setting = False
            self.set_scene("code")
        else:
            self.enter_owner()

    _after_code = "owner"

    def enter_owner(self) -> None:
        """The code was right, or there is none."""
        self.set_scene(self._after_code)

    def leave_panel(self) -> None:
        """Back from a panel: to the owner's menu, or to the empty library that opened the
        speakers' screen (a guest must not get into the settings through it)."""
        self.set_scene("library" if self._speakers_only else "owner")

    @property
    def _speakers_only(self) -> bool:
        lib = self.scenes.get("library")
        return self.scene_name() == "audio" and lib is not None and not lib.songs

    def ask_hold(self, title, lines, seconds, on_yes, back, legend, on_no=None) -> None:
        """Ask to hold Choose before something that cannot be undone."""
        self.scenes["hold"].ask(title, lines, seconds, on_yes, back, legend, on_no)
        self.set_scene("hold")

    def power_off(self) -> None:
        failed = panels.power_off()
        if failed:
            self.set_scene("owner")
            self.notify(i18n.t("notice.off_failed", detail=failed))

    # --- over any screen ----------------------------------------------------
    def notify(self, text: str, sub: str = "", seconds: float = 4.0, fraction=None) -> None:
        """A sign at the bottom of whatever screen this is, for a moment."""
        self._show(lambda s: self.skin.notice(s, text, sub, fraction), seconds)

    def show_letter(self, letter: str) -> None:
        self._show(lambda s: self.skin.letter_sign(s, letter), 0.8)

    def _show(self, draw, seconds: float) -> None:
        self.overlay = Overlay(draw, time.monotonic() + seconds)
        self._import_shown = False
        self.dirty = True

    # --- the music ----------------------------------------------------------
    def poll_soon(self) -> None:
        """Ask MPD at the next turn, not in up to a second: something was just changed."""
        self._last_poll = 0.0

    def transport(self, action: str) -> None:
        """The music's own controls, the same on every screen. In a venue, the owner says
        which of them guests may use."""
        needs = {
            rin.PLAYPAUSE: "pause",
            rin.NEXT: "skip",
            rin.PREV: "skip",
            rin.VOLUP: "volume",
            rin.VOLDOWN: "volume",
        }.get(action)
        if needs is None:
            return
        if not self.jukebox.allows(needs):
            self.notify(i18n.t("notice.not_guests"))
        elif action in (rin.VOLUP, rin.VOLDOWN):
            self._volume(5 if action == rin.VOLUP else -5)
        else:
            does = {
                rin.PLAYPAUSE: lambda c: c.toggle(),
                rin.NEXT: lambda c: c.next(),
                rin.PREV: lambda c: c.previous(),
            }[action]
            self.mpd_safe(does)
            self.poll_soon()

    def _volume(self, delta: int) -> None:
        got = []
        self.mpd_safe(lambda c: got.append(c.change_volume(delta)))
        if not got or got[0] is None:
            return
        self.state["status"] = {**self.state["status"], "volume": str(got[0])}
        name = i18n.t("nowplaying.volume")
        self._show(lambda s: self.skin.volume_sign(s, name, got[0]), 2.0)

    def _coin(self) -> None:
        if self.jukebox.coin():
            self.notify(i18n.t("notice.coin"), self._credits_text())

    def _credits_text(self) -> str:
        left = self.jukebox.credits
        if left is None:
            return ""
        if not left:
            return i18n.t("notice.no_credits")
        return i18n.t("notice.credit_one") if left == 1 else i18n.t("notice.credits", n=left)

    def choose(self, songs: list[dict[str, str]]) -> None:
        """Somebody chose a song, or a whole record: queue it and say when it plays."""
        got = []
        self.mpd_safe(lambda c: got.append(self.jukebox.choose(c, songs)))
        self.poll_soon()
        out = got[0] if got else None
        t = i18n.t
        name = library.song_label(library.fill_in(songs[0])) if songs else ""
        many = out is not None and out.count > 1
        if out is None or out.what == "failed":
            text, sub = t("notice.failed"), ""
        elif out.what == "waiting":
            text, sub = t("notice.waiting"), ""
        elif out.what == "full":
            text, sub = t("notice.full"), t("notice.full_detail")
        elif out.what == "no_credit":
            text, sub = t("notice.no_credit"), ""
        elif out.what == "playing":
            text = t("notice.playing_many", n=out.count) if many else t("notice.playing", song=name)
            sub = self._credits_text()
        else:
            text = t("notice.added_many", n=out.count) if many else t("notice.added", song=name)
            sub = t("notice.after_one") if out.ahead == 1 else t("notice.after", n=out.ahead)
            if self.jukebox.credits is not None:
                sub = f"{sub} · {self._credits_text()}"
        self.notify(text, sub)

    def scene_name(self) -> str:
        return next((name for name, s in self.scenes.items() if s is self.scene), "")

    def _wake(self) -> bool:
        """Someone touched a control: note it, and if the jukebox was lighting up, inviting or
        had gone to now playing by itself, go back to how it was. True if that was all."""
        self.last_input = time.monotonic()
        woke = self.booted_at is not None or self.attract or self._resume is not None
        self.booted_at = None
        self.attract = False
        if self._resume is not None:
            name, self._resume = self._resume, None
            if name != self.scene_name():
                self.set_scene(name)
        return woke

    def _check_boot(self, now: float) -> None:
        if self.booted_at is not None and now - self.booted_at >= self.BOOT_S:
            self.booted_at = None  # lit: from here a button does what it says

    def _check_idle(self, now: float) -> None:
        """Nobody has touched anything for IDLE_S: with music, go to now playing (R-31);
        without it, the attraction mode on the selector (D4)."""
        if now - self.last_input < self.IDLE_S or self.scene is None:
            return
        name = self.scene_name()
        if name in self.NO_IDLE:
            return
        playing = self.state["status"].get("state") == "play"
        if self.attract != (not playing):
            self.attract = not playing
            self.dirty = True
        target = "nowplaying" if playing else "library"
        if name != target or self.attract:
            if self._resume is None:
                self._resume = name
            if name != target:
                self.set_scene(target)

    # --- MPD --------------------------------------------------------------
    def _connect_mpd(self, retries: int = 30) -> bool:
        for _ in range(retries):
            try:
                self.mpd.connect()
                return True
            except (OSError, MPDError):
                time.sleep(1)
        return False

    def mpd_safe(self, fn) -> None:
        """Ejecuta una operación MPD reconectando si hace falta; nunca crashea la UI."""
        try:
            if not self.mpd.connected:
                self.mpd.connect()
            fn(self.mpd)
        except (OSError, MPDError):
            self.mpd.close()

    def _poll_state(self) -> None:
        now = time.time()
        if now - self._last_poll < 1.0:
            return
        self._last_poll = now
        try:
            if not self.mpd.connected:
                self.mpd.connect()
                # Asked before listing the songs: if a scan ends in between, the next check
                # sees another db_update and reads them again.
                self._db_update = self.mpd.stats().get("db_update")
                self._on_mpd_connected()  # recién conectado: poblar la biblioteca
            status, song = self.mpd.status(), self.mpd.current_song()
            if self._shows(status, self.state["status"]) or song != self.state["song"]:
                self.dirty = True
            started = song.get("file") != self.state["song"].get("file")
            if started and song.get("file") and status.get("state") == "play":
                self.song_started = time.monotonic()
            self.state["status"], self.state["song"] = status, song
            self._update_cover()
            self._update_next(status)
            library_songs = self.scenes["library"].songs if "library" in self.scenes else []
            if self.jukebox.follow(self.mpd, status, song, library_songs):
                self.poll_soon()
            scanning = "updating_db" in status
            if self._scanning and not scanning:  # db_update counts whole seconds: two scans
                self._db_update = None  # that end in the same one look like a single scan
                self._on_mpd_connected()
            self._scanning = scanning
            if now - self._last_stats >= 5.0:
                self._last_stats = now
                self._check_library_changed()
        except (OSError, MPDError):
            self.mpd.close()

    # What MPD counts second by second while a song plays.
    _CLOCK = ("elapsed", "time", "bitrate")

    def _shows(self, status: dict, before: dict) -> bool:
        """Whether this status changes what is on the screen: the time going by only does on a
        screen that shows it, so the others are not drawn again every second."""
        if getattr(self.scene, "shows_time", False):
            return status != before
        clock = self._CLOCK
        return any(status.get(k) != before.get(k) for k in {*status, *before} if k not in clock)

    def _update_cover(self) -> None:
        """Fetch the cover once per song, when the song changes (bytes, or None)."""
        uri = self.state["song"].get("file")
        if uri != self._cover_uri:
            self.state["cover"] = self.mpd.cover_art(uri) if uri else None
            self._cover_uri = uri  # after the fetch: if it fails, the next poll retries

    def _update_next(self, status: dict) -> None:
        """The song after this one in the queue ("Up next"), asked only when that changes."""
        pos = status.get("nextsong", "")
        key = (status.get("playlist"), pos)
        if key != self._next_key:
            self.state["next"] = self.mpd.song_at(int(pos)) if pos.isdigit() else {}
            self._next_key = key  # after asking: if it fails, the next poll asks again
            self.dirty = True

    def _check_library_changed(self) -> None:
        db_update = self.mpd.stats().get("db_update")
        if self._db_update is not None and db_update != self._db_update:
            self._on_mpd_connected()  # same refresh as on (re)connect
        self._db_update = db_update

    def _on_mpd_connected(self) -> None:
        # Al (re)conectar MPD refrescamos la biblioteca: como la UI arranca sin
        # esperar a MPD, on_enter pudo correr con MPD aún caído y dejarla vacía.
        lib = self.scenes.get("library")
        if lib is not None:
            lib.refresh()
            self.dirty = True
            if lib.songs and library.is_sample(lib.songs[0]) and not self._told_samples:
                self._told_samples = True
                self.notify(i18n.t("notice.samples"), i18n.t("notice.samples_detail"), 10)

    # --- header (branding) -----------------------------------------------
    def marquee_title(self) -> str:
        return self.settings.name or self.theme.title_for(i18n.language())

    def legend_items(self, legend: list[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
        """A screen's legend with the controls that were touched last: the keys of a keyboard
        by their name, or the caps and the stick of a cabinet. A button the board does not
        have is left out."""
        out = []
        for control, action, key in legend:
            if self.input.device == "keyboard":
                if control == "button":
                    name = _KEYS.get(action, "")
                    name = i18n.t(name) if name.startswith("legend.") else name
                    out.append(("key", name, i18n.t(key)))
                else:
                    out.append((control.replace("stick", "key"), "", i18n.t(key)))
            elif control != "button" or self.input.has(action):
                out.append((control, "", i18n.t(key)))
        return out

    # --- the rest of the system ----------------------------------------------
    def music_root(self) -> Path:
        return Path(self.config.music_dir)

    def restart_pc(self) -> None:
        failed = panels.power_off("reboot")
        if failed:
            self.notify(i18n.t("notice.off_failed", detail=failed))

    def reopen(self) -> None:
        """Close the app: the session opens it again, on the screen's new signal."""
        self.running = False

    def _check_system(self, now: float) -> None:
        """What root and the copy of a stick are doing (system.py), told on whatever screen."""
        if self._ok_at is not None and now >= self._ok_at:
            self._ok_at = None
            system.mark_ok()
        for name, news in self.watch.news(now).items():
            if name == "import":
                self._copying(news)
            elif name == "keys":
                self._offered = news.get("offered", [])
            elif news.get("remote") and news.get("state") == "running":
                self._being_installed()
        if self._offered and self.scene_name() not in (*self.NO_IDLE, "hold"):
            self._resume = None
            self.attract = False
            setup.offer_key(self, self._offered.pop(0))

    def _being_installed(self) -> None:
        """Another computer started the installer: every screen gives way to its progress."""
        if self.scene_name() != "installing":
            self.attract, self._resume = False, None
            self.scenes["installing"].begin(None)
            self.scenes["installing"].old = {}
            self.set_scene("installing")

    def _copying(self, now: dict) -> None:
        """The copy of a stick (R-27): how far it is, how it ended, and when to pull it out."""
        state, t = now.get("state"), i18n.t
        numbers = {k: now.get(k, 0) for k in ("done", "total", "new", "same", "failed")}
        if state == "copying":
            # A notice of something else (a song that was added) finishes its time first.
            if self.overlay is None or self._import_shown:
                part = numbers["done"] / max(1, numbers["total"])
                self.notify(t("import.copying", **numbers), t("import.wait"), 5.0, part)
                self._import_shown = True
            return
        text, sub = t(f"import.{state}", **numbers), ""
        if state == "done":
            text = t("import.done") if numbers["new"] == 1 else t("import.done_many", **numbers)
            if not numbers["new"]:
                text = t("import.nothing_new")
            sub = t("import.pull")
            if numbers["failed"]:
                sub = t("import.some_failed", **numbers)
            elif numbers["same"] and numbers["new"]:
                sub = t("import.same", **numbers)
        elif state == "full":
            sub = t("import.full_live" if sysinfo.is_live() else "import.full_disk")
        elif state in ("nothing", "removed"):
            sub = t(f"import.{state}_detail")
        self.notify(text, sub, 12.0)

    # --- theme --------------------------------------------------------------
    def theme_name(self) -> str:
        return self.theme.name

    def next_theme(self, step: int = 1) -> None:
        """Dress the jukebox in the next theme at once, and save it (theme.conf) for the next
        start; the live system forgets it when it is turned off, like everything else."""
        names = config.themes()
        if not names:
            return
        at = names.index(self.config.theme) if self.config.theme in names else -step
        self.config.theme = names[(at + step) % len(names)]
        self.theme = Theme.load(self.config.theme_dir, self.config.display)
        self.skin = Skin(self.theme)
        self.overlay = None  # it was drawn in the old one
        playing = self.scenes.get("nowplaying")
        if playing is not None:
            playing.restyle()
        i18n.save_value(config.THEME_CONF, "THEME", self.config.theme)
        self.dirty = True

    # --- idioma -----------------------------------------------------------
    def change_language(self, lang: str) -> None:
        """Switch every screen to `lang` and save it (language.conf) for the next start."""
        i18n.set_language(lang)
        i18n.save(lang)
        self.dirty = True
        lib = self.scenes.get("library")
        if lib is not None:
            lib.relabel()  # its rows were labeled in the old language
