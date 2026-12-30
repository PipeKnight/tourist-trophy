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
from check_timing import check_adapter, clean_device_report
from desktop import EUROPE, LIB, RUNNER, USA, VOLUMES, fingerprint, program_in, valid, video_mode
from probe import PROGRAMS, check_compiler, check_frame_halt, check_load, compiled_batches
from retail_clocks import Observations, check_cycles
from routes import LAGUNA, PAL_DRIVE, PAL_TSUKUBA, cardless_motegi, single_card


def player_hashes(data):
    # POSIX keeps the card lock inode and writes each new owner's PID to
    # it. Exclude only those two runtime files, not unrelated *.lock files.
    skip = {"cache", "logs", "TouristTrophy.ps2.lock", "TouristTrophy-PAL.ps2.lock"}
    return {path: fingerprint(path) for item in data.iterdir() if item.name not in skip
            for path in ([item] if item.is_file() else item.rglob("*")) if path.is_file()}


def comparison_path(setup, program, shared):
    return setup / ("disc-contents.json" if shared else f"disc-contents-{program}.json")


def comparison_files(setup):
    """Include the original shared record and any scratch files left after a failed write."""
    return {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in setup.glob("disc-contents*")}


def disc_record(setup, program, disc, *, shared=False):
    """Verify the prepared reference image and detect a rewrite on a subsequent launch."""
    record = comparison_path(setup, program, shared)
    image = disc.resolve(strict=True)
    info = image.stat()
    payload = record.read_bytes()
    result = json.loads(payload)
    key = [str(image), info.st_size, info.st_mtime_ns, VOLUMES[program]]
    if not isinstance(result, dict) or result.get("known") is not True or result.get("image") != key:
        raise RuntimeError(f"Expected a comparison with the known {program} image: {record}")
    return record.stat().st_mtime_ns, payload


def preserve_preparation(slot, destination, launchers, *, shared=False, observations=None):
    """Keep both sets of setup logs even though the repair reuses the same slot."""
    names = ("warm.log", "motegi.log", "programs.log", "reload.log")
    program = program_in(slot / "game")
    proof = dict(slot=slot.name, program=program, launchers=[fingerprint(p) for p in launchers])
    if observations is not None:
        from ps2nr_sdk import GAME, REV

        source, = slot.parent.glob("src-*/.tt-backend")
        revision = source.read_text(encoding="ascii")
        if (source.parent.name != "src-" + revision[:12] or
                not re.fullmatch(r"[a-f0-9]{64}-(win32|darwin|linux)", revision) or
                (source.parent / "PIPEKNIGHT").read_text().splitlines() != [GAME, REV]):
            raise RuntimeError("Expected the pinned ps2nr SDK")
        rows = observations.rows[-4:]
        if tuple(r["route"] for r in rows) != names:
            raise RuntimeError("Incomplete preparation observations")
        for row in rows:
            text = (slot / row["route"]).read_text(encoding="utf-8", errors="replace")
            if hashlib.sha256(text.encode("utf-8")).hexdigest() != row["log_sha256"]:
                raise RuntimeError(f"Preparation log changed after observation: {row['route']}")
        proof.update(sdk=REV, revision=revision, observations=rows)
    destination.mkdir()
    files = proof["files"] = {}
    for path in (*(slot / name for name in names), slot / "ready.json", comparison_path(slot.parent, program, shared)):
        digest = fingerprint(path)
        target = destination / path.name
        shutil.copyfile(path, target)
        if fingerprint(target) != digest:
            raise RuntimeError(f"Could not preserve {path}")
        files[path.name] = digest
    (destination / "evidence.json").write_text(json.dumps(proof, indent=2) + "\n", encoding="utf-8")
    print(f"Preserved {program} setup evidence in {destination}", flush=True)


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


