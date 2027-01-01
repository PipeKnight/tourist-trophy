"""Prepare and run Tourist Trophy locally with SDL2, WebGPU and a private card."""
import argparse
from contextlib import contextmanager, suppress
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid

# The Windows portable Python distribution starts with an isolated module path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import backend
from build import EXE, GT4, ROOT, build_disc_tool, dependency, run
from probe import LIB, check_compiler, verify
from routes import LAGUNA, LOW_SPEC, PAL_DRIVE, PAL_TSUKUBA, cardless_motegi, presses, set_scale, set_vsync
import picture_format
import together
import vectors
from translate import EUROPE, USA, fingerprint, program_in, video_mode


PROGRAM = USA
RUNNER = "ps2run" + EXE
TOOL = "tt-disc" + EXE
DEPENDENCIES = "dependencies.sha256"
IDLE_LIMIT = 3600
QUIET = 5  # seconds without news before the setup reports a smaller step
# SHA-256 of TT.VOL. It holds the tracks, bikes, films and sounds; the disc tool checks the program and the drivers.
VOLUMES = {USA: "2d9db9e5b1547148ae0ffba4ff12984238e804f6fb22ad988abd4640e861d871",
           EUROPE: "d87fedd2912c247a763da8a2ba4fa634561edf55da63cfa923ae41338aa0bb72"}
DAMAGED = ("WARNING: The game data on this disc image is not the data of the known disc. The image is probably damaged "
           "or was changed. A damaged image causes crashes, wrong or missing sounds and broken pictures. Please make "
           "a new image of your disc and run --prepare again.")


def progress(part, text):
    """RecompLauncher shows these lines during its setup step."""
    print(f"progress {part:.2f} {text}", flush=True)


class AlreadyRunning(RuntimeError):
    """The game is open; a second one would have no memory card."""

    def __init__(self):
        super().__init__("The game is already running. Close it before you start it again.")


def take(handle):
    """Lock an open file until the program that holds it ends; False while another one has it."""
    try:
        if os.name == "nt":
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


@contextmanager
def locked(directory):
    """One start at a time. The holder writes down whether it sets the game up or plays: a second start waits for a setup, which gives up by
    itself after an hour without progress, but not for a game. As in my Enthusia Professional Racing port."""
    directory.mkdir(parents=True, exist_ok=True)
    note, waiting = directory / "holder.txt", False
    with (directory / "setup.lock").open("a+b") as handle:
        while not take(handle):
            with suppress(OSError):
                if note.read_text() == "game":
                    raise AlreadyRunning
            if not waiting:
                progress(0, "Another Tourist Trophy setup is still running; waiting for it")
            waiting = True
            time.sleep(0.5)
        try:
            note.write_text("setup")
            yield lambda: note.write_text("game")
        finally:
            with suppress(OSError):
                note.unlink()


def card_in_use(card):
    """Whether a game still runs whose start program is gone. It holds a lock beside its memory card, and a second game would get no card and
    could not save. As in my TOCA ports."""
    try:
        with open(f"{card}.lock", "r+b") as file:  # one that a crash left behind can be opened and locked
            return os.name != "nt" and not take(file)
    except FileNotFoundError:
        return False
    except PermissionError:
        return os.name == "nt"


def valid(slot):
    try:
        receipt = json.loads((slot / "ready.json").read_text())
        program = program_in(slot / "game")
        required = {f"build/{RUNNER}", f"game/{program}", "game/translation.json",
                    "game/entries.txt", f"game/{DEPENDENCIES}", "game/generated/table.cpp",
                    "game/generated/units.hpp"}
        if os.name == "nt":
            required.update(f"build/{name}.dll" for name in ("SDL2", "libwinpthread-1", "dxcompiler", "dxil"))
        units = json.loads((slot / "game/translation.json").read_text())["units"]
        if not isinstance(units, dict) or not any(name.startswith("unit_") for name in units):
            return False
        if not isinstance(receipt, dict) or not required <= receipt.keys():
            return False
        if any(receipt.get(f"game/generated/{name}") != digest for name, digest in units.items()):
            return False
        return (any(k.startswith("vu/") and k.endswith(LIB) for k in receipt)
                and all(fingerprint(slot / k) == digest for k, digest in receipt.items()))
    except (OSError, ValueError, KeyError, TypeError):
        return False


