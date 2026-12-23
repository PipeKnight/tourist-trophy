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
from probe import LIB, check_compiler, verify
from routes import LAGUNA, LOW_SPEC, presses, set_scale, set_vsync
from translate import fingerprint


PROGRAM = "SCUS_975.02"
RUNNER = "ps2run" + EXE
TOOL = "tt-disc" + EXE
DEPENDENCIES = "dependencies.sha256"


@contextmanager
def locked(directory):
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "setup.lock").open("a+b") as handle:
        if os.name == "nt":
            import msvcrt
            deadline = time.monotonic() + 1800
            while True:
                try:
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except PermissionError:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("Another setup is still running")
                    time.sleep(0.5)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def valid(slot):
    try:
        receipt = json.loads((slot / "ready.json").read_text())
        required = {f"build/{RUNNER}", f"game/{PROGRAM}", "game/translation.json",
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
    files = [build / RUNNER, game / PROGRAM, game / DEPENDENCIES, game / "entries.txt", game / "translation.json",
             *(game / "generated").iterdir(), *libs]
    if os.name == "nt":
        files.extend(build.glob("*.dll"))
    if not all(p.is_file() and p.stat().st_size for p in files):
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
        shutil.copyfile(game / PROGRAM, stage / PROGRAM)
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
    if api == "auto" and (slot / "api.txt").is_file():
        api = (slot / "api.txt").read_text().strip()
    if api in ("vulkan", "dx12"):
        env["PS2_GPU_BACKEND"] = api
    elif api == "software":
        env["PS2_GS"] = "cpu"
    return env


def remember_api(slot, log, requested):
    if os.name != "nt" or requested != "auto":
        return
    text = log.read_bytes()
    preference = slot / "api.txt"
    if b"[gs] WebGPU unavailable" in text:
        # A driver change can invalidate a previously working fallback.
        preference.unlink(missing_ok=True)
    elif b"[gpu] graphics API: Vulkan (Direct3D 12 could not be used" in text:
        preference.write_text("vulkan")
    elif b"[gpu] graphics API: Direct3D 12 (Vulkan could not be used" in text:
        preference.write_text("dx12")


def warm(slot, disc, compiler, api):
    env = environment(slot, compiler, api)
    env.update(PS2_VU_LIVE_PRIORITY="normal", PS2_VU_LIVE_JOBS="2", PS2_PREWARM_STANDARD="0")
    with tempfile.TemporaryDirectory(dir=slot) as temp:
        stage = Path(temp)
        shutil.copyfile(slot / "game" / PROGRAM, stage / PROGRAM)
        command = [slot / "build" / RUNNER, PROGRAM, "--disc", disc, "--ntsc", "--game-dir", stage,
                   "--quick-dir", stage, "--no-record", "--misses", "misses.txt"]

        def boot(name, frames, settings, inputs=()):
            log = slot / name
            with log.open("wb") as stream:
                subprocess.run([*command, "--frames", str(frames), *presses(inputs)], cwd=stage,
                               env=settings, stdout=stream, stderr=subprocess.STDOUT, check=True, timeout=1800)
            shutil.copyfile(log, stage / "boot.log")
            verify(stage, frames, captures=False)
            return log

        log = boot("warm.log", 4500, env, LAGUNA)
        remember_api(slot, log, api)
        programs, _ = check_compiler(log.read_text(errors="replace"), slot / "vu", True)
        # A fresh process must load every finished batch before writing ready.json.
        # VU registration happens before the first frame; avoid a second GPU startup.
        reload_log = boot("reload.log", 1, environment(slot, compiler, "software"))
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
            tool = build_disc_tool(gt4, base)
        if not tool.is_file():
            raise RuntimeError("Run --prepare first to install the disc tool")
        compiler = shutil.which(os.environ.get("CXX", "clang++"))
        if not compiler:
            raise RuntimeError("Clang++ is missing; on Windows use LLVM-MinGW")
        compiler = Path(compiler).absolute()
        run(tool, args.disc, temp)
        elf = Path(temp) / PROGRAM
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
        if (valid(slot) and (game / PROGRAM).read_bytes() == elf.read_bytes()
                and (game / DEPENDENCIES).read_bytes() == deps.read_bytes()):
            print("Reusing verified EE build and warmed VU cache", flush=True)
            return slot, compiler
        (slot / "ready.json").unlink(missing_ok=True)
        if args.direct:
            raise RuntimeError("Setup missing or incomplete; run --prepare to repair it")
        game.mkdir(parents=True, exist_ok=True)
        elf.replace(game / PROGRAM)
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
    command = [slot / "build" / RUNNER, PROGRAM, "--disc", args.disc, "--ntsc",
               "--game-dir", data, "--quick-dir", data, "--fullscreen" if args.fullscreen else "--window"]
    if args.widescreen:
        command.append("--widescreen")
    if not args.no_card:
        command.extend(["--memcard", data / "TouristTrophy.ps2"])
    if args.frames:
        command.extend(["--frames", str(args.frames), "--no-record"])
    log = data / "logs" / (time.strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}.log")
    print(f"Session log: {log}", flush=True)
    with log.open("wb") as stream:
        subprocess.run(command, env=env, cwd=slot / "game", stdout=stream, stderr=subprocess.STDOUT,
                       check=True)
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
