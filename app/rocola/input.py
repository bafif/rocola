"""Capa de input: traduce eventos de pygame (teclado + joystick) a acciones.

Autodetecta joysticks y deja el teclado siempre activo, así funciona con
encoders de arcade en modo teclado o en modo joystick sin configurar nada.
"""

from __future__ import annotations

import sys
from collections.abc import Mapping

import pygame

# --- Acciones de la rocola ---
UP = "up"
DOWN = "down"
LEFT = "left"
RIGHT = "right"
SELECT = "select"
BACK = "back"
PLAYPAUSE = "playpause"
NEXT = "next"
PREV = "prev"
VOLUP = "volup"
VOLDOWN = "voldown"
MENU = "menu"
COIN = "coin"  # the coin slot, wired as one more button
OWNER = "owner"  # the owner's menu: a key switch in the cabinet, or Menu held down

ACTIONS = frozenset(
    {UP, DOWN, LEFT, RIGHT, SELECT, BACK, PLAYPAUSE, NEXT, PREV, VOLUP, VOLDOWN, MENU, COIN, OWNER}
)
DIRECTIONS = (UP, DOWN, LEFT, RIGHT)
# Only the gestures below send these: the stick held to a side, and what it was held for.
JUMP_LEFT = "jump_left"
JUMP_RIGHT = "jump_right"
# En rocola.toml, "none" saca un mapeo por defecto.
UNMAP = "none"

DEFAULT_KEYMAP = {
    pygame.K_UP: UP,
    pygame.K_DOWN: DOWN,
    pygame.K_LEFT: LEFT,
    pygame.K_RIGHT: RIGHT,
    pygame.K_RETURN: SELECT,
    pygame.K_KP_ENTER: SELECT,
    pygame.K_ESCAPE: BACK,
    pygame.K_BACKSPACE: BACK,
    pygame.K_SPACE: PLAYPAUSE,
    pygame.K_n: NEXT,
    pygame.K_p: PREV,
    pygame.K_PLUS: VOLUP,
    pygame.K_EQUALS: VOLUP,
    pygame.K_KP_PLUS: VOLUP,
    pygame.K_MINUS: VOLDOWN,
    pygame.K_KP_MINUS: VOLDOWN,
    pygame.K_F10: MENU,
    pygame.K_5: COIN,
}

# Mapeo típico de encoders/gamepads de arcade (se ajusta con [buttons] en rocola.toml).
DEFAULT_BUTTONMAP = {
    0: SELECT,
    1: BACK,
    2: PLAYPAUSE,
    3: MENU,
    4: PREV,
    5: NEXT,
    6: VOLDOWN,
    7: VOLUP,
}


def _warn(msg: str) -> None:
    print(f"rocola: {msg}", file=sys.stderr)


def _apply(mapping: dict[int, str], code: int, action: str, where: str) -> None:
    if action == UNMAP:
        mapping.pop(code, None)
    elif action in ACTIONS:
        mapping[code] = action
    else:
        _warn(f"acción desconocida {action!r} en {where}; se ignora")


def build_keymap(overrides: Mapping[str, str] | None = None) -> dict[int, str]:
    """DEFAULT_KEYMAP más la tabla [keys] de rocola.toml.

    Las claves son nombres de tecla de SDL ("f10", "a", "return", "space"); "none" saca
    la tecla. Una tecla o acción desconocida se ignora: la config nunca tumba la app.
    Llamar después de pygame.init().
    """
    keymap = dict(DEFAULT_KEYMAP)
    for name, action in (overrides or {}).items():
        try:
            code = pygame.key.key_code(name)
        except (ValueError, pygame.error):
            _warn(f"tecla desconocida {name!r} en [keys]; se ignora")
            continue
        _apply(keymap, code, action, f"[keys] {name}")
    return keymap


def build_buttonmap(overrides: Mapping[int, str] | None = None) -> dict[int, str]:
    """DEFAULT_BUTTONMAP más la tabla [buttons] de rocola.toml (índice de botón -> acción)."""
    buttonmap = dict(DEFAULT_BUTTONMAP)
    for button, action in (overrides or {}).items():
        _apply(buttonmap, button, action, f"[buttons] {button}")
    return buttonmap


