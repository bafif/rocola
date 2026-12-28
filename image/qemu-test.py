#!/usr/bin/env python3
"""qemu-test.py — tries the image in a simulated PC (QEMU), with nobody at the keyboard.

    image/qemu-test.py live      boots the image up to the jukebox (--key safe: in safe mode)
    image/qemu-test.py install   installs it on an empty disk and boots that disk on its own

Both take --firmware bios|uefi.

The jukebox counts as open when its screen answers the keys: Menu has to change a good part of the
picture, and Back has to bring the previous one back. That leaves out a black screen, a frozen logo
and a text console, and lets lamps and notices move. Every step leaves its picture in --out
(out/qemu), to look at it: a test cannot tell whether it is pretty.

The installer runs through rocola-selftest (docs/12), with the kernel handed over by QEMU so that
its arguments do not have to be typed in GRUB; booting the disk afterwards does go through GRUB.

When something fails, the log itself carries what is needed to look into it from afar: why the PC
stopped, its last picture as text (paste it into `base64 -d > picture.png`) and what the console
says when the image boots showing its messages.

Needs QEMU, OVMF for UEFI, and Python 3.9 or later. Uses KVM if it is there; without it, everything
takes several times longer. With --fallback, what fails with KVM is tried again with KVM and this
machine's own processor, and then without KVM: KVM inside a rented machine can fail for reasons
that are not the image's. Exit code: 0 if it went well, 1 if not.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SECTOR = 2048
OVMF = [  # code, variables: each distribution keeps them in a place of its own
    ("/usr/share/OVMF/OVMF_CODE_4M.fd", "/usr/share/OVMF/OVMF_VARS_4M.fd"),
    ("/usr/share/OVMF/OVMF_CODE.fd", "/usr/share/OVMF/OVMF_VARS.fd"),
    ("/usr/share/edk2/x64/OVMF_CODE.4m.fd", "/usr/share/edk2/x64/OVMF_VARS.4m.fd"),
    ("/usr/share/edk2/ovmf/OVMF_CODE.fd", "/usr/share/edk2/ovmf/OVMF_VARS.fd"),
]


class Failed(Exception):
    pass


WAYS = {  # how QEMU runs the processor
    "KVM": ["-accel", "kvm"],
    "KVM and this processor": ["-accel", "kvm", "-cpu", "host"],
    "no KVM": ["-accel", "tcg"],
}


def has_kvm() -> bool:
    return os.access("/dev/kvm", os.R_OK | os.W_OK)


def say(text: str) -> None:
    print(f"[qemu-test] {text}", flush=True)


# --- the image: enough of ISO 9660 to take a file out of it ---------------------------------------


def iso_entries(iso, place: int, size: int):
    iso.seek(place * SECTOR)
    data = iso.read(size)
    at = 0
    while at < len(data):
        length = data[at]
        if not length:  # records do not cross sectors
            at = (at // SECTOR + 1) * SECTOR
            continue
        where, much = (struct.unpack_from("<I", data, at + n)[0] for n in (2, 10))
        name = data[at + 33 : at + 33 + data[at + 32]].decode("ascii", "replace").split(";")[0]
        yield name.rstrip(".").lower(), where, much
        at += length


def take_out(image: Path, inside: str, to: Path) -> Path:
    with image.open("rb") as iso:
        iso.seek(16 * SECTOR)
        head = iso.read(SECTOR)
        if head[1:6] != b"CD001":
            raise Failed(f"{image} is not an ISO 9660 image")
        where, size = struct.unpack_from("<I", head, 158)[0], struct.unpack_from("<I", head, 166)[0]
        for part in inside.split("/"):
            found = {name: (w, s) for name, w, s in iso_entries(iso, where, size)}
            if part not in found:
                raise Failed(f"{inside} is not in {image}")
            where, size = found[part]
        iso.seek(where * SECTOR)
        with to.open("wb") as out:
            while size:
                piece = iso.read(min(size, 1 << 20))
                out.write(piece)
                size -= len(piece)
    return to


# --- the simulated PC ----------------------------------------------------------------------------


class Machine:
    def __init__(self, work: Path, out: Path, firmware: str, way: str, extra: list[str]):
        self.out = out
        self.socket = work / "qmp"
        self.serial = work / "serial.log"
        self.serial.write_text("")
        self.socket.unlink(missing_ok=True)
        args = ["qemu-system-x86_64", "-m", "2048", "-smp", "2", "-display", "none", "-no-reboot"]
        args += WAYS[way]
        args += ["-qmp", f"unix:{self.socket},server=on,wait=off", "-serial", f"file:{self.serial}"]
        args += ["-nic", "user,model=e1000,restrict=on"]  # a network card, and no way out
        if firmware == "uefi":
            code, variables = next(((c, v) for c, v in OVMF if Path(c).exists()), (None, None))
            if not code:
                raise Failed("no OVMF firmware found (package ovmf or edk2-ovmf)")
            shutil.copyfile(variables, work / "vars.fd")
            args += ["-drive", f"if=pflash,format=raw,readonly=on,file={code}"]
            args += ["-drive", f"if=pflash,format=raw,file={work / 'vars.fd'}"]
        self.process = subprocess.Popen([*args, *extra])
        self.talk = None
        self.reason = ""

    def __enter__(self) -> Machine:
        for _ in range(100):
            if self.process.poll() is not None:
                raise Failed("QEMU did not start")
            try:
                link = socket.socket(socket.AF_UNIX)
                link.connect(str(self.socket))
                break
            except OSError:
                time.sleep(0.1)
        else:
            raise Failed("QEMU does not answer")
        link.settimeout(30)
        self.talk = link.makefile("rw")
        self.talk.readline()
        self.ask("qmp_capabilities")
        return self

    def __exit__(self, *_) -> None:
        if self.process.poll() is None:
            self.process.send_signal(signal.SIGTERM)
            try:
                self.process.wait(10)
            except subprocess.TimeoutExpired:
                self.process.kill()

    def ask(self, what: str, **given):
        try:
            self.talk.write(json.dumps({"execute": what, "arguments": given}) + "\n")
            self.talk.flush()
            while line := self.talk.readline():
                said = json.loads(line)
                if "error" in said:
                    raise Failed(f"{what}: {said['error']}")
                if "return" in said:
                    return said["return"]
                self.note(said)
        except (BrokenPipeError, ConnectionResetError):
            pass
        raise Failed(self.why_off())

    def note(self, said: dict) -> None:
        if said.get("event") == "SHUTDOWN":
            self.reason = said["data"].get("reason", "")

    def why_off(self) -> str:
        """The PC is gone: a restart ends QEMU too (-no-reboot), and it is not the same thing."""
        try:
            for line in self.talk:
                self.note(json.loads(line))
        except (OSError, ValueError):
            pass
        what = "restarted" if "reset" in self.reason else "turned itself off"
        return f"the PC {what} ({self.reason or 'QEMU ended'})"

    def press(self, *keys: str) -> None:
        for key in keys:
            self.ask("send-key", keys=[{"type": "qcode", "data": key}])
            time.sleep(0.3)

    def picture(self, name: str) -> bytes:
        """The pixels on the screen; the picture is also left in --out."""
        self.ask("screendump", filename=str(self.out / f"{name}.png"), format="png")
        raw = self.serial.with_name("screen.ppm")
        self.ask("screendump", filename=str(raw))
        return raw.read_bytes()

    def off(self) -> bool:
        return self.process.poll() is not None


def changed(one: bytes, other: bytes) -> float:
    """How much of the picture is different, from 0 to 1."""
    if len(one) != len(other):
        return 1.0
    a, b = one[64::97], other[64::97]  # a sample is enough, and 97 falls on every color
    return sum(abs(x - y) > 24 for x, y in zip(a, b)) / len(a)


def wait_open(pc: Machine, name: str, timeout: float) -> None:
    """Until the jukebox is on screen and answers the keys."""
    start = time.monotonic()
    while time.monotonic() - start < timeout:
        time.sleep(3)
        if pc.off():
            raise Failed(pc.why_off())
        before = pc.picture(name)
        if before.count(0) > len(before) * 0.8:
            continue  # black, or the boot menu: a key there would stop its countdown
        pc.press("f10")  # the menu, from any screen
        time.sleep(2)
        menu = pc.picture(f"{name}-menu")
        pc.press("esc")
        time.sleep(2)
        after = pc.picture(name)
        if changed(before, menu) > 0.2 and changed(before, after) < changed(before, menu) / 2:
            say(f"open and answering after about {time.monotonic() - start:.0f} s")
            return
    disks = pc.ask("query-blockstats")
    read = max((disk["stats"]["rd_bytes"] for disk in disks), default=0) >> 20
    raise Failed(
        f"the jukebox did not open in {timeout:.0f} s, with {read} MB read (look at {name}.png)"
    )


# --- what gets tried -----------------------------------------------------------------------------


def stick(image: Path) -> list[str]:
    """The image as a read-only USB stick, on a USB 2 port: UEFI puts USB 3 out of reach of a
    32-bit kernel (docs/12)."""
    return [
        *("-drive", f"if=none,id=stick,format=raw,readonly=on,file={image}"),
        *("-device", "usb-ehci,id=usb"),
        *("-device", "usb-storage,bus=usb.0,drive=stick,bootindex=0"),
    ]


def console(args, work: Path) -> None:
    """Boots the image with its messages on the serial port and says the last ones."""
    kernel = take_out(args.image, "live/vmlinuz", work / "vmlinuz")
    initrd = take_out(args.image, "live/initrd.img", work / "initrd.img")
    line = "boot=live components modprobe.blacklist=amdgpu rocola.noui ignore_loglevel"
    line += " earlyprintk=serial,ttyS0,115200 console=tty0 console=ttyS0,115200"
    boot = ["-cdrom", str(args.image), "-kernel", str(kernel), "-initrd", str(initrd)]
    with Machine(work, args.out, "bios", args.way, [*boot, "-append", line]) as pc:
        end = time.monotonic() + (150 if args.way == "no KVM" else 60)
        while not pc.off() and time.monotonic() < end:
            time.sleep(1)
        ending = pc.why_off() if pc.off() else "the PC was still on"
        said = pc.serial.read_text(errors="replace")
    (args.out / "console.log").write_text(said)
    say(f"console, booting without the menu ({ending}):")
    for text in [line for line in said.splitlines() if line.strip()][-60:]:
        print("  | " + "".join(c for c in text if c.isprintable())[:200])


def explain(args, work: Path, since: float) -> None:
    """What there is to know about a failure, in the log."""
    pictures = [p for p in args.out.glob("*.png") if p.stat().st_mtime >= since]
    if pictures:
        last = max(pictures, key=lambda p: p.stat().st_mtime)
        say(f"last picture, {last.name}, in base64:")
        text = base64.b64encode(last.read_bytes()).decode()
        for at in range(0, len(text), 8000):
            print(text[at : at + 8000])
    log = args.out / "install.log"
    if log.exists() and log.stat().st_mtime >= since:
        say("the end of install.log:")
        for text in log.read_text(errors="replace").splitlines()[-40:]:
            print("  | " + "".join(c for c in text if c.isprintable())[:200])
    try:
        console(args, work)
    except Failed as problem:
        say(f"no console either: {problem}")


def live(args, work: Path) -> None:
    say(f"booting the image ({args.firmware}{', safe mode' if args.key == 'safe' else ''})")
    with Machine(work, args.out, args.firmware, args.way, stick(args.image)) as pc:
        if args.key == "safe":
            time.sleep(4)
            pc.press("down", "down", "ret")  # third entry: «If the screen stays black»
        wait_open(pc, f"live-{args.firmware}{'-safe' if args.key == 'safe' else ''}", args.timeout)


def install(args, work: Path) -> None:
    disk = args.keep or work / "disk.img"
    if disk.exists():
        raise Failed(f"{disk} already exists: the test only installs on a disk it makes")
    with disk.open("wb") as empty:
        empty.truncate(16 << 30)  # takes up only what gets written
    drive = ["-drive", f"if=none,id=disk,format=raw,cache=unsafe,file={disk}"]
    drive += ["-device", "ahci,id=sata", "-device", "ide-hd,bus=sata.0,drive=disk"]
    kernel = take_out(args.image, "live/vmlinuz", work / "vmlinuz")
    initrd = take_out(args.image, "live/initrd.img", work / "initrd.img")
    # The image goes in as a CD, so the empty disk is the only /dev/sdX.
    line = "boot=live components nomodeset console=tty0 console=ttyS0 rocola.noui"
    line += " rocola.selftest rocola.selftest.target=/dev/sda"
    boot = ["-cdrom", str(args.image), "-kernel", str(kernel), "-initrd", str(initrd)]
    say("installing on an empty 16 GB disk")
    with Machine(work, args.out, "bios", args.way, [*drive, *boot, "-append", line]) as pc:
        end = time.monotonic() + args.timeout * 2
        while not pc.off() and time.monotonic() < end:
            time.sleep(2)
        said = pc.serial.read_text(errors="replace")
        (args.out / "install.log").write_text(said)
    if "SELFTEST_RESULT: OK" not in said:
        raise Failed(f"the installer did not finish well (look at {args.out / 'install.log'})")
    say(f"installed; booting that disk on its own ({args.firmware})")
    with Machine(work, args.out, args.firmware, args.way, drive) as pc:
        wait_open(pc, f"installed-{args.firmware}", args.timeout)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("what", choices=["live", "install"])
    parser.add_argument("--image", type=Path, default=REPO / "out/rocola-i386.img")
    parser.add_argument("--out", type=Path, default=REPO / "out/qemu", help="pictures and logs")
    parser.add_argument("--firmware", choices=["bios", "uefi"], default="bios")
    parser.add_argument("--key", choices=["safe"], help="live: the safe mode of the menu")
    parser.add_argument("--keep", type=Path, metavar="DISK", help="install: leave the disk here")
    parser.add_argument(
        "--timeout",
        type=float,
        default=180,
        help="seconds for each boot; three times as much without KVM",
    )
    parser.add_argument(
        "--fallback", action="store_true", help="what fails with KVM is tried again without it"
    )
    args = parser.parse_args()
    args.image, args.out = args.image.resolve(), args.out.resolve()
    if not args.image.is_file():
        parser.error(f"{args.image} does not exist (make image)")
    args.out.mkdir(parents=True, exist_ok=True)
    ways = ["no KVM"] if not has_kvm() else list(WAYS) if args.fallback else ["KVM"]
    wait = args.timeout
    for args.way in ways:
        args.timeout = wait * 3 if args.way == "no KVM" else wait
        since = time.time()
        with tempfile.TemporaryDirectory(prefix="work-", dir=args.out) as work:
            try:
                {"live": live, "install": install}[args.what](args, Path(work))
            except Failed as problem:
                say(f"FAILED ({args.way}): {problem}")
                explain(args, Path(work), since)
                continue
        if args.way != ways[0]:
            say(f"it failed with {ways[0]} and went well with {args.way}: the reason is above")
        say(f"OK. Pictures in {args.out}")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
