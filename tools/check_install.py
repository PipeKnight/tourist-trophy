"""Cold install, warm start and damaged-cache repair in a new disposable profile."""
import argparse
import hashlib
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
from probe import check_compiler, check_load, compiled_batches
from retail_clocks import Observations, check_cycles
from routes import LAGUNA, PAL_DRIVE, PAL_TSUKUBA, cardless_motegi


def player_hashes(data):
    # POSIX keeps the card lock inode and writes each new owner's PID to
    # it. Exclude only those two runtime files, not unrelated *.lock files.
    skip = {"cache", "logs", "TouristTrophy.ps2.lock", "TouristTrophy-PAL.ps2.lock"}
    return {path: fingerprint(path) for item in data.iterdir() if item.name not in skip
            for path in ([item] if item.is_file() else item.rglob("*")) if path.is_file()}


def check_route(text, program, frames, pictures, route):
    """Only one cardless boot can supply the timing and coverage for a route."""
    starts = re.findall(r"^\[run\] started with: (.*)$", text, re.M)
    args = starts[0].split() if len(starts) == 1 else []
    reports = re.findall(r"^\[pace\] (\d+ new pictures in \d+ refreshes)\b", text, re.M)
    if (args[1:3] != [program, "--disc"] or args.count("--disc") != 1 or
            [a for a in args if a in ("--ntsc", "--pal")] != [video_mode(program)] or
            args.count("--frames") != 1 or args[-1] == "--frames" or
            args[args.index("--frames")+1] != str(frames) or
            "--memcard" in args or "--load-state" in args or "[mc] card in slot" in text or
            args.count("--press") != len(route) or
            [v for k,v in zip(args,args[1:]) if k == "--press"] != list(route) or
            (pictures and (reports != [f"{pictures} new pictures in {frames} refreshes"] or
                           text.count("new pictures in") != 1))):
        raise RuntimeError(f"Unexpected {program} setup route at {frames} frames")
    return args


def setup_attempt(text, args, reload):
    """Match the temporary directory and VU worker across all three boots."""
    settings = re.findall(r"^\[env\] PS2_ variables set: (.+)$", text, re.M)
    workers = re.findall(r"^\[vu-live [^\]\r\n]+\] compiling vector programs .+, into (.+)$", text, re.M)
    if len(settings) != 1 or len(workers) != 1 or args.count("--no-record") != 1:
        raise RuntimeError("Missing or repeated setup environment, worker or recording flag")
    flags = settings[0].split()
    required = {"PS2_EE_LIVE": "0", "PS2_VU_LIVE_DRAIN": "1", "PS2_VU_LIVE": "vu"}
    if reload:
        required["PS2_GS"] = "cpu"
    for key, value in required.items():
        if [f for f in flags if f.startswith(key + "=")] != [key + "=" + value]:
            raise RuntimeError(f"Expected {key}={value} during setup")
    for flag in ("--game-dir", "--quick-dir"):
        if args.count(flag) != 1 or args[-1] == flag or args[args.index(flag)+1].startswith("--"):
            raise RuntimeError(f"Expected one setup {flag}")
    stage = args[args.index("--game-dir")+1]
    if stage != args[args.index("--quick-dir")+1]:
        raise RuntimeError("Different temporary game and Quick directories")
    return stage, Path(workers[0])


def verify_preparation(slot, *, observations=None):
    """Check both v1.00 race warm-ups and the independent CPU reload in a fresh QA slot."""
    program = program_in(slot / "game")
    if program == EUROPE:
        first = (5100, 5095, (*PAL_TSUKUBA, *PAL_DRIVE))
        motegi, count, total = (6900, 6895), 68, 76
    else:
        first = (4500, 4494, LAGUNA)
        motegi, count, total = (6900, 6894), 69, 75

    attempts = set()

    def boot(name, frames, pictures, route):
        text = (slot / name).read_text(encoding="utf-8", errors="replace")
        args = check_route(text, program, frames, pictures, route)
        attempts.add(setup_attempt(text, args, name == "reload.log"))
        check_cycles(text, program, name, frames, observations=observations)
        return text

    start = boot("warm.log", *first)
    second = boot("motegi.log", *motegi, cardless_motegi(program))
    reload = boot("reload.log", 1, 0, ())
    if len(attempts) != 1 or next(iter(attempts))[1] != slot / "vu":
        raise RuntimeError(f"Different setup attempts or VU caches: {slot}")
    initial = [int(n) for _, n in compiled_batches(start)]
    added = [int(n) for _, n in compiled_batches(second)]
    check_load(start, slot / "vu", 0)
    check_load(second, slot / "vu", len(initial), count)
    if (sum(initial) != count or sum(added) != total - count or
            start.count("new vector programs compiled") != len(initial) or
            second.count("new vector programs compiled") != len(added) or
            len(initial) + len(added) != len(list((slot / "vu").glob(f"????????-*{LIB}"))) or
            list(slot.glob("*.ps2")) or list((slot / "game").glob("*.ps2"))):
        raise RuntimeError(f"Unexpected VU coverage or test card in {slot}")
    check_compiler(reload, slot / "vu", False, total)
    verify_libraries(slot)
    print(f"{program}: {count} + {total-count} VU programs, {total} reloaded without a card")


