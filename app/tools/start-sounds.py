#!/usr/bin/env python3
"""start-sounds.py — the sound each theme makes when the jukebox turns on, made from nothing.

Every note is worked out here, so there is no recording and nobody to credit: a vibraphone for
Ámbar, a celesta for Cromo, an electric piano for Neón and a soft chip arpeggio for Display.
Writes assets/themes/<theme>/start.ogg (needs ffmpeg).

Use: cd app && uv run python tools/start-sounds.py [theme…]
"""

from __future__ import annotations

import math
import struct
import subprocess
import sys
from pathlib import Path

RATE = 44100
THEMES = Path(__file__).resolve().parent.parent / "assets/themes"
PEAK = 0.42  # about -7.5 dB: it greets, it does not startle

TAU = 2 * math.pi


def hz(note: str) -> float:
    """ "A4" -> 440.0"""
    name, octave = note[:-1], int(note[-1])
    step = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[name[0]]
    step += {"b": -1, "#": 1}.get(name[1:], 0)
    return 440.0 * 2 ** ((step - 9) / 12 + octave - 4)


class Take:
    def __init__(self, seconds: float) -> None:
        self.n = int(seconds * RATE)
        self.left = [0.0] * self.n
        self.right = [0.0] * self.n

    def note(self, start, freq, voice, gain=1.0, pan=0.0) -> None:
        """Add a note: `voice(t, freq)` gives its samples; `pan` goes from -1 to 1."""
        first = int(start * RATE)
        left, right = gain * math.cos((pan + 1) * TAU / 8), gain * math.sin((pan + 1) * TAU / 8)
        for i in range(first, self.n):
            value = voice((i - first) / RATE, freq)
            self.left[i] += value * left
            self.right[i] += value * right

    def room(self, wet: float) -> None:
        """A small warm room: four combs and two all-passes, a little different on each side."""
        for channel, spread in ((self.left, 0), (self.right, 23)):
            wetted = [0.0] * self.n
            for delay, keep in ((1557, 0.80), (1617, 0.79), (1491, 0.81), (1422, 0.82)):
                size = delay + spread
                line, low, at = [0.0] * size, 0.0, 0
                for i in range(self.n):
                    out = line[at]
                    low = out * 0.62 + low * 0.38  # the walls take the highs first
                    line[at] = channel[i] + low * keep
                    wetted[i] += out * 0.25
                    at = at + 1 if at + 1 < size else 0
            for delay in (225 + spread, 556 + spread):
                line, at = [0.0] * delay, 0
                for i in range(self.n):
                    old = line[at]
                    line[at] = wetted[i] + old * 0.5
                    wetted[i] = old - wetted[i] * 0.5
                    at = at + 1 if at + 1 < delay else 0
            for i in range(self.n):
                channel[i] += wetted[i] * wet

    def pcm(self) -> bytes:
        top = max(max(map(abs, self.left)), max(map(abs, self.right))) or 1.0
        gain, fade = PEAK / top, int(0.6 * RATE)
        out = bytearray()
        for i in range(self.n):
            end = min(1.0, (self.n - i) / fade)
            level = gain * end * end * 32767
            out += struct.pack("<hh", int(self.left[i] * level), int(self.right[i] * level))
        return bytes(out)


def soft(t: float, attack: float) -> float:
    return 1.0 if t >= attack else 0.5 - 0.5 * math.cos(math.pi * t / attack)


def vibraphone(t, f):
    tremolo = 1 - 0.22 * (0.5 + 0.5 * math.sin(TAU * 5.2 * t))
    body = math.sin(TAU * f * t) * math.exp(-1.5 * t)
    ring = 0.16 * math.sin(TAU * f * 4 * t) * math.exp(-4.5 * t)
    mallet = 0.05 * math.sin(TAU * f * 9.2 * t) * math.exp(-28 * t)
    return soft(t, 0.006) * tremolo * (body + ring + mallet)


def celesta(t, f):
    body = math.sin(TAU * f * t) * math.exp(-2.6 * t)
    over = 0.28 * math.sin(TAU * f * 2 * t) * math.exp(-3.8 * t)
    glint = 0.09 * math.sin(TAU * f * 4.03 * t) * math.exp(-9 * t)
    return soft(t, 0.004) * (body + over + glint)