def publish(slot):
    libs = list((slot / "vu").glob(f"????????-*{LIB}"))
    if not libs:
        raise RuntimeError("No warmed vector libraries found")
    game = slot / "game"
    build = slot / "build"
    files = [build / RUNNER, game / program_in(game), game / DEPENDENCIES, game / "entries.txt", game / "translation.json",
             *(game / "generated").iterdir(), *libs]
    if os.name == "nt":
        files.extend(build.glob("*.dll"))
    # A fully covered ELF needs no additional entry seeds. Its empty seed
    # file still has to exist and is hashed just like the generated units.
    if not all(p.is_file() and (p == game / "entries.txt" or p.stat().st_size) for p in files):
        raise RuntimeError("Incomplete installation")
    receipt = {p.relative_to(slot).as_posix(): fingerprint(p) for p in files}
    tmp = slot / "ready.tmp"
    tmp.write_text(json.dumps(receipt, sort_keys=True, indent=2))
    tmp.replace(slot / "ready.json")
    if not valid(slot):
        (slot / "ready.json").unlink()
        raise RuntimeError("The installed files failed verification")


def volume(image):
    """Position and size of TT.VOL in an image that the disc tool has accepted."""
    def extent(record):
        return int.from_bytes(record[2:6], "little") * 2048, int.from_bytes(record[10:14], "little")

    with image.open("rb") as disc:
        disc.seek(16 * 2048 + 156)
        root = disc.read(34)
        if len(root) != 34:
            raise RuntimeError("Truncated ISO root directory record")
        start, remaining = extent(root)
        remaining = min(remaining, 1 << 20)  # same search limit as tt-disc
        disc.seek(start)
        # A longer name can contain TT.VOL;1. Compare complete identifiers,
        # skipping the padding at the end of each directory sector.
        while remaining > 0:
            length = min(remaining, 2048)
            block = disc.read(length)
            if len(block) != length:
                raise RuntimeError("Truncated ISO root directory")
            remaining -= len(block)
            at = 0
            while at < len(block) and block[at]:
                record = block[at:at + block[at]]
                if len(record) < 34 or len(record) != record[0] or 33 + record[32] > len(record):
                    raise RuntimeError("Invalid ISO root directory record")
                if record[33:33 + record[32]].upper() == b"TT.VOL;1":
                    if record[25] & 2:
                        raise RuntimeError("TT.VOL is a directory")
                    return extent(record)
                at += len(record)
    raise RuntimeError("No TT.VOL file in the ISO root directory")