def check_route(text, program, frames, cycles, pictures, route):
    """Keep the command, input recording, picture count and final stop in one cardless boot.

    cycles: None if the caller compares the stop with check_cycles."""
    check_frame_halt(text)
    starts = re.findall(r"^\[run\] started with: (.*)$", text, re.M)
    args = starts[0].split() if len(starts) == 1 else []
    stops = re.findall(r"^\[ee\] stopped after (.*)$", text, re.M)
    reports = re.findall(r"^\[pace\] (\d+ new pictures in \d+ refreshes)\b", text, re.M)
    if (args[1:3] != [program, "--disc"] or args.count("--disc") != 1 or
            [a for a in args if a in ("--ntsc", "--pal")] != [video_mode(program)] or
            args.count("--frames") != 1 or args[-1] == "--frames" or
            args[args.index("--frames")+1] != str(frames) or
            "--memcard" in args or "--load-state" in args or "[mc] card" in text or
            args.count("--press") != len(route) or
            [v for k, v in zip(args, args[1:]) if k == "--press"] != list(route) or
            (cycles is not None and stops != [f"{frames} frames, {cycles} cycles: frame limit reached"]) or
            reports != ([f"{pictures} new pictures in {frames} refreshes"] if pictures else []) or
            text.count("new pictures in") != len(reports)):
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
        check_route(text, program, frames, None, pictures, route)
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
    # These short QA boots must only use the published warm-up libraries.
    # A same-count substitution can disappear during the next repair.
    try:
        receipt = json.loads((slot / "ready.json").read_bytes())
        actual = {"vu/" + p.name: fingerprint(p) for p in (slot / "vu").glob(f"????????-*{LIB}")}
    except (OSError, ValueError) as err:
        raise RuntimeError(f"Cannot verify vector cache against receipt: {slot}") from err
    if not isinstance(receipt, dict) or actual != {k: v for k, v in receipt.items() if k.startswith("vu/")}:
        raise RuntimeError(f"Vector cache differs from receipt: {slot}")


def add_graphics_options(parser):
    parser.add_argument("--api", choices=("auto", "vulkan", "dx12", "software"), default="auto")
    parser.add_argument("--presentation", choices=("standard", "sdl"), default="standard",
                        help="check the selected presenter on every direct launch")


def check_play_settings(text, api, presentation, controls):
    """Distinguish a renderer fallback from a successful test of the requested API."""
    settings = re.findall(r"^\[env\] PS2_ variables set: (.+)$", text, re.M)
    flags = settings[0].split() if len(settings) == 1 else []
    expected = ["PS2_EE_LIVE=0", f"PS2_PAD_PROFILE={controls}"]
    if presentation == "sdl":
        expected.append("PS2_SDL_RENDERER=1")
    keys = ("PS2_EE_LIVE=", "PS2_PAD_PROFILE=", "PS2_SDL_RENDERER=", "PS2_PAD_SCRIPT=", "PS2_TEST_KEYS=")
    if sorted(f for f in flags if f.startswith(keys)) != expected:
        raise RuntimeError("Unexpected player controls, presentation option or EE compilation mode")
    presenters = re.findall(r"^\[window\] presenting through (.+)$", text, re.M)
    if len(presenters) != 1 or presenters[0] not in ("SDL", "WebGPU"):
        raise RuntimeError(f"Expected one player presenter: {presenters}")
    selected = re.findall(r"^\[gpu\] graphics API: (.+?)(?: \(.*\))?$", text, re.M)
    render = [f for f in flags if f.startswith(("PS2_GPU_BACKEND=", "PS2_GS="))]
    if api in ("dx12", "vulkan"):
        name = "Direct3D 12" if api == "dx12" else "Vulkan"
        if selected != [name] or render != [f"PS2_GPU_BACKEND={api}"]:
            raise RuntimeError(f"Expected {name} during play, got {selected}")
        print("Adapter:", check_adapter(text, api), flush=True)
    elif api == "software" and (render != ["PS2_GS=cpu"] or selected):
        raise RuntimeError("Expected the software renderer during play")
    elif api == "auto":
        # With one native backend, wgpu reports the adapter but omits the
        # Windows API selection line. A failed Windows attempt can precede
        # the working adapter, so match the final choice in that case.
        adapters = re.findall(r"^\[gpu\] (.+) on (Metal|Vulkan|Direct3D 12)$", text, re.M)
        fallback = "[gs] WebGPU unavailable" in text
        if fallback:
            if presenters != ["SDL"] or len(selected) > 1:
                raise RuntimeError("Inconsistent report after automatic software fallback")
            selected = ["software fallback"]
        elif not selected and not render and len(adapters) == 1 and adapters[0][1] in ("Vulkan", "Metal"):
            selected = [adapters[0][1]]
        if selected and not fallback:
            choices = {"Direct3D 12": "dx12", "Vulkan": "vulkan", "Metal": "metal"}
            if len(selected) != 1 or selected[0] not in choices:
                raise RuntimeError(f"Inconsistent automatic GPU selection: {selected}")
            chosen = choices[selected[0]]
            if render and render != [f"PS2_GPU_BACKEND={chosen}"]:
                raise RuntimeError(f"Automatic GPU selection disagrees with {render}")
            print("Adapter:", check_adapter(text, chosen, automatic=not render), flush=True)
        elif not fallback and (presenters == ["WebGPU"] or adapters or render):
            raise RuntimeError(f"Inconsistent automatic GPU selection: {adapters}, {presenters}")
    if presentation == "sdl" or api == "software":
        if presenters != ["SDL"]:
            raise RuntimeError("Expected SDL presentation")
    elif api != "auto" and presenters != ["WebGPU"]:
        raise RuntimeError("Expected standard WebGPU presentation")
    print(f"Player: {controls}, {', '.join(selected) or 'no GPU API reported'}, {presenters[0]} presentation", flush=True)