def voices(t, f):
    """A choir far away, singing "ooh"."""
    drift = 1 + 0.0025 * math.sin(TAU * 4.6 * t)
    swell = soft(t, 0.9) * math.exp(-0.75 * max(0.0, t - 1.1))
    tone = math.sin(TAU * f * drift * t) + 0.35 * math.sin(TAU * f * 1.003 * t)
    return swell * (tone + 0.18 * math.sin(TAU * 2 * f * t))


def electric_piano(t, f):
    """Two-operator FM, the electric piano of the eighties: bright at first, round after."""
    index = 1.1 * math.exp(-3.4 * t) + 0.12
    tine = 0.10 * math.sin(TAU * f * 14 * t) * math.exp(-16 * t)
    body = math.sin(TAU * f * t + index * math.sin(TAU * f * t))
    twin = math.sin(TAU * f * 1.0035 * t + index * math.sin(TAU * f * t))
    return soft(t, 0.008) * math.exp(-1.15 * t) * (0.6 * body + 0.4 * twin + tine)


def glow(t, f):
    swell = soft(t, 1.0) * math.exp(-0.9 * max(0.0, t - 1.2))
    return swell * sum(math.sin(TAU * f * d * t) for d in (0.997, 1.0, 1.004)) / 3


def chip(t, f):
    """A square wave with its corners rounded: three odd harmonics and no more."""
    wave = sum(math.sin(TAU * f * k * t) / k**1.5 for k in (1, 3, 5))
    return soft(t, 0.004) * math.exp(-6.5 * t) * wave


def ambar() -> Take:
    take = Take(4.2)
    for i, name in enumerate(("F3", "C4", "E4", "A4", "C5")):
        take.note(0.05 + i * 0.13, hz(name), vibraphone, 0.95 - i * 0.07, (i - 2) * 0.22)
    take.note(0.95, hz("G5"), vibraphone, 0.34, 0.3)
    take.note(0.05, hz("F2"), glow, 0.30)
    take.room(0.30)
    return take


def cromo() -> Take:
    take = Take(4.0)
    for i, name in enumerate(("C5", "E5", "G5", "A5", "C6", "E6")):
        take.note(0.04 + i * 0.085, hz(name), celesta, 0.62 - i * 0.05, (i - 2.5) * 0.2)
    for name, pan in (("C4", -0.5), ("E4", -0.15), ("G4", 0.15), ("A4", 0.5)):
        take.note(0.30, hz(name), voices, 0.20, pan)
    take.room(0.34)
    return take


def neon() -> Take:
    take = Take(4.4)
    for i, name in enumerate(("Eb3", "Bb3", "D4", "F4", "G4")):
        take.note(0.05 + i * 0.045, hz(name), electric_piano, 0.62 - i * 0.05, (i - 2) * 0.24)
    take.note(0.85, hz("Bb4"), electric_piano, 0.26, 0.35)
    take.note(1.10, hz("D5"), electric_piano, 0.22, -0.35)
    for name, pan in (("Eb2", 0.0), ("G3", -0.4), ("Bb3", 0.4)):
        take.note(0.0, hz(name), glow, 0.17, pan)
    take.room(0.36)
    return take


def display() -> Take:
    take = Take(2.8)
    for i, name in enumerate(("C4", "G4", "C5", "E5", "G5", "C6")):
        for echo, gain in ((0, 0.6), (1, 0.22), (2, 0.09)):
            at = 0.03 + i * 0.075 + echo * 0.21
            take.note(at, hz(name), chip, gain * (1 - i * 0.07), (i - 2.5) * 0.18 * (1 - echo))
    take.note(0.48, hz("C4"), glow, 0.16)
    take.room(0.16)
    return take


def main(argv: list[str]) -> int:
    for name in argv or ("ambar", "cromo", "neon", "display"):
        target = THEMES / name / "start.ogg"
        raw = ["-f", "s16le", "-ar", str(RATE), "-ac", "2", "-i", "-"]
        out = ["-map_metadata", "-1", "-fflags", "+bitexact", "-c:a", "libvorbis", "-q:a", "5"]
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", *raw, *out, str(target)],
            input=globals()[name]().pcm(),
            check=True,
        )
        print(target)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
