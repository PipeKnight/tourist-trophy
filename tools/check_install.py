"""Cold install, warm start and damaged-cache repair in a new disposable profile."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
import zipfile

from check_runtime import profile_arguments
from desktop import EUROPE, LIB, RUNNER, USA, fingerprint, program_in, valid, video_mode
from probe import PROGRAMS, check_compiler, check_load, compiled_batches
from retail_clocks import Observations, check_cycles
from routes import LAGUNA, PAL_DRIVE, PAL_TSUKUBA, cardless_motegi


def player_hashes(data):
    # POSIX keeps the card lock inode and writes each new owner's PID to
    # it. Exclude only those two runtime files, not unrelated *.lock files.
    skip = {"cache", "logs", "TouristTrophy.ps2.lock", "TouristTrophy-PAL.ps2.lock"}
    return {path: fingerprint(path) for item in data.iterdir() if item.name not in skip
            for path in ([item] if item.is_file() else item.rglob("*")) if path.is_file()}


def check_setup_logs(start, second, reload, cache=None):
    """All boots must come from the same cardless preparation attempt."""
    attempts = set()
    for phase, text in (("first track", start), ("Motegi", second), ("reload", reload)):
        commands = re.findall(r"^\[run\] started with: (.+)$", text, re.M)
        settings = re.findall(r"^\[env\] PS2_ variables set: (.+)$", text, re.M)
        workers = re.findall(r"^\[vu-live [^\]\r\n]+\] compiling vector programs .+, into (.+)$", text, re.M)
        if len(commands) != 1 or len(settings) != 1 or len(workers) != 1:
            raise RuntimeError(f"Expected one setup command, environment and VU worker during {phase}")
        # The host logs argument basenames. desktop.warm uses one fresh
        # temporary directory for the game and quick saves on all boots.
        game = re.findall(r"(?:^| )--game-dir (\S+)", commands[0])
        quick = re.findall(r"(?:^| )--quick-dir (\S+)", commands[0])
        flags = settings[0].split()

        def exact(key, value):
            return [f for f in flags if f.startswith(key + "=")] == [key + "=" + value]

        if (len(game) != 1 or game != quick or game[0].startswith("--") or
                commands[0].split().count("--no-record") != 1 or
                not exact("PS2_EE_LIVE", "0") or not exact("PS2_VU_LIVE_DRAIN", "1")):
            raise RuntimeError(f"Unexpected setup directories or compilation settings during {phase}")
        if phase == "reload" and not exact("PS2_GS", "cpu"):
            raise RuntimeError("Expected an independent CPU reload")
        if cache is not None and (not exact("PS2_VU_LIVE", "vu") or Path(workers[0]) != cache):
            raise RuntimeError(f"Unexpected VU worker directory during {phase}")
        attempts.add((game[0], workers[0]))
    if len(attempts) != 1:
        raise RuntimeError("Different setup attempts or VU caches across the boots")


def check_route(text, program, frames, pictures, route):
    """Only one cardless boot can supply the timing and coverage for a route. check_cycles compares its stop."""
    starts = re.findall(r"^\[run\] started with: (.*)$", text, re.M)
    args = starts[0].split() if len(starts) == 1 else []
    reports = re.findall(r"^\[pace\] (\d+ new pictures in \d+ refreshes)\b", text, re.M)
    if (args[1:3] != [program, "--disc"] or args.count("--disc") != 1 or
            [a for a in args if a in ("--ntsc", "--pal")] != [video_mode(program)] or
            args.count("--frames") != 1 or args[-1] == "--frames" or
            args[args.index("--frames")+1] != str(frames) or
            "--memcard" in args or "--load-state" in args or "[mc] card in slot" in text or
            args.count("--press") != len(route) or
            [v for k, v in zip(args, args[1:]) if k == "--press"] != list(route) or
            (pictures and (reports != [f"{pictures} new pictures in {frames} refreshes"] or
                           text.count("new pictures in") != 1))):
        raise RuntimeError(f"Unexpected {program} setup route at {frames} frames")


def verify_preparation(slot, *, release=None, observations=None):
    """Check both v1.00 race warm-ups and the independent CPU reload in a fresh QA slot."""
    program = program_in(slot / "game")
    if program == EUROPE:
        first = (5100, 5095, (*PAL_TSUKUBA, *PAL_DRIVE))
        motegi, count, total = (6900, 6895), 68, 76
    else:
        first = (4500, 4494, LAGUNA)
        motegi, count, total = (6900, 6894), 69, 75

    def boot(name, frames, pictures, route):
        text = (slot / name).read_text(encoding="utf-8", errors="replace")
        check_route(text, program, frames, pictures, route)
        check_cycles(text, program, name, frames, release=release, observations=observations)
        return text

    start = boot("warm.log", *first)
    second = boot("motegi.log", *motegi, cardless_motegi(program))
    # Up to 1.0.1 the setup compiled only the programs of its two races.
    later = None if release and not (slot / "programs.log").is_file() else boot("programs.log", 1, 0, ())
    reload = boot("reload.log", 1, 0, ())
    for text in filter(None, (second, later)):
        check_setup_logs(start, text, reload, slot / "vu")
    initial, added, rest = ([int(n) for _, n in compiled_batches(text or "")] for text in (start, second, later))
    if observations is not None:
        # A new SDK can emit a different set of VU programs for the same ride.
        # Count completed batches, then require the later processes to load
        # those exact totals. Observation mode never grants acceptance.
        if not initial or not added:
            raise RuntimeError("Both preparation routes must compile vector programs")
        count, total = sum(initial), sum(initial) + sum(added)
    programs = total if later is None else PROGRAMS if observations is None else total + sum(rest)
    check_load(start, slot / "vu", 0)
    check_load(second, slot / "vu", len(initial), count)
    if later is not None:
        check_load(later, slot / "vu", len(initial) + len(added), total)
    if (sum(initial) != count or sum(added) != total - count or sum(rest) != programs - total or
            any((text or "").count("new vector programs compiled") != len(batches)
                for text, batches in ((start, initial), (second, added), (later, rest))) or
            len(initial) + len(added) + len(rest) != len(list((slot / "vu").glob(f"????????-*{LIB}"))) or
            list(slot.glob("*.ps2")) or list((slot / "game").glob("*.ps2"))):
        raise RuntimeError(f"Unexpected VU coverage or test card in {slot}")
    check_compiler(reload, slot / "vu", False, programs)
    verify_libraries(slot)
    if observations is not None:
        for row, compiled, loaded in zip(observations.rows[-4:], (count, total-count, programs-total, 0),
                                         (0, count, total, programs), strict=True):
            row.update(compiled=compiled, loaded=loaded)
    print(f"{program}: {count} + {total-count} + {programs-total} VU programs, {programs} reloaded without a card")
    return count, total, programs


def preserve_preparation(slot, destination, observations, launchers):
    """Keep the original logs and receipt before repair replaces them."""
    from ps2nr_sdk import GAME, REV

    source, = slot.parent.glob("src-*/.tt-backend")
    revision = source.read_text(encoding="ascii")
    if (source.parent.name != "src-" + revision[:12] or
            not re.fullmatch(r"[a-f0-9]{64}-(win32|darwin|linux)", revision) or
            (source.parent / "PIPEKNIGHT").read_text().splitlines() != [GAME, REV]):
        raise RuntimeError("Expected the pinned ps2nr SDK")
    rows = observations.rows[-4:]
    if [r["route"] for r in rows] != ["warm.log", "motegi.log", "programs.log", "reload.log"]:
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


def verify_session(log, program=USA, *, release=None, observations=None):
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
    pictures, seconds = (595, 11.86) if program == EUROPE else (594, 9.86)
    check_cycles(text, program, "card", 600, release=release, observations=observations)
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


def easy_setup(archive, portable, root, disc, data):
    """Use the verified download and the two commands supplied in its ZIP."""
    exe = "TouristTrophy-Windows-x64.exe"
    with zipfile.ZipFile(archive) as z:
        if sorted(z.namelist()) != sorted((exe, "recomplauncher.json")):
            raise RuntimeError("Unexpected ZIP contents")
        prepare, start = profile_arguments(json.loads(z.read("recomplauncher.json")), exe, disc, data)
        z.extractall(root)
    installed = root / exe
    if fingerprint(installed) != fingerprint(portable):
        raise RuntimeError("Installed EXE differs from portable download")
    return installed, {"--prepare": prepare, "--direct": start}


def simultaneous_bootstrap(programs, root, data, prepare):
    # Force both launchers through the actual PowerShell download stage.
    # The invalid job count stops Python before either starts compilation.
    jobs = []
    for i, program in enumerate(programs):
        path = root / f"bootstrap-{i}.log"
        with path.open("wb") as stream:
            child = subprocess.Popen([program, *prepare, "--jobs", "0"],
                                     cwd=root, stdout=stream, stderr=subprocess.STDOUT)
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


def check_concurrent_logs(logs, program):
    wait = "Another Tourist Trophy setup is still running; waiting for it"
    reuse = "Reusing verified EE build and warmed VU cache"
    expected = str(PROGRAMS)
    roles = []
    for text in logs:
        verified = re.findall(r"^Verified reuse of (\d+) compiled vector programs$", text, re.M)
        if verified == [expected] and wait not in text and reuse not in text:
            roles.append("owner")
        elif not verified and text.count(wait) == text.count(reuse) == 1 and text.index(wait) < text.index(reuse):
            roles.append("waiter")
    if len(logs) != 2 or sorted(roles) != ["owner", "waiter"]:
        raise RuntimeError(f"Expected one preparation and one waiting launcher reusing it: {roles}")


def simultaneous_preparation(commands, root, name, program):
    """Race the installed and portable launchers after tool installation."""
    jobs = []
    with ExitStack() as stack:
        for cmd, label in zip(commands, (name, "contender"), strict=True):
            path = root / f"{label}.log"
            stream = stack.enter_context(path.open("wb"))
            child = stack.enter_context(subprocess.Popen(cmd, cwd=root, stdout=stream, stderr=subprocess.STDOUT))
            jobs.append((child, path))
        # Both packages have their own bounded lock and warm-up waits.
        # Collect both exits even if the first launcher reports a failure.
        codes = [child.wait() for child, _ in jobs]
    if any(codes):
        raise RuntimeError(f"Concurrent preparation failed: exits {codes} in {root}")
    check_concurrent_logs([path.read_text(errors="replace") for _, path in jobs], program)
    print("Both launchers finished; one prepared the game, one waited and reused its cache", flush=True)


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
    parser.add_argument("--concurrent", action="store_true",
                        help="race both Windows installers during tool installation and game preparation")
    parser.add_argument("--observe-clocks", action="store_true",
                        help="report v13 stop counts during installation and repair; always exit nonzero")
    args = parser.parse_args()
    observations = Observations() if args.observe_clocks else None
    root = Path(tempfile.mkdtemp(prefix="TT [QA] ", dir=args.work.resolve()))
    print(root, flush=True)
    data = root / "player"
    data.mkdir()
    portable = args.program.resolve(strict=True)
    disc = args.disc.resolve(strict=True)
    setup = data / "cache/setup"
    if args.archive.suffix == ".zip":
        installed, actions = easy_setup(args.archive, portable, root, disc, data)
        print("Verified both EXEs; using prepare and start from the Easy Setup ZIP", flush=True)
    else:
        installed = args.archive.resolve(strict=True)
        actions = {mode: [mode, "--disc", disc, "--data-dir", data, "--setup-dir", setup]
                   for mode in ("--prepare", "--direct")}
    card = data / ("TouristTrophy-PAL.ps2" if args.pal else "TouristTrophy.ps2")
    shutil.copyfile(args.card, card)
    keys, mod = data / "keys.ini", data / "mods/keep.txt"
    keys.write_text("cross = P, Space\nlook = soft\n")
    mod.parent.mkdir()
    mod.write_text("unrelated player data\n")
    expected = {p: fingerprint(p) for p in (keys, mod, card, args.card)}

    def command(exe, mode, *options):
        return [exe, *actions[mode], "--jobs", str(args.jobs), "--api", args.api, *options]

    def check_player(name):
        for path, digest in expected.items():
            if fingerprint(path) != digest:
                raise RuntimeError(f"{name} changed {path}")

    def invoke(exe, name, *options, failure=None):
        log = root / f"{name}.log"
        before_logs = set((data / "logs").glob("*.log"))
        start = time.monotonic()
        with log.open("wb") as stream:
            result = subprocess.run(command(exe, *options), cwd=root, stdout=stream, stderr=subprocess.STDOUT)
        text = log.read_text(errors="replace")
        if bool(result.returncode) != bool(failure) or (failure and failure not in text):
            raise RuntimeError(f"{name} exited {result.returncode}: {text[-1200:]}")
        check_player(name)
        after_logs = set((data / "logs").glob("*.log"))
        if failure or "--prepare" in options:
            if before_logs != after_logs:
                raise RuntimeError(f"Unexpected player session during {name}")
        else:
            if not before_logs < after_logs or len(after_logs) != len(before_logs) + 1:
                raise RuntimeError(f"Expected exactly one new session during {name}")
            session, = after_logs - before_logs
            boot = check_launch_cache(session, slot, program, coverage[-1])
            if "--quick-start" in options and (
                    "PS2_PREWARM_STANDARD=0" not in boot or "[gpu] prepared 2x programs" in boot):
                raise RuntimeError("The installed player ignored --quick-start")
            sessions.append(session)
        print(f"{name}: {time.monotonic() - start:.1f}s; card, bindings and mod intact", flush=True)
        return text

    if args.concurrent:
        if os.name != "nt" or args.archive.suffix != ".zip":
            parser.error("--concurrent requires the Windows EXE and Easy Setup ZIP")
        simultaneous_bootstrap((installed, portable), root, data, actions["--prepare"])
        check_player("concurrent tool installation")
    if args.interrupt:
        from interrupt_setup import interrupt
        interrupt(command(installed, "--prepare"), root)
        if list(setup.glob("*/ready.json")):
            raise RuntimeError("Interrupted preparation published a ready marker")
        check_player("interruption")
        invoke(portable, "interrupted-direct", "--direct", "--frames", "60", failure="run --prepare to repair")
    program = EUROPE if args.pal else USA
    name = "resumed" if args.interrupt else "cold"
    if args.concurrent:
        simultaneous_preparation([command(exe, "--prepare") for exe in (installed, portable)], root, name, program)
        check_player("concurrent preparation")
        if any((data / "logs").glob("*.log")):
            raise RuntimeError("Unexpected player session during concurrent preparation")
    else:
        invoke(installed, name, "--prepare")
    receipts = list(setup.glob("*/ready.json"))
    if len(receipts) != 1 or not valid(receipts[0].parent):
        raise RuntimeError("Expected one verified installation")
    receipt = receipts[0]
    slot = receipt.parent
    if program_in(slot / "game") != program:
        raise RuntimeError("The installed edition does not match the requested test")
    coverage = verify_preparation(slot, observations=observations)
    if observations is not None:
        preserve_preparation(slot, root / "initial-setup", observations, (portable, args.archive))
    sessions = []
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
    repaired = verify_preparation(slot, observations=observations)
    if observations is not None:
        preserve_preparation(slot, root / "repaired-setup", observations, (portable, args.archive))
    if repaired != coverage:
        raise RuntimeError(f"Different VU coverage after repair: {coverage} vs {repaired}")
    invoke(portable, "relaunch", "--direct", "--frames", "600", "--controls", "classic")
    if len(sessions) != 2 or set((data / "logs").glob("*.log")) != set(sessions):
        raise RuntimeError("Expected only the direct and post-repair sessions")
    for log in sessions:
        verify_session(log, program, observations=observations)
    if observations is not None:
        observations.finish(program, {("warm.log", 5100 if args.pal else 4500): 2, ("motegi.log", 6900): 2,
                                      ("programs.log", 1): 2, ("reload.log", 1): 2, ("card", 600): 2})


if __name__ == "__main__":
    main()