def known_disc(base, image, program, prepare):
    """Compare TT.VOL with the known disc once per image. None means that nobody has compared it yet."""
    # Keep both regional results available when the player switches discs.
    memory = base / f"disc-contents-{program}.json"
    info = image.stat()
    key = [str(image), info.st_size, info.st_mtime_ns, VOLUMES[program]]
    try:
        seen = json.loads(memory.read_text(encoding="utf-8"))
        if seen["image"] == key and isinstance(seen["known"], bool):
            return seen["known"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    if not prepare:
        return None
    start, size = volume(image)
    if not size or start + size > info.st_size:
        raise RuntimeError("TT.VOL is empty or truncated")
    digest, done, shown = hashlib.sha256(), 0, -1
    with image.open("rb") as disc:
        disc.seek(start)
        while done < size:
            block = disc.read(min(size - done, 1 << 24))
            if not block:
                raise RuntimeError("Incomplete read of TT.VOL")
            digest.update(block)
            done += len(block)
            if done * 10 // size > shown:
                shown = done * 10 // size
                progress(0.02 + 0.001 * shown, f"Checking the game data on the disc image, {shown * 10} %")
    after = image.stat()
    if (after.st_size, after.st_mtime_ns) != (info.st_size, info.st_mtime_ns) or not os.path.samestat(info, after):
        raise RuntimeError("The disc image changed while checking TT.VOL. Run --prepare again.")
    known = digest.hexdigest() == VOLUMES[program]
    # Never reuse a previous writer's scratch path. Close before replacing
    # on Windows and remove only this attempt's file if publication fails.
    stream = tempfile.NamedTemporaryFile(dir=base, prefix=memory.stem + "-", suffix=".tmp",
                                         mode="w", encoding="utf-8", delete=False)
    temp = Path(stream.name)
    try:
        with stream:
            json.dump({"image": key, "known": known}, stream)
        temp.replace(memory)
    finally:
        temp.unlink(missing_ok=True)
    return known


def follow(command, begin, share, text):
    """Run a part of the build. The steps that Ninja counts become progress, everything else is passed on."""
    shown, news = 0.0, time.monotonic()
    with together.started(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace") as part, part.stdout:
        for line in part.stdout:
            step = re.match(r"\[(\d+)/(\d+)\] ", line)
            if not step or step[1] == "0":  # Ninja counts its own check from 0
                print(line, end="", flush=True)
                continue
            done, count = map(int, step.groups())
            if done == count or done / count >= shown + 0.01 or time.monotonic() - news >= QUIET:
                shown, news = done / count, time.monotonic()
                progress(begin + share * shown, f"{text}, {done} of {count}")
        part.wait()
    if part.returncode:
        raise subprocess.CalledProcessError(part.returncode, command[0])


def programs_made(vu, text, known):
    """Vector programs finished so far: those of the finished libraries, which the log names, and those in the files compiled for the next one.
    known keeps what was counted: each file is opened once only, because Windows cannot delete a file that somebody reads."""
    made = sum(int(n) for n in re.findall(r"\] (\d+) new vector programs compiled in ", text))
    for file in vu.glob("work-*/src/vu1_*.o"):
        try:
            if file not in known:
                known[file] = len(re.findall(r"^void \w+\(Vu0Regs &r, std::uint8_t \*mem\) \{$", file.with_suffix(".cpp").read_text(errors="replace"), re.M))
            made += known[file]
        except OSError:  # the library is finished and its folder just goes away
            pass
    return made


def picture_reached(folder):
    """How far an unseen race is: the number of the last picture that the game wrote. The ones before it are deleted."""
    done = sorted((int(re.sub(r"\D", "", file.stem)), file) for file in folder.glob("*.ppm"))
    for _, file in done[:-1]:  # the last one can still be open
        with suppress(OSError):
            file.unlink()
    return done[-1][0] if done else 0


def compile_runner(src, gt4, slot, compiler, jobs):
    build = slot / "build"
    game = slot / "game"
    configure = ["cmake", "-S", src, "-B", build, "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release",
                 f"-DCMAKE_CXX_COMPILER={compiler}", "-DCMAKE_CXX_FLAGS=-ffp-contract=off",
                 "-DPS2_REQUIRE_SDL2=ON"]
    make = ["cmake", "--build", build, "-j", str(jobs), "--target"]
    if (build / "CMakeCache.txt").exists() and not (build / "build.ninja").exists():
        # A failed compiler probe leaves an empty compiler ID cached.
        (build / "CMakeCache.txt").unlink()
    run(*configure, "-DPS2_GENERATED=")
    follow([*make, "eerecomp"], 0.04, 0.01, "Building the translator")
    translator = build / ("eerecomp" + EXE)
    # Validate in a fresh directory, then replace only changed generated inputs.
    # Ninja can reuse all unaffected objects after a partial checkout or repair.
    with tempfile.TemporaryDirectory(dir=slot) as temp:
        stage = Path(temp)
        program = program_in(game)
        shutil.copyfile(game / program, stage / program)
        progress(0.05, "Translating the game")
        run(sys.executable, "-X", "utf8", "-B", ROOT / "tools/translate.py", gt4, translator, stage, "--desktop")
        generated = game / "generated"
        generated.mkdir(exist_ok=True)
        for item in (stage / "generated").iterdir():
            target = generated / item.name
            if not target.is_file() or fingerprint(item) != fingerprint(target):
                item.replace(target)
        if set(p.name for p in generated.iterdir()) != set(json.loads(
                (stage / "translation.json").read_text())["units"]):
            raise RuntimeError(f"Unexpected files in generated code directory: {generated}")
        for name in ("entries.txt", "translation.json"):
            (stage / name).replace(game / name)
    run(*configure, f"-DPS2_GENERATED={generated}")
    # Ninja cannot detect a truncated output with a newer modification time.
    (build / RUNNER).unlink(missing_ok=True)
    follow([*make, "ps2run"], 0.06, 0.52, "Compiling the game")
    if os.name == "nt":
        for dll in (compiler.parent / "libwinpthread-1.dll", src / "third_party/sdl2/bin/SDL2.dll",
                    *sorted((src / "third_party/dxc").glob("*.dll"))):
            if not (build / dll.name).exists() or fingerprint(dll) != fingerprint(build / dll.name):
                tmp = build / (dll.name + ".part")
                shutil.copyfile(dll, tmp)
                tmp.replace(build / dll.name)


def environment(slot, compiler, api):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("PS2_", "GT4_"))}
    env.update(PS2_EE_LIVE="0", PS2_VU_LIVE=str(slot / "vu"), PS2_VU_CXX=str(compiler),
               PS2_VU_LIVE_DRAIN="1", PS2_WHEEL_FFB="off", PS2_WINDOW_TITLE="Tourist Trophy")
    if api == "auto":
        for name in ("api-retry.txt", "api.txt"):
            path = slot / name
            if path.is_file() and (choice := path.read_text().strip()) in ("dx12", "vulkan"):
                api = choice
                break
    if api in ("vulkan", "dx12"):
        env["PS2_GPU_BACKEND"] = api
    elif api == "software":
        env["PS2_GS"] = "cpu"
    return env