def preserve_preparation(slot, destination, observations, launchers):
    """Keep the original logs and receipt before repair replaces them."""
    from ps2nr_sdk import GAME, REV, SOUND_SOURCES

    source, = slot.parent.glob("src-*/.tt-backend")
    revision = source.read_text(encoding="ascii")
    if (source.parent.name != "src-" + revision[:12] or
            not re.fullmatch(r"[a-f0-9]{64}-(win32|darwin|linux)", revision) or
            (source.parent / "PIPEKNIGHT").read_text().splitlines() != [GAME, REV] or
            any(fingerprint(source.parent / name) != expected for name, expected in SOUND_SOURCES.items())):
        raise RuntimeError("Expected the pinned ps2nr SDK with the v13 sound patch")
    rows = observations.rows[-3:]
    if [r["route"] for r in rows] != ["warm.log", "motegi.log", "reload.log"]:
        raise RuntimeError("Incomplete preparation observations")
    payloads = {"ready.json": (slot / "ready.json").read_bytes()}
    for row in rows:
        name = row["route"]
        payloads[name] = (slot / name).read_bytes()
        text = payloads[name].decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
        if hashlib.sha256(text.encode("utf-8")).hexdigest() != row["log_sha256"]:
            raise RuntimeError(f"Preparation log changed after observation: {name}")
    proof = dict(slot=slot.name, sdk=REV, revision=revision, observations=rows,
                 launchers=[fingerprint(p) for p in launchers],
                 files={k: hashlib.sha256(v).hexdigest() for k,v in payloads.items()})
    destination.mkdir()
    for name, data in payloads.items():
        target = destination / name
        target.write_bytes(data)
        if fingerprint(target) != proof["files"][name]:
            raise RuntimeError(f"Could not preserve {name}")
    (destination / "evidence.json").write_text(json.dumps(proof, indent=2), encoding="utf-8")
    print(f"Preserved setup observations in {destination}", flush=True)


def check_launch_cache(log, slot, program, count, *, isolated=True):
    """Verify the active libraries before another setup or launch can replace them."""
    text = log.read_text(encoding="utf-8", errors="replace")
    commands = re.findall(r"^\[run\] started with: (.+)$", text, re.M)
    if len(commands) != 1:
        raise RuntimeError(f"Expected one guest launch: {log}")
    args = commands[0].split()
    pal = program == EUROPE
    quick = ("quick-ps2nr-v13-" + program) if isolated else (program if pal else "player")
    for flag, value in (("--memcard", "TouristTrophy-PAL.ps2" if pal else "TouristTrophy.ps2"),
                        ("--quick-dir", quick), ("--game-dir", "player")):
        if args.count(flag) != 1 or args[-1] == flag or args[args.index(flag) + 1] != value:
            raise RuntimeError(f"Expected {flag} {value}: {log}")
    loaded = re.findall(r"^\[vu-live [^]]+\] loaded \d+ compiled vector programs from \d+ files in (.+)$",
                        text, re.M)
    if len(loaded) != 1 or Path(loaded[0]) != slot / "vu":
        raise RuntimeError(f"Unexpected vector cache: {log}")
    check_compiler(text, slot / "vu", False, count)
    verify_libraries(slot)
    return text


def verify_libraries(slot):
    try:
        receipt = json.loads((slot / "ready.json").read_bytes())
        actual = {"vu/" + p.name: fingerprint(p) for p in (slot / "vu").glob(f"????????-*{LIB}")}
    except (OSError, ValueError) as err:
        raise RuntimeError(f"Cannot verify vector cache against receipt: {slot}") from err
    if not isinstance(receipt, dict) or actual != {k: v for k, v in receipt.items() if k.startswith("vu/")}:
        raise RuntimeError(f"Vector cache differs from receipt: {slot}")