# What the stick does: (kind, number, side) -> action. An even axis is horizontal, as the
# encoders send it; a stick wired the other way round is taught in «Configurar botones».
def default_stick(kind: str, number: int, side: int) -> str:
    if kind == "hat":
        return {0: (LEFT, RIGHT), 1: (DOWN, UP)}[number % 2][side > 0]
    return ((LEFT, RIGHT) if number % 2 == 0 else (UP, DOWN))[side > 0]


class InputManager:
    """Turns pygame's events into the jukebox's actions, and knows what is being held."""

    def __init__(self, keymap=None, buttonmap=None, deadzone: float = 0.5, stick=None):
        self.keymap = dict(DEFAULT_KEYMAP) if keymap is None else dict(keymap)
        self.buttonmap = dict(DEFAULT_BUTTONMAP) if buttonmap is None else dict(buttonmap)
        self.stick: dict[tuple[str, int, int], str] = dict(stick or {})
        self.deadzone = deadzone
        self.joysticks: list = []
        self._axis_state: dict = {}
        self._down: dict[tuple, str | None] = {}  # what is pressed now -> its action
        self.device = "keyboard"  # what was touched last: the legends show its controls

    def init_joysticks(self) -> int:
        pygame.joystick.init()
        self.joysticks = []
        for i in range(pygame.joystick.get_count()):
            joy = pygame.joystick.Joystick(i)
            joy.init()
            self.joysticks.append(joy)
        # A board that was unplugged never sends its releases.
        self._down = {k: a for k, a in self._down.items() if k[0] == "key"}
        self._axis_state = {}
        return len(self.joysticks)

    def changes(self, event) -> list[tuple[tuple, str | None, bool]]:
        """What an event presses or lets go: (control, its action or None, pressed)."""
        if event.type in (pygame.KEYDOWN, pygame.KEYUP):
            control = ("key", event.key)
            return self._change(control, self.keymap.get(event.key), event.type == pygame.KEYDOWN)
        if event.type in (pygame.JOYBUTTONDOWN, pygame.JOYBUTTONUP):
            control = ("button", event.joy, event.button)
            action = self.buttonmap.get(event.button)
            return self._change(control, action, event.type == pygame.JOYBUTTONDOWN)
        if event.type == pygame.JOYHATMOTION:
            out = []
            for i, value in enumerate(event.value):
                out += self._move("hat", event.joy, getattr(event, "hat", 0) * 2 + i, value)
            return out
        if event.type == pygame.JOYAXISMOTION:
            value = event.value
            side = -1 if value <= -self.deadzone else (1 if value >= self.deadzone else 0)
            return self._move("axis", event.joy, event.axis, side)
        return []

    def _change(self, control: tuple, action: str | None, pressed: bool) -> list:
        if pressed:
            self.device = "keyboard" if control[0] == "key" else "buttons"
            self._down[control] = action
        else:
            action = self._down.pop(control, None)  # what it did when it went down
        return [(control, action, pressed)]

    def _move(self, kind: str, joy: int, number: int, side: int) -> list:
        """The stick, by axis or by hat: to a side, back to the center, or straight across."""
        before = self._axis_state.get((kind, joy, number), 0)
        if side == before:
            return []  # still held: no new press
        self._axis_state[(kind, joy, number)] = side
        out = []
        if before:
            out += self._change((kind, joy, number, before), None, False)
        if side:
            action = self.stick.get((kind, number, side)) or default_stick(kind, number, side)
            out += self._change((kind, joy, number, side), action, True)
        return out

    def translate(self, event) -> str | None:
        """The action an event starts, or None (a release, a control that does nothing)."""
        return next((action for _c, action, pressed in self.changes(event) if pressed), None)

    def held_buttons(self) -> tuple:
        """The buttons and keys (not the stick) that are down now."""
        return tuple(control for control in self._down if control[0] in ("button", "key"))

    def action_of(self, held: tuple) -> str | None:
        """What a control that is down does."""
        return self._down.get(held)

    def has(self, action: str) -> bool:
        """Some button of the board does `action`."""
        return action in self.buttonmap.values()