def nvidia_dx12_fault(text, exit_code):
    """The driver can fail during enumeration, even when the game would use Intel."""
    if (exit_code not in (0xC0000005, -1073741819) or
            not re.search(rb"^\[crash\] at: nvwgf2umx\.dll\+0x[0-9a-f]+\s*$", text, re.I | re.M) or
            b"[gs] WebGPU unavailable" in text):
        return False
    active = re.search(rb"^\[gpu\] graphics API: (Vulkan|Direct3D 12) ", text, re.M)
    if active:
        return active[1] == b"Direct3D 12"
    return (b"[crash] game: not started yet" in text and
            b"PS2_GPU_BACKEND=vulkan" not in text and b"PS2_GS=cpu" not in text)


def written(log, cache):
    """What a preparation run has written so far: its log, compiler output and vector programs."""
    seen = {}
    for path in [log, *(Path(folder) / name for folder, _, names in os.walk(cache) for name in names)]:
        try:
            info = path.stat()
        except OSError:
            continue  # The compiler removes its work files.
        seen[path] = info.st_size, info.st_mtime_ns
    return seen


def wait_preparation(child, log, cache, look):
    """A slow PC may take as long as it needs. Give up only after an hour without any progress."""
    previous, since = None, time.monotonic()
    while True:
        try:
            return child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        # A race that has all its programs already writes nothing but pictures.
        current = look(), written(log, cache)
        if current != previous:
            previous, since = current, time.monotonic()
        elif time.monotonic() - since >= IDLE_LIMIT:
            raise subprocess.TimeoutExpired(child.args, IDLE_LIMIT)


def compiler_version(compiler):
    return subprocess.check_output([compiler, "--version"], stdin=subprocess.DEVNULL)


def run_guest(slot, command, log, requested, env, cwd, look=None, note=""):
    """Allow one automatic Vulkan launch only before the game and card have started."""
    # A launcher without a console can leave an unusable number as our standard input. Windows then refuses every start
    # that redirects its output (WinError 50 or 6), so every start here names its input.
    def launch(settings):
        with log.open("wb") as stream:
            stream.write(note.encode())
            stream.flush()
            if look:  # a part of the setup: it ends with the setup, and look() tells how far it is
                with together.started(command, cwd=cwd, env=settings, stdout=stream, stderr=subprocess.STDOUT) as child:
                    return subprocess.CompletedProcess(command, wait_preparation(child, log, slot / "vu", look))
            return subprocess.run(command, cwd=cwd, env=settings, stdin=subprocess.DEVNULL, stdout=stream,
                                  stderr=subprocess.STDOUT)

    result = launch(env)
    if (not result.returncode or os.name != "nt" or requested != "auto" or
            env.get("PS2_GPU_BACKEND") == "vulkan"):
        return result
    text = log.read_bytes()
    if (not nvidia_dx12_fault(text, result.returncode) or
            re.findall(rb"^\[crash\] game: ([^\r\n]*)", text, re.M) != [b"not started yet"] or
            re.search(rb"^\[(?:mc|state|pace|ee)\]", text, re.M)):
        return result
    failed = log.with_name(f"{log.stem}-dx12-{uuid.uuid4().hex}.txt")
    log.rename(failed)
    print(f"NVIDIA driver failed before boot. Trying Vulkan once. First log: {failed}", flush=True)
    (slot / "api-retry.txt").write_text("vulkan")
    return launch(dict(env, PS2_GPU_BACKEND="vulkan"))