def verify_session(log, program=USA, *, legacy=False, observations=None):
    """Check the 600-refresh installed-player smoke run, including the output device."""
    text = log.read_text(encoding="utf-8", errors="replace")
    card = "TouristTrophy-PAL.ps2" if program == EUROPE else "TouristTrophy.ps2"
    expected = log.resolve().parent.parent / card
    mounts = re.findall(r"^\[mc\] card in slot 1: (.*)$", text, re.M)
    if len(mounts) != 1 or Path(mounts[0]) != expected:
        raise RuntimeError(f"Expected exactly one mounted card at {expected}: {log}")
    usage = re.findall(r"^\[mc\] card use so far: (.*)$", text, re.M)
    if (len(usage) != 1 or not re.fullmatch(r"[1-9]\d* page reads, 0 page writes, 0 block erases", usage[0])
            or "[mc] card file written:" in text):
        raise RuntimeError(f"Expected read-only card use: {log}")
    if not re.search(r"loaded [1-9]\d* compiled vector programs", text):
        raise RuntimeError(f"Expected precompiled VU libraries: {log}")
    old_cycles, pictures, seconds = (3538960588, 595, 11.86) if program == EUROPE else (2949134438, 594, 9.86)
    check_cycles(text, program, "card", 600, legacy_cycles=old_cycles if legacy else None,
                 observations=observations)
    starts = re.findall(r"^\[run\] started with: (.*)$", text, re.M)
    args = starts[0].split() if len(starts) == 1 else []
    reports = re.findall(r"^\[pace\] (\d+ new pictures in \d+ refreshes)\b", text, re.M)
    if (args[1:3] != [program, "--disc"] or args.count("--disc") != 1 or "--load-state" in args or
            [a for a in args if a in ("--ntsc", "--pal")] != [video_mode(program)] or
            args.count("--frames") != 1 or args[-1] == "--frames" or args[args.index("--frames")+1] != "600" or
            args.count("--no-record") != 1 or "--press" in args or
            args.count("--memcard") != 1 or args[-1] == "--memcard" or args[args.index("--memcard")+1] != card or
            reports != [f"{pictures} new pictures in 600 refreshes"]):
        raise RuntimeError(f"Unexpected game progress on the reference card: {log}")
    audio = re.search(r"^\[audio\] the device got (\d+\.\d+) s of sound in (\d+\.\d+) s; the queue ran dry "
                      r"0 times \(about 0\.00 s of silence in between\), 0 samples dropped$", text, re.M)
    playback = re.search(r"^\[audio\] stretching: (\d+\.\d+) s of game sound played as (\d+\.\d+) s(?:, |$)", text, re.M)
    if (text.count("[audio] the device got ") != 1 or text.count("[audio] stretching:") != 1 or
            not audio or abs(float(audio[1]) - seconds) > 0.02 or float(audio[2]) <= 0 or
            not playback or not seconds - 0.27 <= float(playback[1]) <= seconds + 0.02 or
            float(playback[2]) < seconds - 0.27 or
            "[audio] discarded" in text or
            "device stopped consuming" in text or "took no sound" in text):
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
    parser.add_argument("--observe-clocks", action="store_true",
                        help="report v13 stop counts during installation and repair; always exit nonzero")
    args = parser.parse_args()
    observations = Observations() if args.observe_clocks else None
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
        previous = set((data / "logs").glob("*.log"))
        start = time.monotonic()
        with log.open("wb") as stream:
            result = subprocess.run(command(exe, *options), cwd=root, stdout=stream, stderr=subprocess.STDOUT)
        text = log.read_text(errors="replace")
        if bool(result.returncode) != bool(failure) or (failure and failure not in text):
            raise RuntimeError(f"{name} exited {result.returncode}: {text[-1200:]}")
        check_player(name)
        added = set((data / "logs").glob("*.log")) - previous
        if "--direct" in options and not failure:
            session, = added
            check_launch_cache(session, slot, program, 76 if program == EUROPE else 75)
        elif added:
            raise RuntimeError(f"Unexpected game session during {name}")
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
    verify_preparation(slot, observations=observations)
    if observations is not None:
        preserve_preparation(slot, root / "initial-setup", observations, (portable, args.archive))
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
    verify_preparation(slot, observations=observations)
    if observations is not None:
        preserve_preparation(slot, root / "repaired-setup", observations, (portable, args.archive))
    invoke(portable, "relaunch", "--direct", "--frames", "600", "--controls", "classic")
    logs = sorted((data / "logs").glob("*.log"))
    if len(logs) != 2:
        raise RuntimeError(f"Expected two session logs, found {len(logs)}")
    first = logs[0].read_text(errors="replace")
    if "PS2_PREWARM_STANDARD=0" not in first or "[gpu] prepared 2x programs" in first:
        raise RuntimeError("The installed player ignored --quick-start")
    for log in logs:
        verify_session(log, program, observations=observations)
    if observations is not None:
        observations.finish(program, {("warm.log", 5100 if args.pal else 4500): 2,
                                      ("motegi.log", 6900): 2, ("reload.log", 1): 2, ("card", 600): 2})


if __name__ == "__main__":
    main()