class Gestures:
    """What holding a control does. It takes presses and releases and gives back actions.

    - The stick repeats, faster and faster; held to a side, it jumps (JUMP_LEFT, JUMP_RIGHT):
      a letter in a list in order, pages anywhere else.
    - Pause pauses with a tap and skips the song when held.
    - Menu opens the guests' menu with a tap and the owner's when held.
    - Without a Menu button, Back held for longer does the same.
    - With a single button (a stick and one button), a tap chooses, holding it goes back and
      holding it longer opens the menu.

    Everything else acts as soon as it is pressed. `poll()` gives what became due by the clock.
    """

    REPEAT_AFTER_S = 0.45
    REPEAT_S = (0.16, 0.11, 0.075, 0.05)  # each speed lasts SPEED_STEPS cards
    SPEED_STEPS = 6
    JUMP_S = 0.28
    SKIP_S = 0.7
    OWNER_S = 3.0
    ONE_BUTTON_BACK_S = 0.7
    ONE_BUTTON_MENU_S = 2.0
    ONE_BUTTON_OWNER_S = 5.0

    def __init__(self) -> None:
        self.one_button = False
        self.no_menu = False
        self.confirming = False  # the screen asks to hold Choose: that is all it means there
        self._held: dict[str, float] = {}  # action -> when it went down
        self._fired: dict[str, int] = {}  # directions: how many times it repeated
        self._due: dict[str, float] = {}

    def reset(self) -> None:
        """Forget what is held: the next screen must not get the rest of this gesture."""
        self._held.clear()
        self._fired.clear()
        self._due.clear()

    @property
    def active(self) -> bool:
        """Something held will act by itself: the loop must not sleep long."""
        return bool(self._held)

    def held(self, action: str, now: float) -> float:
        """How long `action` has been held, in seconds; 0 when it is not."""
        since = self._held.get(action)
        return 0.0 if since is None else max(0.0, now - since)

    def press(self, action: str, now: float) -> list[str]:
        self._held[action] = now
        if action in DIRECTIONS:
            self._fired[action] = 0
            self._due[action] = now + self.REPEAT_AFTER_S
            return [action]
        if action in (PLAYPAUSE, MENU) or action in self._stretched():
            return []  # what it does depends on how long it is held
        return [action]

    def release(self, action: str, now: float) -> list[str]:
        since = self._held.pop(action, None)
        self._due.pop(action, None)
        if since is None:
            return []  # it already did what holding it does, or the screen changed
        if action in (PLAYPAUSE, MENU):
            return [action]
        if action == SELECT and self.one_button:
            seconds = now - since
            if seconds >= self.ONE_BUTTON_MENU_S:
                return [MENU]
            return [BACK if seconds >= self.ONE_BUTTON_BACK_S else SELECT]
        if action == BACK and self.no_menu:
            return [MENU if now - since >= self.ONE_BUTTON_MENU_S else BACK]
        return []

    def _stretched(self) -> tuple[str, ...]:
        """The buttons that also do the work of the ones this board does not have."""
        if self.one_button:
            return (SELECT,)
        return (BACK,) if self.no_menu else ()

    def poll(self, now: float) -> list[str]:
        out = []
        for action, seconds, does in (
            (PLAYPAUSE, self.SKIP_S, NEXT),
            (MENU, self.OWNER_S, OWNER),
            *((action, self.ONE_BUTTON_OWNER_S, OWNER) for action in self._stretched()),
        ):
            if self.confirming and action == SELECT:
                continue
            if action in self._held and now - self._held[action] >= seconds:
                del self._held[action]  # done: letting go does nothing more
                out.append(does)
        for action, due in list(self._due.items()):
            if now < due:
                continue
            self._fired[action] += 1
            if action in (UP, DOWN):
                speed = min(len(self.REPEAT_S) - 1, self._fired[action] // self.SPEED_STEPS)
                self._due[action] = now + self.REPEAT_S[speed]
                out.append(action)
            else:
                self._due[action] = now + self.JUMP_S
                out.append(JUMP_LEFT if action == LEFT else JUMP_RIGHT)
        return out
