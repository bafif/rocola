"""How much the jukebox moves: the effects level and the guard that lowers it on a slow PC.

`effects` in rocola.toml is "completo", "suave" or "apagado" (also "full", "soft", "off").
The scenes ask `level` before drawing anything that moves. When the frames of a whole window
take more than BUDGET_MS, "completo" goes down to "suave" (fewer frames a second), and it
comes back once there is time to spare. The guard never stops the animations: only the
setting does.
"""

from __future__ import annotations

import sys

LEVELS = ("completo", "suave", "apagado")
_ALIASES = {"full": "completo", "soft": "suave", "off": "apagado"}


def parse_level(value: object, default: str = "completo") -> str:
    """The level named by `value` (Spanish or English), or `default` if it names none."""
    if not isinstance(value, str):
        return default
    name = value.strip().lower()
    name = _ALIASES.get(name, name)
    return name if name in LEVELS else default


class EffectsGovernor:
    """Measures every frame and slows the animations while the PC cannot keep up."""

    BUDGET_MS = 30.0  # a frame at 30 fps has 33 ms
    WINDOW = 60  # frames per measure
    CALM = 5  # measures in a row with time to spare before going back up

    def __init__(self, level: str = "completo") -> None:
        self.level = self.chosen = parse_level(level)
        self._frames: list[float] = []
        self._calm = 0

    def frame(self, ms: float) -> bool:
        """Record how long one frame took to draw; True when this changed the level."""
        self._frames.append(ms)
        if len(self._frames) < self.WINDOW:
            return False
        # The median: a song that starts or a library being read is a few slow frames, not a
        # slow PC.
        typical = sorted(self._frames)[len(self._frames) // 2]
        self._frames.clear()
        if typical > self.BUDGET_MS and self.level == "completo":
            return self._change("suave", typical)
        spare = typical <= self.BUDGET_MS * 0.6 and self.level != self.chosen
        self._calm = self._calm + 1 if spare else 0
        if self._calm >= self.CALM:
            return self._change(self.chosen, typical)
        return False

    def _change(self, level: str, ms: float) -> bool:
        old, self.level, self._calm = self.level, level, 0
        print(f"[rocola] effects: {old} -> {level} (typical frame {ms:.1f} ms)", file=sys.stderr)
        return True
