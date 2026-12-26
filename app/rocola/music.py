"""The music on the disk: how much room it takes, how much is left, and deleting it.

/music belongs to `rocola` (the import leaves its songs in that user's name), so the app can
delete without being root. Nothing outside the music folder is ever touched.
"""

from __future__ import annotations

import os
import shutil
from collections.abc import Iterable
from pathlib import Path

# What the import leaves next to the songs; a folder with only this has no music any more.
LEFTOVERS = {".jpg", ".jpeg", ".png", ".webp"}


def inside(root: Path, uri: str) -> Path | None:
    """Where a song of the library is on the disk, or None if that would be outside `root`
    (or through a link, which could lead anywhere)."""
    if not uri or uri.startswith("/"):
        return None
    path = root / uri
    try:
        real = path.resolve(strict=True)
    except OSError:
        return None
    top = root.resolve()
    if top not in real.parents or real != top / uri or not real.is_file():
        return None
    return real


def size_of(root: Path, uris: Iterable[str]) -> int:
    total = 0
    for uri in uris:
        try:
            total += os.stat(root / uri).st_size
        except OSError:
            continue
    return total


def room(root: Path) -> tuple[int, int]:
    """(free, total) bytes of the disk the music lives on; zeros when it cannot be read."""
    try:
        usage = shutil.disk_usage(root)
    except OSError:
        return 0, 0
    return usage.free, usage.total


def delete(root: Path, uris: Iterable[str]) -> tuple[int, int]:
    """Delete songs, and the folders left with nothing but covers; (deleted, not deleted)."""
    done = failed = 0
    folders: set[Path] = set()
    for uri in uris:
        path = inside(root, uri)
        try:
            if path is None:
                raise OSError(uri)
            path.unlink()
        except OSError:
            failed += 1
            continue
        done += 1
        folders.add(path.parent)
    top = root.resolve()
    for folder in sorted(folders, key=lambda p: len(p.parts), reverse=True):
        _sweep(folder, top)
    return done, failed


def _sweep(folder: Path, top: Path) -> None:
    """Remove `folder` when no music is left in it, and then the ones above it."""
    while folder != top and top in folder.parents:
        try:
            left = list(folder.iterdir())
            if any(p.is_dir() or p.suffix.lower() not in LEFTOVERS for p in left):
                return
            for cover in left:
                cover.unlink()
            folder.rmdir()
        except OSError:
            return
        folder = folder.parent