def verify_session(log, program=USA, *, release=None, compared=True, observations=None):
    """Check the 600-refresh installed-player smoke run, including the output device."""
    if release == "0.1" and not compared:
        raise ValueError("0.1.x has no comparison")
    text = log.read_text(encoding="utf-8", errors="replace")
    check_frame_halt(text)
    # The command line only reports the basename. A damaged card can
    # also cause the guest to open a different file during startup.
    card = "TouristTrophy-PAL.ps2" if program == EUROPE else "TouristTrophy.ps2"
    expected = log.resolve().parent.parent / card
    if Path(single_card(text)) != expected:
        raise RuntimeError(f"Expected exactly one mounted card at {expected}: {log}")
    usage = re.findall(r"^\[mc\] card use so far: (.*)$", text, re.M)
    if (len(usage) != 1 or not re.fullmatch(r"[1-9]\d* page reads, 0 page writes, 0 block erases", usage[0])
            or "[mc] card file written:" in text):
        raise RuntimeError(f"Expected read-only card use: {log}")
    if not re.search(r"loaded [1-9]\d* compiled vector programs", text):
        raise RuntimeError(f"Expected precompiled VU libraries: {log}")
    check_cycles(text, program, "card", 600, release=release, observations=observations)
    pictures, seconds = (595, 11.86) if program == EUROPE else (594, 9.86)
    starts = re.findall(r"^\[run\] started with: (.*)$", text, re.M)
    args = starts[0].split() if len(starts) == 1 else []
    reports = re.findall(r"^\[pace\] (\d+ new pictures in \d+ refreshes)\b", text, re.M)
    comparisons = re.findall(r"^\[setup\] disc contents: (.*)$", text, re.M)
    expected_note = "as on the known disc" if compared else "not compared yet"
    if (args[1:3] != [program, "--disc"] or args.count("--disc") != 1 or
            {"--load-state", "--press", "--replay", "--record"}.intersection(args) or
            args.count("--frames") != 1 or args[-1] == "--frames" or args[args.index("--frames")+1] != "600" or
            args.count("--no-record") != 1 or comparisons != ([] if release == "0.1" else [expected_note]) or
            [a for a in args if a in ("--ntsc", "--pal")] != [video_mode(program)] or
            args.count("--memcard") != 1 or args[-1] == "--memcard" or args[args.index("--memcard")+1] != card or
            reports != [f"{pictures} new pictures in 600 refreshes"]):
        raise RuntimeError(f"Unexpected game progress on the reference card: {log}")
    audio = clean_device_report(text)
    if (not audio or abs(audio.pushed - seconds) > 0.02 or
            not seconds - 0.27 <= audio.consumed <= seconds + 0.02 or audio.played < seconds - 0.27 or
            "[audio] discarded" in text or "device callbacks priming" in text):
        raise RuntimeError(f"Missing, interrupted or incomplete device audio: {log}")
    print(f"{pictures} pictures; {audio.pushed:.2f} s queued, {audio.consumed:.2f} s played as {audio.played:.2f} s "
          f"in {audio.elapsed:.2f} s, no underruns or drops")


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
                                     cwd=root, stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT)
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


def check_volume_scan(text, *, expected):
    """The two retail volumes are large enough to report every ten percent. RecompLauncher's progress lines came with 1.0.2."""
    prefix = "Checking the game data on the disc image"
    progress = [re.sub(r"^progress \d\.\d\d ", "", line).replace(",", ":") for line in text.splitlines() if prefix in line]
    wanted = [f"{prefix}: {i} %" for i in range(0, 101, 10)] if expected else []
    if progress != wanted:
        raise RuntimeError(f"Expected {'one complete' if expected else 'no'} volume scan, got {progress}")


def check_concurrent_logs(logs, program, *, scan=False):
    wait = "Another Tourist Trophy setup is still running; waiting for it"
    reuse = "Reusing verified EE build and warmed VU cache"
    expected = str(PROGRAMS)
    roles = []
    for text in logs:
        verified = re.findall(r"^Verified reuse of (\d+) compiled vector programs$", text, re.M)
        if verified == [expected] and wait not in text and reuse not in text:
            roles.append("owner")
            check_volume_scan(text, expected=scan)
        elif not verified and text.count(wait) == text.count(reuse) == 1 and text.index(wait) < text.index(reuse):
            roles.append("waiter")
            check_volume_scan(text, expected=False)
    if len(logs) != 2 or sorted(roles) != ["owner", "waiter"]:
        raise RuntimeError(f"Expected one preparation and one waiting launcher reusing it: {roles}")


