#!/usr/bin/env python3
"""Films the jukebox dressed in a theme: it lights up, someone picks a song and it plays.

The app itself draws every frame; only the clock and MPD are pretend, so each frame lasts
exactly 1/30 s however slow the PC is and two runs give the same film. The music is that of
fake-mpd.py, with made-up covers. Needs ffmpeg.

Use: theme-video.py <theme> <folder> [es|en]
Leaves <theme>.mp4 (640x480, 30 fps, silent), <theme>.jpg (its poster) and <theme>.webp (a
smaller loop, for places that only take images). `make theme-videos` films them all.
"""

from __future__ import annotations

import importlib.util
import io
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIZE = (640, 480)
FPS = 30

# (second, action): what the hand on the controls does. The last ones go from
# the song just chosen to the record playing.
SCRIPT = [
    (2.0, "down"),
    (2.5, "down"),
    (3.0, "right"),
    (3.9, "left"),
    (4.5, "right"),
    (5.0, "up"),
    (5.6, "select"),  # an artist
    (6.6, "select"),  # an album
    (7.2, "down"),  # past "play all" and "shuffle"
    (7.5, "down"),
    (7.8, "down"),
    (8.3, "select"),  # a song
    (9.4, "back"),
    (9.4, "back"),
    (9.4, "back"),  # now playing
]
SECONDS = 15.0
POSTER_AT = 11.0
LOOP = (4.0, 8.0)  # the loop's start and length
START = 1000.0  # the pretend clock's first second


class Clock:
    now = START

    def time(self) -> float:
        return self.now

    monotonic = perf_counter = time

    def sleep(self, _seconds: float) -> None: ...


class Player:
    """As much of MPDClient as the jukebox uses, with the songs in memory."""

    connected = True

    def __init__(self, songs: list[dict], clock: Clock, cover) -> None:
        self.songs, self.clock, self.cover = songs, clock, cover
        self.playing: dict = {}
        self.since = 0.0

    def all_files(self) -> list[dict]:
        return self.songs

    def play_uri(self, uri: str) -> None:
        self.playing = next(s for s in self.songs if s["file"] == uri)
        self.since = self.clock.now

    def play_uris(self, uris: list[str]) -> int:
        self.play_uri(uris[0])
        return len(uris)

    def queue(self) -> list[dict]:
        """The song playing and the one after it, or nothing before the first is chosen."""
        return [self.playing, self.song_at(1)] if self.playing else []

    def current_song(self) -> dict:
        return self.playing

    def status(self) -> dict:
        if not self.playing:
            return {"state": "stop", "volume": "70"}
        elapsed = self.clock.now - self.since
        return {
            "state": "play",
            "volume": "70",
            "elapsed": f"{elapsed:.1f}",
            "duration": "24.0",  # short, so the lamps move while filming
            "nextsong": "1",
            "playlist": "2",
        }

    def song_at(self, _place: int) -> dict:
        """The song after the one playing: what comes next."""
        return self.songs[(self.songs.index(self.playing) + 1) % len(self.songs)]

    def cover_art(self, _uri: str) -> bytes:
        return self.cover(self.playing)

    def stats(self) -> dict:
        return {}


def made_up_cover(pygame, song: dict) -> bytes:
    """A label of three colors for the album, from its name; nothing real."""
    seed = sum(map(ord, song.get("Album", "") + song.get("Artist", "")))
    palettes = [("#e8b04a", "#1f4e6b", "#f4ead2"), ("#d9593d", "#f4ead2", "#23303a")]
    paper, ink, light = palettes[seed % len(palettes)]
    side = 240
    img = pygame.Surface((side, side))
    img.fill(paper)
    pygame.draw.rect(img, ink, (0, side // 2, side, side // 2))
    pygame.draw.circle(img, light, (side // 2, side // 2), side // 4)
    for x in range(20, side, 40):
        pygame.draw.rect(img, light, (x, side - 44, 20, 8))
    out = io.BytesIO()
    pygame.image.save(img, out, "cover.png")
    return out.getvalue()


def film(theme: str, folder: Path, lang: str) -> None:
    os.environ.update(
        SDL_VIDEODRIVER="dummy",
        SDL_AUDIODRIVER="dummy",
        ROCOLA_CONFIG="/nonexistent",
        ROCOLA_THEME=theme,
        ROCOLA_DISPLAY="crt",
        ROCOLA_WINDOWED="1",
        ROCOLA_RES=f"{SIZE[0]}x{SIZE[1]}",
    )
    sys.path.insert(0, str(HERE.parent))
    import pygame

    from rocola import app as rapp
    from rocola import i18n, ui
    from rocola.skin import Skin
    from rocola.theme import Theme

    spec = importlib.util.spec_from_file_location("fake_mpd", HERE / "fake-mpd.py")
    fake = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fake)

    clock = Clock()
    rapp.time = ui.time = clock
    pygame.init()
    screen = pygame.display.set_mode(SIZE)
    jukebox = rapp.RocolaApp()
    if not jukebox.config.theme_dir.is_dir():
        sys.exit(f"theme-video: no theme {theme}")
    i18n.set_language(lang)
    jukebox.screen = screen
    jukebox.mpd = Player(fake.library("many"), clock, lambda song: made_up_cover(pygame, song))
    jukebox.theme = Theme.load(jukebox.config.theme_dir, "crt")
    jukebox.skin = Skin(jukebox.theme)
    jukebox.scenes = {
        "library": ui.LibraryScene(jukebox),
        "nowplaying": ui.NowPlayingScene(jukebox),
    }
    jukebox.set_scene("library")
    jukebox.last_input = jukebox.booted_at = clock.now

    folder.mkdir(parents=True, exist_ok=True)
    video, poster = folder / f"{theme}.mp4", folder / f"{theme}.jpg"
    quiet = ["ffmpeg", "-loglevel", "error", "-y"]
    raw = ["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{SIZE[0]}x{SIZE[1]}", "-r", str(FPS)]
    h264 = ["-c:v", "libx264", "-preset", "slow", "-crf", "21", "-pix_fmt", "yuv420p"]
    encoder = subprocess.Popen(
        [*quiet, *raw, "-i", "-", *h264, "-movflags", "+faststart", str(video)],
        stdin=subprocess.PIPE,
    )
    todo = list(SCRIPT)
    for frame in range(int(SECONDS * FPS)):
        clock.now = START + frame / FPS
        while todo and todo[0][0] <= frame / FPS:
            jukebox.last_input = clock.now
            jukebox.scene.handle(todo.pop(0)[1])
        jukebox._check_held(clock.now)  # a notice goes away when its time is up
        jukebox._poll_state()
        jukebox._check_boot(clock.now)
        jukebox._draw()
        encoder.stdin.write(pygame.image.tobytes(screen, "RGB"))
        if frame == int(POSTER_AT * FPS):
            pygame.image.save(screen, str(poster))
    encoder.stdin.close()
    if encoder.wait():
        sys.exit("theme-video: ffmpeg failed")
    start, length = LOOP
    webp = ["-vf", "fps=10,scale=400:-1:flags=lanczos", "-c:v", "libwebp_anim", "-loop", "0"]
    subprocess.run(
        [*quiet, "-ss", str(start), "-t", str(length), "-i", str(video), *webp]
        + ["-quality", "70", "-compression_level", "3", str(folder / f"{theme}.webp")],
        check=True,
    )
    print(f"theme-video: {video}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__.split("Use: ")[1].splitlines()[0])
    film(sys.argv[1], Path(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else "es")
