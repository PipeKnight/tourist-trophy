"""Cold install, warm start and damaged-cache repair in a new disposable profile."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import tempfile
import time
import zipfile

from desktop import EUROPE, LIB, RUNNER, USA, fingerprint, program_in, valid, video_mode
from probe import check_compiler
from routes import LAGUNA, PAL_DRIVE, PAL_TSUKUBA, cardless_motegi


def player_hashes(data):
    # POSIX keeps the card lock inode and writes each new owner's PID to
    # it. Exclude only those two runtime files, not unrelated *.lock files.
    skip = {"cache", "logs", "TouristTrophy.ps2.lock", "TouristTrophy-PAL.ps2.lock"}
    return {path: fingerprint(path) for item in data.iterdir() if item.name not in skip
            for path in ([item] if item.is_file() else item.rglob("*")) if path.is_file()}


def verify_preparation(slot):
    """Check both v1.00 race warm-ups and the independent CPU reload in a fresh QA slot."""
    program = program_in(slot / "game")
    if program == EUROPE:
        first = (5100, 30081093167, 5095, (*PAL_TSUKUBA, *PAL_DRIVE))
        motegi, reload_cycles, count, total = (6900, 40697980254, 6895), 5898243, 68, 76
    else:
        first = (4500, 22118473697, 4494, LAGUNA)
        motegi, reload_cycles, count, total = (6900, 33914983086, 6894), 4915201, 69, 75

    def boot(name, frames, cycles, pictures, route):
        text = (slot / name).read_text(errors="replace")
        if (f" {program} --disc " not in text or f" {video_mode(program)} " not in text or
                "--memcard" in text or "--load-state" in text or
                re.findall(r"--press (\S+)", text) != list(route) or
                f"[ee] stopped after {frames} frames, {cycles} cycles: frame limit reached" not in text or
                (pictures and f"[pace] {pictures} new pictures in {frames} refreshes" not in text)):
            raise RuntimeError(f"Unexpected {program} setup route: {slot / name}")
        return text

    start = boot("warm.log", *first)
    second = boot("motegi.log", *motegi, cardless_motegi(program))
    reload = boot("reload.log", 1, reload_cycles, 0, ())
    batches = r"\[vu-live \+[\d.]+s\] (\d+) new vector programs compiled in [^\n]+, switched in\n"
    initial = list(map(int, re.findall(batches, start)))
    added = list(map(int, re.findall(batches, second)))
    if ("compiled vector programs from" in start or sum(initial) != count or sum(added) != total - count or
            f"loaded {count} compiled vector programs from {len(initial)} files in " not in second or
            len(initial) + len(added) != len(list((slot / "vu").glob(f"????????-*{LIB}"))) or
            list(slot.glob("*.ps2")) or list((slot / "game").glob("*.ps2"))):
        raise RuntimeError(f"Unexpected VU coverage or test card in {slot}")
    check_compiler(reload, slot / "vu", False, total)
    print(f"{program}: {count} + {total-count} VU programs, {total} reloaded without a card")


def verify_session(log, program=USA):
    """Check the 600-refresh installed-player smoke run, including the output device."""
    text = log.read_text(errors="replace")
    if ("[mc] card in slot 1" not in text or not re.search(
            r"\[mc\] card use so far: [1-9]\d* page reads, 0 page writes, 0 block erases", text)):
        raise RuntimeError(f"Expected read-only card use: {log}")
    if not re.search(r"loaded [1-9]\d* compiled vector programs", text):
        raise RuntimeError(f"Expected precompiled VU libraries: {log}")
    cycles, pictures, seconds = (3538960588, 595, 11.86) if program == EUROPE else (2949134438, 594, 9.86)
    if (f" {program} --disc " not in text or f" {video_mode(program)} " not in text or
            f"[ee] stopped after 600 frames, {cycles} cycles: frame limit reached" not in text or
            f"[pace] {pictures} new pictures in 600 refreshes" not in text):
        raise RuntimeError(f"Unexpected game progress on the reference card: {log}")
    audio = re.search(r"the device got ([\d.]+) s of sound in ([\d.]+) s; the queue ran dry "
                      r"(\d+) times .*?, (\d+) samples dropped", text)
    playback = re.search(r"\[audio\] stretching: ([\d.]+) s of game sound played as ([\d.]+) s", text)
    if (not audio or abs(float(audio[1]) - seconds) > 0.02 or float(audio[2]) <= 0 or
            not playback or not seconds - 0.27 <= float(playback[1]) <= seconds + 0.02 or
            float(playback[2]) < seconds - 0.27 or
            "[audio] discarded" in text or
            int(audio[3]) or int(audio[4]) or "device stopped consuming" in text or "took no sound" in text):
        raise RuntimeError(f"Missing, interrupted or incomplete device audio: {log}")
    print(f"{pictures} pictures; {audio[1]} s queued, {playback[1]} s played as {playback[2]} s "
          f"in {audio[2]} s, no underruns or drops")


def simultaneous_bootstrap(programs, root, data, disc):
    # Force both launchers through the actual PowerShell download stage.
    # The invalid job count stops Python before either starts compilation.
    jobs = []
    for i, program in enumerate(programs):
        path = root / f"bootstrap-{i}.log"
        with path.open("wb") as stream:
            child = subprocess.Popen([program, "--disc", disc, "--data-dir", data, "--prepare",
                                      "--jobs", "0"], cwd=root, stdout=stream, stderr=subprocess.STDOUT)
        jobs.append((child, path))
    counts = []
    for child, path in jobs:
        code = child.wait(timeout=3600)
        text = path.read_text(errors="replace")
        if code != 2 or "Expected positive jobs" not in text or "Checking that every tool starts:" not in text:
            raise RuntimeError(f"Bootstrap did not reach argument validation: {path} (exit {code})")
        counts.append((text.count("checksum ok"), text.count(": already there")))
    tools = data / "cache/portable"
    if sorted(counts) != [(0, 4), (4, 0)] or (tools / ".unpack").exists() or list(tools.rglob("*.part")):
        raise RuntimeError(f"Expected one clean install and one reuse, got {counts}")
    print("Both first launches started all four tools; one download per archive", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path, help="portable EXE, AppImage or mounted Mac executable")
    parser.add_argument("archive", type=Path, help="Easy Setup ZIP, extracted AppRun or unzipped Mac executable")
    parser.add_argument("disc", type=Path)
    parser.add_argument("card", type=Path, help="USA N-1 gold or European create-route card to copy")
    parser.add_argument("--pal", action="store_true", help="use the European reference card and timings")
    parser.add_argument("work", type=Path)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--api", default="auto")
    parser.add_argument("--interrupt", action="store_true",
                        help="stop the first compilation and require recovery in the same profile")
    parser.add_argument("--concurrent", action="store_true", help="race the two Windows first-run installers")
    args = parser.parse_args()
    root = Path(tempfile.mkdtemp(prefix="TT [QA] ", dir=args.work.resolve()))
    print(root, flush=True)
    data = root / "player"
    data.mkdir()
    portable = args.program.resolve(strict=True)
    if args.archive.suffix == ".zip":
        with zipfile.ZipFile(args.archive) as z:
            if sorted(z.namelist()) != sorted((portable.name, "recomplauncher.json")):
                raise RuntimeError("Unexpected ZIP contents")
            z.extractall(root)
        installed = root / portable.name
        if fingerprint(installed) != fingerprint(portable):
            raise RuntimeError("Installed EXE differs from portable download")
    else:
        installed = args.archive.resolve(strict=True)
    card = data / ("TouristTrophy-PAL.ps2" if args.pal else "TouristTrophy.ps2")
    shutil.copyfile(args.card, card)
    keys, mod = data / "keys.ini", data / "mods/keep.txt"
    keys.write_text("cross = P, Space\nlook = soft\n")
    mod.parent.mkdir()
    mod.write_text("unrelated player data\n")
    expected = {p: fingerprint(p) for p in (keys, mod, card, args.card)}
    setup = data / "cache/setup"

    def command(exe, *options):
        return [exe, "--disc", args.disc.resolve(), "--data-dir", data, "--setup-dir", setup,
                "--jobs", str(args.jobs), "--api", args.api, *options]

    def check_player(name):
        for path, digest in expected.items():
            if fingerprint(path) != digest:
                raise RuntimeError(f"{name} changed {path}")

    def invoke(exe, name, *options, failure=None):
        log = root / f"{name}.log"
        start = time.monotonic()
        with log.open("wb") as stream:
            result = subprocess.run(command(exe, *options), cwd=root, stdout=stream, stderr=subprocess.STDOUT)
        text = log.read_text(errors="replace")
        if bool(result.returncode) != bool(failure) or (failure and failure not in text):
            raise RuntimeError(f"{name} exited {result.returncode}: {text[-1200:]}")
        check_player(name)
        print(f"{name}: {time.monotonic() - start:.1f}s; card, bindings and mod intact", flush=True)
        return text

    if args.concurrent:
        if os.name != "nt" or args.archive.suffix != ".zip":
            parser.error("--concurrent requires the Windows EXE and Easy Setup ZIP")
        simultaneous_bootstrap((installed, portable), root, data, args.disc.resolve(strict=True))
        check_player("concurrent tool installation")
    if args.interrupt:
        # Only the child created here and its own build processes. Wait for
        # Ninja's first EE unit, not an arbitrary time after starting setup.
        with (root / "interrupted.log").open("wb", buffering=0) as stream, subprocess.Popen(
                command(installed, "--prepare"), cwd=root, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, start_new_session=os.name != "nt") as child:
            for line in child.stdout:
                stream.write(line)
                if b"Building CXX object" in line and b"unit_" in line:
                    if os.name == "nt":
                        # Clang workers can exit between taskkill's enumeration
                        # and termination. Check the launcher and pipe instead
                        # of failing on an already-exited grandchild (128).
                        result = subprocess.run(["taskkill", "/T", "/F", "/PID", str(child.pid)])
                        if result.returncode not in (0, 128):
                            result.check_returncode()
                    else:
                        os.killpg(child.pid, signal.SIGKILL)
                    break
            else:
                raise RuntimeError("Did not reach compilation of the game")
            if child.wait(timeout=60) == 0:
                raise RuntimeError("Expected an interrupted process")
            stream.write(child.communicate(timeout=60)[0])
        if list(setup.glob("*/ready.json")):
            raise RuntimeError("Interrupted preparation published a ready marker")
        check_player("interruption")
        invoke(portable, "interrupted-direct", "--direct", "--frames", "60", failure="run --prepare to repair")
    invoke(installed, "resumed" if args.interrupt else "cold", "--prepare")
    receipts = list(setup.glob("*/ready.json"))
    if len(receipts) != 1 or not valid(receipts[0].parent):
        raise RuntimeError("Expected one verified installation")
    receipt = receipts[0]
    slot = receipt.parent
    program = EUROPE if args.pal else USA
    if program_in(slot / "game") != program:
        raise RuntimeError("The installed edition does not match the requested test")
    verify_preparation(slot)
    before = receipt.stat().st_mtime_ns
    for exe, name, options in [(portable, "warm", ("--prepare",)),
                               (installed, "direct", ("--direct", "--frames", "600", "--controls",
                                                      "racing-triggers", "--size", "1280x720", "--quick-start"))]:
        if "Reusing verified EE build" not in invoke(exe, name, *options) or receipt.stat().st_mtime_ns != before:
            raise RuntimeError(f"{name} did not reuse the prepared installation")
    # Simulate three independent losses together. The case is confined to
    # the freshly created QA folder; never accept an existing profile here.
    inventory = json.loads(receipt.read_text())
    libs = sorted(p for p in (slot / "vu").glob(f"*{LIB}") if "vu/" + p.name in inventory)
    libs[0].rename(root / "removed-vu")
    unit = next((slot / "game/generated").glob("unit_*.cpp"))
    with unit.open("r+b") as f:
        f.write(b"bad")
    (slot / "build" / RUNNER).rename(root / "removed-runner")
    invoke(portable, "refuse", "--direct", "--frames", "60", failure="run --prepare to repair")
    if receipt.exists():
        raise RuntimeError("A failed direct launch retained a ready marker")
    invoke(portable, "repair", "--prepare")
    if not valid(slot) or fingerprint(unit) != inventory[unit.relative_to(slot).as_posix()]:
        raise RuntimeError("Repair did not restore the manifest")
    verify_preparation(slot)
    invoke(portable, "relaunch", "--direct", "--frames", "600", "--controls", "classic")
    logs = sorted((data / "logs").glob("*.log"))
    if len(logs) != 2:
        raise RuntimeError(f"Expected two session logs, found {len(logs)}")
    first = logs[0].read_text(errors="replace")
    if "PS2_PREWARM_STANDARD=0" not in first or "[gpu] prepared 2x programs" in first:
        raise RuntimeError("The installed player ignored --quick-start")
    for log in logs:
        verify_session(log, program)


if __name__ == "__main__":
    main()