def simultaneous_preparation(commands, root, name, program, *, scan):
    """Race the installed and portable launchers after tool installation."""
    jobs = []
    with ExitStack() as stack:
        for cmd, label in zip(commands, (name, "contender"), strict=True):
            path = root / f"{label}.log"
            stream = stack.enter_context(path.open("wb"))
            child = stack.enter_context(subprocess.Popen(cmd, cwd=root, stdin=subprocess.DEVNULL,
                                                        stdout=stream, stderr=subprocess.STDOUT))
            jobs.append((child, path))
        # Both packages have their own bounded lock and warm-up waits.
        # Collect both exits even if the first launcher reports a failure.
        codes = [child.wait() for child, _ in jobs]
    if any(codes):
        raise RuntimeError(f"Concurrent preparation failed: exits {codes} in {root}")
    check_concurrent_logs([path.read_text(errors="replace") for _, path in jobs], program, scan=scan)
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
    add_graphics_options(parser)
    parser.add_argument("--interrupt", action="store_true",
                        help="stop the first compilation and require recovery in the same profile")
    parser.add_argument("--concurrent", action="store_true",
                        help="race both Windows installers during tool installation and game preparation")
    parser.add_argument("--observe-clocks", action="store_true",
                        help="report v13 stop counts during installation and repair; always exit nonzero")
    parser.add_argument("--shared-comparison", action="store_true",
                        help="1.0.x only: expect one disc-contents.json after successful setup")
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
    program = EUROPE if args.pal else USA
    comparison = None
    shared = args.shared_comparison

    def read_comparison():
        return disc_record(setup, program, disc, shared=shared)

    def command(exe, mode, *options):
        presenter = ["--presentation", "sdl"] if mode == "--direct" and args.presentation == "sdl" else []
        return [exe, *actions[mode], "--jobs", str(args.jobs), "--api", args.api, *presenter, *options]

    def check_player(name):
        for path, digest in expected.items():
            if fingerprint(path) != digest:
                raise RuntimeError(f"{name} changed {path}")
        if comparison is not None:
            path = comparison_path(setup, program, shared)
            if comparison_files(setup) != {path: comparison} or read_comparison() != comparison:
                raise RuntimeError(f"{name} changed the saved disc comparison")

    def invoke(exe, name, *options, failure=None):
        log = root / f"{name}.log"
        before_logs = set((data / "logs").glob("*.log"))
        start = time.monotonic()
        with log.open("wb") as stream:
            result = subprocess.run(command(exe, *options), cwd=root, stdin=subprocess.DEVNULL,
                                    stdout=stream, stderr=subprocess.STDOUT)
        text = log.read_text(errors="replace")
        if bool(result.returncode) != bool(failure) or (failure and failure not in text):
            raise RuntimeError(f"{name} exited {result.returncode}: {text[-1200:]}")
        check_volume_scan(text, expected=comparison is None and "--prepare" in options)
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
            check_play_settings(boot, args.api, args.presentation, options[options.index("--controls")+1])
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
        check_volume_scan((root / "interrupted.log").read_text(errors="replace"), expected=not shared)
        # v1.0.0 compares the volume only after the two routes and reload.
        # Current packages must already have compared it before the first unit.
        if shared and comparison_files(setup):
            raise RuntimeError("Unexpected shared disc record during interrupted preparation")
        if not shared:
            comparison = read_comparison()
        check_player("interruption")
        invoke(portable, "interrupted-direct", "--direct", "--frames", "60", failure="run --prepare to repair")
        if shared and comparison_files(setup):
            raise RuntimeError("Unexpected shared disc record before a successful preparation")
    name = "resumed" if args.interrupt else "cold"
    if args.concurrent:
        simultaneous_preparation([command(exe, "--prepare") for exe in (installed, portable)], root, name, program,
                                 scan=comparison is None)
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
    comparison = read_comparison()
    check_player("initial preparation")
    coverage = verify_preparation(slot, observations=observations)
    preserve_preparation(slot, root / "initial-setup", (portable, installed), shared=shared, observations=observations)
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
    unit = next((slot / "game/generated").glob("unit_*.cpp"))
    for path in (unit, libs[0], slot / "build" / RUNNER):
        if (path.resolve(strict=True) != path or path.stat().st_nlink != 1 or
                inventory.get(path.relative_to(slot).as_posix()) != fingerprint(path)):
            raise RuntimeError(f"Expected a private file matching the original receipt: {path}")
    libs[0].rename(root / "removed-vu")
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
    preserve_preparation(slot, root / "repaired-setup", (portable, installed), shared=shared, observations=observations)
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
