"""Prepare and run Tourist Trophy locally with SDL2, WebGPU and a private card."""
import argparse
from contextlib import contextmanager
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
from probe import LIB, check_compiler, compiled_batches, verify
from routes import LAGUNA, LOW_SPEC, PAL_DRIVE, PAL_TSUKUBA, cardless_motegi, presses, set_scale, set_vsync
from translate import EUROPE, USA, fingerprint, program_in, video_mode


PROGRAM = USA
RUNNER = "ps2run" + EXE
TOOL = "tt-disc" + EXE
DEPENDENCIES = "dependencies.sha256"


def preparation_logs(directory):
    """Only warm-up activity can extend a competing Windows launch."""
    snapshot = {}
    for slot in directory.iterdir():
        if not re.fullmatch(r"[0-9a-f]{20}", slot.name) or not slot.is_dir():
            continue
        for name in ("warm.log", "motegi.log", "reload.log"):
            path = slot / name
            try:
                info = path.stat()
            except FileNotFoundError:
                continue
            snapshot[path] = info.st_size, info.st_mtime_ns
    return snapshot


def wait_windows(directory, acquire):
    # The same lock protects gameplay. Keep the 30-minute limit for an
    # idle owner, but allow a full route after evidence of setup progress.
    start = time.monotonic()
    deadline = start + 1800
    previous = None
    while True:
        try:
            acquire()
            return
        except PermissionError:
            pass
        if previous is None:
            print("Waiting for another Tourist Trophy setup or session to finish.", flush=True)
            previous = preparation_logs(directory)
        now = time.monotonic()
        if now >= deadline:
            current = preparation_logs(directory)
            if now >= start + 10800 or not any(previous.get(p) != value for p, value in current.items()):
                raise TimeoutError("Another setup or game session is still running")
            previous = current
            deadline = min(start + 10800, now + 3600)
            print("Preparation is progressing. Still waiting for the setup lock.", flush=True)
        time.sleep(0.5)


@contextmanager
def locked(directory):
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "setup.lock").open("a+b") as handle:
        if os.name == "nt":
            import msvcrt
            def acquire():
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            wait_windows(directory, acquire)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX)
        yield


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


def compile_runner(src, gt4, slot, compiler, jobs):
    build = slot / "build"
    game = slot / "game"
    configure = ["cmake", "-S", src, "-B", build, "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release",
                 f"-DCMAKE_CXX_COMPILER={compiler}", "-DCMAKE_CXX_FLAGS=-ffp-contract=off",
                 "-DCMAKE_REQUIRE_FIND_PACKAGE_SDL2=ON"]
    make = ["cmake", "--build", build, "-j", str(jobs), "--target"]
    if (build / "CMakeCache.txt").exists() and not (build / "build.ninja").exists():
        # A failed compiler probe leaves an empty compiler ID cached.
        (build / "CMakeCache.txt").unlink()
    run(*configure, "-DPS2_GENERATED=")
    run(*make, "eerecomp")
    translator = build / ("eerecomp" + EXE)
    # Validate in a fresh directory, then replace only changed generated inputs.
    # Ninja can reuse all unaffected objects after a partial checkout or repair.
    with tempfile.TemporaryDirectory(dir=slot) as temp:
        stage = Path(temp)
        program = program_in(game)
        shutil.copyfile(game / program, stage / program)
        run(sys.executable, "-B", ROOT / "tools/translate.py", gt4, translator, stage, "--desktop")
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
    run(*make, "ps2run")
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


def wait_first_track(child, log):
    """Keep an active first-track compilation alive for at most one extra interval."""
    try:
        return child.wait(timeout=1800)
    except subprocess.TimeoutExpired:
        # A stale cache or an incomplete compiler message cannot renew the wait.
        batches = compiled_batches(log.read_bytes().decode("ascii", errors="replace"))
        if not batches or not 1200 <= float(batches[-1][0]) <= 1800:
            raise
    print("Recent vector compilation. Allowing another 30 minutes for the first track.", flush=True)
    try:
        return child.wait(timeout=1800)
    except subprocess.TimeoutExpired as error:
        raise subprocess.TimeoutExpired(error.cmd, 3600) from error


def run_guest(slot, command, log, requested, env, cwd, timeout=None):
    """Allow one automatic Vulkan launch only before the game and card have started."""
    def launch(settings):
        with log.open("wb") as stream:
            if log == slot / "warm.log" and timeout == 1800:
                with subprocess.Popen(command, cwd=cwd, env=settings, stdout=stream, stderr=subprocess.STDOUT) as child:
                    try:
                        return subprocess.CompletedProcess(command, wait_first_track(child, log))
                    except BaseException:
                        child.kill()
                        raise
            return subprocess.run(command, cwd=cwd, env=settings, stdout=stream,
                                  stderr=subprocess.STDOUT, timeout=timeout)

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


