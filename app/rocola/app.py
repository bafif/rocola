"""RocolaApp — orquestador: inicializa SDL, conecta MPD y corre el loop principal."""

from __future__ import annotations

import os
import subprocess
import time

import pygame

from . import config, i18n, ui
from . import input as rin
from .config import Config
from .effects import EffectsGovernor
from .mpdclient import MPDClient, MPDError
from .skin import Skin
from .theme import Theme

# Root unit that runs the installer on its own console (os/rootfs-overlay).
INSTALLER_UNIT = "rocola-installer.service"

# Expose events: the window has to be drawn again although nothing in it changed.
_EXPOSE = {getattr(pygame, n) for n in ("VIDEOEXPOSE", "WINDOWEXPOSED") if hasattr(pygame, n)}


class RocolaApp:
    # With nothing moving, the loop waits for input this long between turns (it wakes at
    # once on a button) and draws again at least once a HEARTBEAT_S, for the scenes that
    # count seconds (Bluetooth, the controls test).
    IDLE_WAIT_MS = 250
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
    NO_IDLE = ("inputtest", "btpair")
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
        self.theme: Theme | None = None
        self.skin: Skin | None = None
        self.dirty = True  # something changed since the last frame drawn
        self.effects = EffectsGovernor(self.config.effects)
        self.screen = None
        self.clock = None
        self.scenes: dict = {}
        self.scene = None
        self.state: dict = {"song": {}, "status": {}, "cover": None, "next": {}}
        self._cover_uri: str | None = None  # song whose cover is in state["cover"]
        self.running = False
        self._last_poll = 0.0
        # MPD's `db_update` seen last; when it changes (music imported from a USB
        # stick, auto_update, "Actualizar biblioteca") the library is reloaded.
        self._db_update: str | None = None
        self._last_stats = 0.0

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

        self.theme = Theme.load(self.config.theme_dir, self.config.display)
        self.skin = Skin(self.theme)
        # Los nombres de tecla de rocola.toml se resuelven con SDL: después de pygame.init().
        self.input.keymap = rin.build_keymap(self.config.keys)
        self.input.buttonmap = rin.build_buttonmap(self.config.buttons)
        self.input.init_joysticks()
        # En runtime no bloqueamos esperando a MPD: la UI tiene que dibujar de
        # inmediato (si no, el arranque queda en NEGRO hasta que MPD responde, ~30s
        # en hardware lento). El loop conecta en segundo plano y _on_mpd_connected
        # puebla la biblioteca al conectar. En modo captura sí intentamos 1 vez.
        self._connect_mpd(retries=1 if self.config.screenshot else 0)

        self.scenes = {
            "library": ui.LibraryScene(self),
            "nowplaying": ui.NowPlayingScene(self),
            "menu": ui.MenuScene(self),
            "audio": ui.AudioScene(self),
            "info": ui.InfoScene(self),
            "inputtest": ui.InputTestScene(self),
            "btpair": ui.BtPairScene(self),
        }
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

        self.running = True
        last_draw = 0.0
        was_animating = False
        while self.running:
            animating = bool(self.scene and self.scene.animating)
            if was_animating and not animating:
                self.dirty = True  # the last moving frame is on screen: draw the still one
            was_animating = animating
            self._handle_events(0 if animating or self.dirty else self.IDLE_WAIT_MS)
            # Dibujar PRIMERO: la UI aparece desde el primer frame, sin esperar a
            # MPD. Recién después sondeamos/(re)conectamos MPD, así un MPD lento o
            # caído no deja la pantalla en negro al arrancar (sólo la congela un
            # instante mientras reintenta, ya con la UI visible).
            now = time.monotonic()
            if self.dirty or animating or now - last_draw >= self.HEARTBEAT_S:
                self.motion_only = animating and not self.dirty
                self.dirty = False  # before draw(): a scene that switches sets it again
                last_draw = now
                started = time.perf_counter()
                self._present(self._draw())
                if animating and self.effects.frame((time.perf_counter() - started) * 1000):
                    self.dirty = True  # a level less: what it leaves out goes away now
            self._poll_state()
            self._check_boot(time.monotonic())
            self._check_idle(time.monotonic())
            if animating:  # lamps alone step a few times a second: no need for 30 frames
                self.clock.tick(getattr(self.scene, "fps", None) or self.config.fps)

        self._shutdown()

    def _draw(self) -> list | None:
        """The scene, with the theme's scanlines over what it drew; the rects that changed."""
        rects = self.scene.draw(self.screen) if self.scene else None
        if getattr(self.scene, "scanlines", False) and self.effects.level != "apagado":
            self.skin.scanlines(self.screen, rects)
        return rects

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
            elif event.type in (
                pygame.KEYDOWN,
                pygame.JOYBUTTONDOWN,
                pygame.JOYAXISMOTION,
                pygame.JOYHATMOTION,
            ):
                action = self.input.translate(event)
                self.dirty = True
                touched = action is not None or event.type in (pygame.KEYDOWN, pygame.JOYBUTTONDOWN)
                if touched and self._wake():
                    continue  # the first button only wakes the jukebox
                record = getattr(self.scene, "record", None)
                if record is not None:
                    record(event, action)  # la prueba de controles recibe todo, crudo
                elif action and self.scene:
                    self.scene.handle(action)
            elif event.type in (pygame.JOYDEVICEADDED, pygame.JOYDEVICEREMOVED):
                self.input.init_joysticks()
            elif event.type in _EXPOSE:
                self.dirty = True

    def _shutdown(self) -> None:
        try:
            self.mpd.close()
        finally:
            pygame.quit()

    # --- escenas ----------------------------------------------------------
    def set_scene(self, name: str) -> None:
        scene = self.scenes.get(name)
        if scene is not None:
            self.scene = scene
            scene.on_enter()
            self.dirty = True

    def open_menu(self) -> None:
        self.set_scene("menu")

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
            if status != self.state["status"] or song != self.state["song"]:
                self.dirty = True
            started = song.get("file") != self.state["song"].get("file")
            if started and song.get("file") and status.get("state") == "play":
                self.song_started = time.monotonic()
            self.state["status"], self.state["song"] = status, song
            self._update_cover()
            self._update_next(status)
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

    # --- header (branding) -----------------------------------------------
    def marquee_title(self) -> str:
        return self.theme.title_for(i18n.language())

    def button_label(self, action: str) -> str:
        """What the cap of `action`'s button says in the legends: its number, as docs/06 and
        «Probar controles» call it; "" when no button does it (a keyboard only)."""
        buttons = getattr(getattr(self, "input", None), "buttonmap", None) or {}
        found = sorted(i for i, a in buttons.items() if a == action)
        return str(found[0]) if found else ""

    # --- instalador -------------------------------------------------------
    def launch_installer(self) -> str | None:
        """Open the guided installer (whiptail, as root) on its own console.

        The app runs as `rocola`, who is not root and has no sudo: systemd starts
        rocola-installer.service, and a polkit rule lets this user start that one unit
        and nothing else. The unit switches to its console and back when it ends.
        Returns None once it is on its way, or what to show on screen when it is not.
        """
        try:
            r = subprocess.run(
                ["systemctl", "start", "--no-block", "--no-ask-password", INSTALLER_UNIT],
                capture_output=True,
                text=True,
                timeout=10,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return i18n.t("installer.failed_detail", detail=exc)
        if r.returncode != 0:
            detail = (r.stderr or r.stdout).strip().splitlines()
            if detail:
                return i18n.t("installer.failed_detail", detail=detail[-1])
            return i18n.t("installer.failed")
        self.set_scene("library")
        return None

    # --- theme --------------------------------------------------------------
    def theme_name(self) -> str:
        return self.theme.name

    def next_theme(self) -> None:
        """Dress the jukebox in the next theme at once, and save it (theme.conf) for the next
        start; the live system forgets it when it is turned off, like everything else."""
        names = config.themes()
        if not names:
            return
        at = names.index(self.config.theme) if self.config.theme in names else -1
        self.config.theme = names[(at + 1) % len(names)]
        self.theme = Theme.load(self.config.theme_dir, self.config.display)
        self.skin = Skin(self.theme)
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