def device_loss(slot, log, requested, exit_code=None):
    """Choose a retry for the next launch only, including failures during adapter selection."""
    if os.name != "nt" or requested == "software":
        return None
    text = log.read_bytes()
    active = re.search(rb"^\[gpu\] graphics API: (Vulkan|Direct3D 12) ", text, re.M)
    if active and re.search(rb"Error in wgpu\w+: Validation Error\s+Caused by:\s+Parent device is lost\b", text):
        other = "dx12" if active[1] == b"Vulkan" else "vulkan"
        message = f"The graphics device was lost on {active[1].decode()}. "
    elif requested in ("auto", "dx12") and nvidia_dx12_fault(text, exit_code):
        other = "vulkan"
        message = "The NVIDIA graphics driver crashed. "
    else:
        return None
    if requested == "auto":
        # Do not restart a race or record an untested API as a working one.
        (slot / "api.txt").unlink(missing_ok=True)
        (slot / "api-retry.txt").write_text(other)
        return message + f"Auto will try {other} on the next launch."
    return message + f"Try --api {other} on the next launch."


def remember_api(slot, log, requested):
    if os.name != "nt" or requested != "auto":
        return
    text = log.read_bytes()
    preference = slot / "api.txt"
    pending = slot / "api-retry.txt"
    if b"[gs] WebGPU unavailable" in text:
        # A driver change can invalidate a previously working fallback.
        preference.unlink(missing_ok=True)
        pending.unlink(missing_ok=True)
    elif pending.is_file():
        choice = pending.read_text().strip()
        name = {"dx12": b"Direct3D 12", "vulkan": b"Vulkan"}.get(choice)
        if (name and b"[gpu] graphics API: " + name + b" " in text and
                re.search(rb"\[pace\] [1-9]\d* new pictures", text)):
            pending.replace(preference)
    elif b"[gpu] graphics API: Vulkan (Direct3D 12 could not be used" in text:
        preference.write_text("vulkan")
    elif b"[gpu] graphics API: Direct3D 12 (Vulkan could not be used" in text:
        preference.write_text("dx12")


