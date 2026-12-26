"""The parts of RocolaApp every screen counts on, for the pretend apps of the tests."""

from __future__ import annotations

from rocola import app as rapp
from rocola import input as rin
from rocola.config import Config
from rocola.jukebox import Coins, Jukebox
from rocola.settings import Settings


class AppParts:
    """Mixed into a test's FakeApp: the defaults of a jukebox at home, saving nothing."""

    motion_only = False
    song_started = None
    booted_at = None
    attract = False
    BOOT_S = 1.0
    came_from = ""
    dirty = False
    legend_items = rapp.RocolaApp.legend_items
    OWNER_SCENES = rapp.RocolaApp.OWNER_SCENES
    _parts = None

    def _part(self, name):
        if self._parts is None:
            settings = Settings()
            self._parts = {
                "settings": settings,
                "jukebox": Jukebox(settings, Coins(rapp.config.Path("/nonexistent/coins"))),
                "gestures": rin.Gestures(),
                "input": rin.InputManager(),
                "config": Config(),
                "notices": [],
            }
        return self._parts[name]

    settings = property(lambda self: self._part("settings"))
    jukebox = property(lambda self: self._part("jukebox"))
    gestures = property(lambda self: self._part("gestures"))
    input = property(lambda self: self._part("input"))
    config = property(lambda self: self._part("config"))
    notices = property(lambda self: self._part("notices"))

    def notify(self, text, sub="", seconds=4.0, fraction=None):
        self.notices.append(text)

    def marquee_title(self):
        return "ROCOLA"

    def theme_name(self):
        return "Ámbar"

    def transport(self, action):
        self.notices.append(action)