def warm(slot, disc, compiler, api):
    with tempfile.TemporaryDirectory(dir=slot) as temp:
        stage = Path(temp)
        program = program_in(slot / "game")
        shutil.copyfile(slot / "game" / program, stage / program)
        command = [slot / "build" / RUNNER, program, "--disc", disc, video_mode(program), "--game-dir", stage,
                   "--quick-dir", stage, "--no-record", "--misses", "misses.txt"]

        def boot(name, frames, inputs=(), *, timeout=1800):
            # Use any successful fallback from the previous route. VU registration
            # occurs before frame one, so the final reload needs no GPU startup.
            requested = api if inputs else "software"
            settings = environment(slot, compiler, requested)
            settings.update(PS2_VU_LIVE_PRIORITY="normal", PS2_VU_LIVE_JOBS="2", PS2_PREWARM_STANDARD="0")
            log = slot / name
            try:
                result = run_guest(slot, [*command, "--frames", str(frames), *presses(inputs)],
                                   log, requested, settings, stage, timeout=timeout)
            except subprocess.TimeoutExpired as error:
                raise RuntimeError(f"Setup timed out after {error.timeout} seconds during {name}. "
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
        started = time.monotonic()
        log = boot("warm.log", first, route)
        elapsed = time.monotonic() - started
        programs, _ = check_compiler(log.read_text(errors="replace"), slot / "vu", True)
        # Each region's first track and Motegi use different vector programs.
        previous = set((slot / "vu").glob(f"????????-*{LIB}"))
        # Software GS under load took 1,204 s for 4,500 frames. At that
        # rate the longer race would exceed the original 1,800 s deadline.
        # Allow twice the measured time per frame, bounded to 30–60 minutes.
        timeout = min(3600, max(1800, round(2 * elapsed * 6900 / first)))
        print(f"Preparing Twin Ring Motegi (timeout: {timeout} s)", flush=True)
        log = boot("motegi.log", 6900, cardless_motegi(program), timeout=timeout)
        extra, _ = check_compiler(log.read_text(errors="replace"), slot / "vu", False, programs,
                                  expanding_from=previous)
        programs += extra
        reload_log = boot("reload.log", 1)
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
        run(tool, args.disc, temp)
        program = program_in(Path(temp))
        elf = Path(temp) / program
        deps = Path(temp) / DEPENDENCIES
        if not deps.is_file():
            raise RuntimeError("Rebuild tt-disc with dependency tracking before setup")
        key = hashlib.sha256()
        key.update(elf.read_bytes())
        key.update(deps.read_bytes())
        key.update(backend.revision().encode())
        key.update(str(compiler).encode())
        key.update(subprocess.check_output([compiler, "--version"]))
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
        backend.prepare(src, downloads)
        compile_runner(src, gt4, slot, compiler, args.jobs)
        # Never load partially written or corrupt libraries while repairing.
        if (slot / "vu").exists():
            (slot / "vu").rename(slot / ("vu-incomplete-" + uuid.uuid4().hex))
        warm(slot, args.disc, compiler, args.api)
        publish(slot)
        return slot, compiler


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
    quick = data / program if program == EUROPE else data
    quick.mkdir(exist_ok=True)
    # Keep region-specific quick states apart, but share keys and wheel calibration.
    env["PS2_KEYS"] = str(data / "keys.ini")
    command = [slot / "build" / RUNNER, program, "--disc", args.disc, video_mode(program),
               "--game-dir", data, "--quick-dir", quick, "--fullscreen" if args.fullscreen else "--window"]
    if args.widescreen:
        command.append("--widescreen")
    if not args.no_card:
        card = "TouristTrophy-PAL.ps2" if program == EUROPE else "TouristTrophy.ps2"
        command.extend(["--memcard", data / card])
    if args.frames:
        command.extend(["--frames", str(args.frames), "--no-record"])
    log = data / "logs" / (time.strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}.log")
    print(f"Session log: {log}", flush=True)
    result = run_guest(slot, command, log, args.api, env, slot / "game")
    if result.returncode:
        message = device_loss(slot, log, args.api, result.returncode)
        if message:
            raise RuntimeError(f"{message} See {log}")
        result.check_returncode()
    if args.frames and not re.search(rb"\[ee\] stopped after %d frames, \d+ cycles: frame limit reached" %
                                     args.frames, log.read_bytes()):
        raise RuntimeError(f"Unexpected stop; see {log}")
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
    with locked(args.setup_dir):
        slot, compiler = setup_locked(args)
        if not args.prepare:
            play(args, slot, compiler)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, subprocess.SubprocessError) as error:
        sys.exit(f"Tourist Trophy: {error}")