def warm(slot, disc, compiler, api, jobs=2):
    with tempfile.TemporaryDirectory(dir=slot) as temp:
        stage = Path(temp)
        program = program_in(slot / "game")
        shutil.copyfile(slot / "game" / program, stage / program)
        command = [slot / "build" / RUNNER, program, "--disc", disc, video_mode(program), "--game-dir", stage,
                   "--quick-dir", stage, "--no-record", "--misses", "misses.txt"]

        def boot(name, frames, begin, share, inputs=(), **extra):
            log, seen, known, shown = slot / name, stage / f"seen-{name}", {}, 0

            def look():  # minutes pass here on a slow computer; without a sign of life they look like a hang
                nonlocal shown
                if inputs:
                    now, total, text = picture_reached(seen), frames, "Playing the start of a race unseen, picture"
                else:
                    said = log.read_text(errors="replace")
                    asked = re.search(r"^\[vu\] (\d+) vector programs to prepare", said, re.M)
                    total, text = int(asked[1]) if asked else 0, "Preparing the vector programs,"
                    now = min(programs_made(slot / "vu", said, known), total)
                if now > shown:
                    shown = now
                    progress(begin + share * now / total, f"{text} {now} of {total}")
                return shown

            if inputs:
                seen.mkdir()
                extra_arguments = ["--frames-dir", seen, "--frame-every", "100", *presses(inputs)]
            else:
                extra_arguments = []
            # Use any successful fallback from the previous route. VU registration
            # occurs before frame one, so the final reload needs no GPU startup.
            requested = api if inputs else "software"
            settings = environment(slot, compiler, requested)
            settings.update(PS2_VU_LIVE_PRIORITY="normal", PS2_VU_LIVE_JOBS=str(jobs), PS2_VU_LIVE_CHUNK=str(16 * jobs), PS2_PREWARM_STANDARD="0")
            settings.update(extra)
            if settings.get("PS2_GS") == "cpu":
                # Nobody looks. Drawing every picture with the processor takes hours. As in my Wangan Midnight port.
                settings["PS2_TEST_DRAW_EVERY"] = "500"
            try:
                result = run_guest(slot, [*command, "--frames", str(frames), *extra_arguments],
                                   log, requested, settings, stage, look=look)
            except subprocess.TimeoutExpired as error:
                raise RuntimeError(f"Setup made no progress for {error.timeout // 60} minutes during {name}. "
                                   f"Close other heavy applications and run --prepare again. See {log}") from error
            if result.returncode:
                message = device_loss(slot, log, requested, result.returncode)
                if message:
                    raise RuntimeError(f"{message} See {log}")
                result.check_returncode()
            shutil.copyfile(log, stage / "boot.log")
            verify(stage, frames, captures=False)
            remember_api(slot, log, requested)
            return log

        first, route = (5100, (*PAL_TSUKUBA, *PAL_DRIVE)) if program == EUROPE else (4500, LAGUNA)
        # The first race records the game's vector code.
        recorded, prepared = stage / "recorded", stage / "prepared"
        recorded.mkdir()
        prepared.mkdir()
        progress(0.58, "Playing the start of a race unseen")
        log = boot("warm.log", first, 0.58, 0.13, route, PS2_VU_RECORD=str(recorded))
        programs, _ = check_compiler(log.read_text(errors="replace"), slot / "vu", True)
        # Each region's first track and Motegi use different vector programs.
        previous = set((slot / "vu").glob(f"????????-*{LIB}"))
        progress(0.71, "Playing the start of a race at Twin Ring Motegi unseen")
        # The graphics driver keeps the shaders of every resolution from this run. The game itself builds only the chosen one before its first picture.
        log = boot("motegi.log", 6900, 0.71, 0.1, cardless_motegi(program), PS2_PREWARM_STANDARD="1")
        extra, _ = check_compiler(log.read_text(errors="replace"), slot / "vu", False, programs,
                                  expanding_from=previous)
        programs += extra
        # Other tracks, cameras and pages start the same code at other places. Compile them all now, without the graphics card.
        previous = set((slot / "vu").glob(f"????????-*{LIB}"))
        for name, block in vectors.programs(recorded):
            (prepared / name).write_bytes(block)
        progress(0.81, "Preparing the vector programs of the other tracks")
        log = boot("programs.log", 1, 0.81, 0.12, PS2_VU_PREPARE=str(prepared))
        extra, _ = check_compiler(log.read_text(errors="replace"), slot / "vu", False, programs, expanding_from=previous)
        programs += extra
        progress(0.93, "Checking the vector programs")
        reload_log = boot("reload.log", 1, 0.93, 0)
        check_compiler(reload_log.read_text(errors="replace"), slot / "vu", False, programs)
        print(f"Verified reuse of {programs} compiled vector programs", flush=True)


