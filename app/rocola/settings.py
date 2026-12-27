"""What the owner chooses on screen: how the jukebox is used and what its buttons are.

Two files of /etc/rocola that `rocola` can write, next to theme.conf and language.conf, both
with a KEY=value a line: settings.conf (home or venue, coins, what plays when the queue ends)
and controls.conf (what «Configurar botones» learned). A value that makes no sense is ignored:
a bad file never keeps the jukebox from starting.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field, fields
from pathlib import Path

import pygame

from . import i18n
from . import input as rin

SETTINGS_CONF = Path(os.environ.get("ROCOLA_SETTINGS_CONF", "/etc/rocola/settings.conf"))
CONTROLS_CONF = Path(os.environ.get("ROCOLA_CONTROLS_CONF", "/etc/rocola/controls.conf"))

NAME_MAX = 24


def read_conf(path: Path) -> dict[str, str]:
    """The KEY=value lines of a file; empty when it cannot be read."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return {}
    out = {}
    for line in text.splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and not key.startswith("#"):
            out[key.strip()] = value.strip()
    return out


@dataclass
class Settings:
    """How this jukebox is used. The defaults are those of a home."""

    # "casa": everything is free. "local": a song costs a credit and the menu has a code.
    use: str = "casa"
    # Songs a coin buys, in a venue.
    songs_per_coin: int = 1
    # What a guest may do in a venue (at home, everything).
    guests_skip: bool = False
    guests_pause: bool = False
    guests_volume: bool = True
    # Songs that may be waiting at once; 0 for no limit.
    queue_limit: int = 0
    # When the queue ends: "azar" (the jukebox picks, until it is turned off) or "silencio".
    after_queue: str = "azar"
    # The four digits that open the owner's menu; empty for none.
    code: str = ""
    start_sound: bool = True
    # The name on the marquee, instead of the theme's.
    name: str = ""

    CHOICES = {
        "use": ("casa", "local"),
        "after_queue": ("azar", "silencio"),
        "songs_per_coin": (1, 2, 3, 4, 5),
        "queue_limit": (0, 5, 10, 20, 40),
    }

    @property
    def venue(self) -> bool:
        return self.use == "local"

    @classmethod
    def load(cls, path: Path | None = None) -> Settings:
        out = cls()
        saved = read_conf(path or SETTINGS_CONF)
        for f in fields(cls):
            text = saved.get(f.name.upper())
            if text is None:
                continue
            value = out._parse(f.name, text)
            if value is not None:
                setattr(out, f.name, value)
        return out

    def _parse(self, name: str, text: str):
        """The value `text` says for a setting, or None when it does not say one."""
        if name in self.CHOICES:
            return next((c for c in self.CHOICES[name] if str(c) == text), None)
        if isinstance(getattr(self, name), bool):
            return {"si": True, "no": False}.get(text)
        if name == "code":
            return text if text == "" or (len(text) == 4 and text.isdecimal()) else None
        return " ".join(text.split())[:NAME_MAX]

    def set(self, name: str, value, path: Path | None = None) -> bool:
        """Change a setting and save it; False when it could not be written (it still counts
        until the jukebox is turned off)."""
        setattr(self, name, value)
        text = {True: "si", False: "no"}[value] if isinstance(value, bool) else str(value)
        return i18n.save_value(path or SETTINGS_CONF, name.upper(), text)

    def cycle(self, name: str, step: int = 1, path: Path | None = None) -> None:
        """The next value of a setting with a few, or the other one of a yes or no."""
        value = getattr(self, name)
        if isinstance(value, bool):
            self.set(name, not value, path)
            return
        choices = self.CHOICES[name]
        self.set(name, choices[(choices.index(value) + step) % len(choices)], path)


@dataclass
class Controls:
    """What «Configurar botones» learned: buttons, the stick and an encoder's keys."""

    buttons: dict[int, str] = field(default_factory=dict)
    stick: dict[tuple[str, int, int], str] = field(default_factory=dict)
    keys: dict[int, str] = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path | None = None) -> Controls:
        """Call it after pygame.init(): the keys are saved by their SDL names."""
        out = cls()
        for control, action in read_conf(path or CONTROLS_CONF).items():
            words = control.split(None, 1)
            if action not in rin.ACTIONS or len(words) != 2:
                continue
            kind, what = words
            try:
                if kind == "button":
                    out.buttons[int(what)] = action
                elif kind in ("axis", "hat"):
                    out.stick[(kind, int(what[:-1]), {"-": -1, "+": 1}[what[-1]])] = action
                elif kind == "key":
                    out.keys[pygame.key.key_code(what)] = action
            except (ValueError, KeyError, pygame.error):
                continue
        return out

    def learn(self, control: tuple, action: str) -> None:
        """`control` (as InputManager.changes() names it) does `action` from now on."""
        if control[0] == "key":
            self.keys[control[1]] = action
        elif control[0] == "button":
            self.buttons[control[2]] = action
        else:
            kind, _joy, number, side = control
            self.stick[(kind, number, side)] = action

    def knows(self, control: tuple) -> bool:
        """`control` was already taught something."""
        if control[0] == "key":
            return control[1] in self.keys
        if control[0] == "button":
            return control[2] in self.buttons
        kind, _joy, number, side = control
        return (kind, number, side) in self.stick

    def taught(self) -> set[str]:
        """What the board's buttons do, or the keys of an encoder that sends keys; empty when
        nobody set them up."""
        found = {*self.buttons.values(), *self.keys.values()}
        return found - set(rin.DIRECTIONS)

    def save(self, path: Path | None = None) -> bool:
        lines = ["# Written by the jukebox (Configurar botones / Set up the buttons)."]
        lines += [f"button {n}={a}" for n, a in sorted(self.buttons.items())]
        lines += [
            f"{kind} {n}{'+' if side > 0 else '-'}={a}"
            for (kind, n, side), a in sorted(self.stick.items())
        ]
        lines += [f"key {pygame.key.name(k)}={a}" for k, a in sorted(self.keys.items())]
        try:
            (path or CONTROLS_CONF).write_text("\n".join(lines) + "\n", encoding="utf-8")
        except OSError:
            return False
        return True

    def apply(self, manager: rin.InputManager) -> None:
        """Buttons that were taught replace all the others: what the board sends on the rest
        was not asked for. Taught keys add to the keyboard's, which always works."""
        if self.buttons:
            manager.buttonmap = dict(self.buttons)
        manager.stick = dict(self.stick)
        manager.keymap.update(self.keys)
