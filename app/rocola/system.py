"""What the app and the part of the system that is root tell each other, through files in /run.

The app runs as `rocola`, with no permission over disks, SSH or the screen's signal. It leaves
what it wants in /run/rocola and starts one of a few units (polkit lets it start those and no
other); each unit checks what it is asked and answers in /run/rocola-system, which only root
writes. See os/rootfs-overlay/etc/polkit-1/rules.d/49-rocola-installer.rules.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

RUN = Path(os.environ.get("ROCOLA_RUN", "/run/rocola"))
SYSTEM = Path(os.environ.get("ROCOLA_RUN_SYSTEM", "/run/rocola-system"))

PROBE = "rocola-disk-probe.service"
INSTALLER = "rocola-installer.service"
KEYS = "rocola-keys.service"
SCREEN = "rocola-display-apply.service"


def read(name: str) -> dict:
    """A status file, by name; {} when it is not there or half written."""
    path = (RUN if name == "import" else SYSTEM) / f"{name}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def ask(unit: str, name: str = "", text: str = "", wait: float = 0.0) -> str | None:
    """Leave a request and start the unit that reads it; what went wrong, or None. With `wait`,
    until it finishes (at most that many seconds)."""
    try:
        if name:
            new = RUN / f"{name}.new"
            new.write_text(text, encoding="utf-8")
            os.replace(new, RUN / name)
        args = ["systemctl", "start", "--no-ask-password", *([] if wait else ["--no-block"]), unit]
        r = subprocess.run(args, capture_output=True, text=True, timeout=wait or 5)
    except (OSError, subprocess.SubprocessError) as exc:
        return str(exc)
    return None if r.returncode == 0 else ((r.stderr or r.stdout).strip() or str(r.returncode))


def short_name() -> str:
    """The two letters of this jukebox on the network ("7F")."""
    try:
        text = (SYSTEM / "name").read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    return text if re.fullmatch(r"[0-9A-F]{2}", text) else ""


def mark_ok() -> None:
    """The jukebox got to the screen: GRUB stops counting (rocola-boot-ok.path)."""
    try:
        (RUN / "ui-ok").touch()
    except OSError:
        pass


def _is_new(copy: dict) -> bool:
    """Whether the end of this copy is still to be told: the app also opens again on its own
    (another type of screen), and it was already said."""
    if copy.get("state") == "copying" or "id" not in copy:
        return True
    told, this = RUN / "import-told", str(copy["id"])
    try:
        if told.exists() and told.read_text(encoding="utf-8") == this:
            return False
        told.write_text(this, encoding="utf-8")
    except OSError:
        pass
    return True


class Watch:
    """The status files that changed since they were last looked at."""

    NAMES = ("import", "keys", "install")
    EVERY_S = 0.5

    def __init__(self) -> None:
        self._last = -self.EVERY_S
        self._seen: dict[str, dict] = {}

    def news(self, now: float) -> dict[str, dict]:
        if now - self._last < self.EVERY_S:
            return {}
        self._last = now
        out = {}
        for name in self.NAMES:
            data = read(name)
            if data and data != self._seen.get(name):
                self._seen[name] = data
                if name != "import" or _is_new(data):
                    out[name] = data
        return out