def setup_locked(args):
    base = args.setup_dir
    with tempfile.TemporaryDirectory(dir=base) as temp:
        gt4 = args.gt4 or base / "gt4"
        tool = args.disc_tool or base / TOOL
        if not args.disc_tool and not args.direct:
            if not args.gt4:
                dependency(gt4, "AlexWooz/gt4-staticrecomp", GT4)
            tool = build_disc_tool(gt4, base, args.jobs)
        if not tool.is_file():
            raise RuntimeError("Run --prepare first to install the disc tool")
        compiler = shutil.which(os.environ.get("CXX", "clang++"))
        if not compiler:
            raise RuntimeError("Clang++ is missing; on Windows use LLVM-MinGW")
        compiler = Path(compiler).absolute()
        progress(0.02, "Reading the disc image")
        run(tool, args.disc, temp)
        program = program_in(Path(temp))
        elf = Path(temp) / program
        deps = Path(temp) / DEPENDENCIES
        if not deps.is_file():
            raise RuntimeError("Rebuild tt-disc with dependency tracking before setup")
        # A failed comparison (I/O error, malformed directory or unwritable
        # cache) must never leave a newly published installation. A readable
        # volume with different contents is still allowed.
        args.known_disc = known_disc(base, args.disc, program, not args.direct)
        elf.write_bytes(picture_format.changed(program, elf.read_bytes()))
        key = hashlib.sha256()
        key.update(elf.read_bytes())
        key.update(deps.read_bytes())
        key.update(backend.revision().encode())
        key.update(str(compiler).encode())
        key.update(compiler_version(compiler))
        for path in [ROOT / "tools/translate.py", *(gt4 / "scripts" / s for s in
                     ("ee_entry_ledger.py", "ee_symbols.py", "spec2_entry_seeds.py"))]:
            key.update(path.read_bytes())
        slot = base / key.hexdigest()[:20]
        game = slot / "game"
        if (valid(slot) and program_in(game) == program and (game / program).read_bytes() == elf.read_bytes()
                and (game / DEPENDENCIES).read_bytes() == deps.read_bytes()):
            print("Reusing verified EE build and warmed VU cache", flush=True)
            return slot, compiler
        (slot / "ready.json").unlink(missing_ok=True)
        if args.direct:
            raise RuntimeError("Setup missing or incomplete; run --prepare to repair it")
        game.mkdir(parents=True, exist_ok=True)
        elf.replace(game / program)
        deps.replace(game / DEPENDENCIES)
        src = base / ("src-" + backend.revision()[:12])
        downloads = base / "downloads"
        progress(0.03, "Preparing the runtime")
        backend.prepare(src, downloads)
        compile_runner(src, gt4, slot, compiler, args.jobs)
        # Never load partially written or corrupt libraries while repairing.
        if (slot / "vu").exists():
            (slot / "vu").rename(slot / ("vu-incomplete-" + uuid.uuid4().hex))
        warm(slot, args.disc, compiler, args.api, args.jobs)
        publish(slot)
        return slot, compiler


def quick_directory(data, program):
    # The folders of 1.0: its quick saves stay loadable, the profile of ps2nr reads their SIO2 and SPU2 layout.
    return data / program if program == EUROPE else data


def check_game_exit(log, frames):
    """The runner can return zero after a fatal EE halt, even in an unlimited session."""
    normal = {b"window closed", b"quit from the quick menu", b"Exit"}
    if frames is not None:
        normal = {b"frame limit reached"}
    stopped = False
    with log.open("rb") as stream:
        for line in stream:
            if line.startswith(b"[ee] halted: "):
                if line.removeprefix(b"[ee] halted: ").rstrip(b"\r\n") not in normal:
                    raise RuntimeError(f"The game stopped unexpectedly. See {log}")
            elif line.startswith(b"[ee] stopped after "):
                stop = re.fullmatch(rb"\[ee\] stopped after (\d+) frames, \d+ cycles: (.+)", line.rstrip(b"\r\n"))
                if (stopped or not stop or stop[2] not in normal or
                        (frames is not None and stop[1] != str(frames).encode())):
                    raise RuntimeError(f"The game stopped unexpectedly. See {log}")
                stopped = True
    if not stopped:
        raise RuntimeError(f"The game did not report a complete shutdown. See {log}")


def play(args, slot, compiler):
    data = args.data_dir
    (data / "logs").mkdir(parents=True, exist_ok=True)
    env = environment(slot, compiler, args.api)
    env.update(PS2_PAD_PROFILE=args.controls, PS2_NO_LOG_COPY="1")
    if args.size:
        env["PS2_WINDOW_SIZE"] = args.size
    set_scale(env, args.scale, args.fullscreen)
    if args.quick_start:
        env["PS2_PREWARM_STANDARD"] = "0"
    set_vsync(env, args.vsync)
    if args.presentation == "sdl":
        env["PS2_SDL_RENDERER"] = "1"
    program = program_in(slot / "game")
    quick = quick_directory(data, program)
    quick.mkdir(exist_ok=True)
    # Keep region-specific quick states apart, but share keys and wheel calibration.
    env["PS2_KEYS"] = str(data / "keys.ini")
    command = [slot / "build" / RUNNER, program, "--disc", args.disc, video_mode(program),
               "--game-dir", data, "--quick-dir", quick, "--fullscreen" if args.fullscreen else "--window"]
    if args.widescreen:
        command.append("--widescreen")
    if not args.no_card:
        card = "TouristTrophy-PAL.ps2" if program == EUROPE else "TouristTrophy.ps2"
        if card_in_use(data / card):
            raise AlreadyRunning
        command.extend(["--memcard", data / card])
    if args.frames:
        command.extend(["--frames", str(args.frames), "--no-record"])
    log = data / "logs" / (time.strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}.log")
    print(f"Session log: {log}", flush=True)
    contents = {None: "not compared yet", True: "as on the known disc", False: "differ from the known disc"}
    result = run_guest(slot, command, log, args.api, env, slot / "game",
                       note=f"[setup] disc contents: {contents[args.known_disc]}\n")
    together.let_go()
    if result.returncode:
        message = device_loss(slot, log, args.api, result.returncode)
        if message:
            raise RuntimeError(f"{message} See {log}")
        result.check_returncode()
    check_game_exit(log, args.frames)
    remember_api(slot, log, args.api)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--disc", type=Path, required=True)
    p.add_argument("--data-dir", type=Path, default=Path(os.environ.get("TT_DATA", ROOT / "local/player")))
    p.add_argument("--setup-dir", type=Path)
    p.add_argument("--gt4", type=Path)
    p.add_argument("--disc-tool", type=Path)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--prepare", action="store_true")
    mode.add_argument("--direct", action="store_true")
    p.add_argument("--jobs", type=int, default=min(6, os.cpu_count() or 1))
    p.add_argument("--api", choices=("auto", "vulkan", "dx12", "software"), default="auto")
    p.add_argument("--presentation", choices=("standard", "sdl"), default="standard")
    p.add_argument("--quick-start", action="store_true",
                   help="Defer unused 1x–4x shaders until the first manual resolution change")
    p.add_argument("--controls", "--controller-layout", choices=("classic", "racing-triggers", "wheel"),
                   default="classic")
    p.add_argument("--scale", "--render-scale", choices=("auto", "1", "2", "3", "4", "6", "8", *LOW_SPEC))
    p.add_argument("--size", "--window-size", help="window width x height, e.g. 2560x1440")
    p.add_argument("--fullscreen", action="store_true")
    p.add_argument("--widescreen", action="store_true")
    p.add_argument("--vsync", choices=("on", "off"))
    p.add_argument("--no-card", action="store_true")
    p.add_argument("--frames", type=int)
    args = p.parse_args()
    if args.jobs < 1 or (args.frames is not None and args.frames < 1):
        p.error("Expected positive jobs and frame limit")
    if args.size:
        match = re.fullmatch(r"(\d{3,4})x(\d{3,4})", args.size)
        if not match or not (320 <= int(match[1]) <= 7680 and 240 <= int(match[2]) <= 4320):
            p.error("Invalid window size")
    args.disc = args.disc.resolve(strict=True)
    args.data_dir = args.data_dir.resolve()
    args.setup_dir = (args.setup_dir or args.data_dir / "cache/setup").resolve()
    if args.gt4:
        args.gt4 = args.gt4.resolve()
    if args.disc_tool:
        args.disc_tool = args.disc_tool.resolve()
    # The VU worker removes interrupted work directories on startup. A second
    # launch must not remove the first one's pending jobs or relink its runner.
    with locked(args.setup_dir) as playing:
        slot, compiler = setup_locked(args)
        if args.known_disc is False:
            print(DAMAGED, flush=True)
        elif args.known_disc:
            print("The game data on the disc image is complete and unchanged", flush=True)
        if not args.prepare:
            playing()
            play(args, slot, compiler)


if __name__ == "__main__":
    try:
        main()
    except AlreadyRunning as error:
        print(f"Tourist Trophy: {error}", file=sys.stderr)
        sys.exit(3)
    except (RuntimeError, OSError, subprocess.SubprocessError) as error:
        sys.exit(f"Tourist Trophy: {error}")
