"""Exercise API recovery, F1 and scale failures on a private Windows Laguna Seca state."""
import argparse
from array import array
import math
from pathlib import Path
import shutil
import subprocess
import tempfile
import wave

from desktop import PROGRAM, environment, remember_api
from routes import set_vsync
from probe import verify


def check_gain(slot):
    """Same race and input; after closing F1 the last second has settled."""
    for db in (0, 3, 6, 9, 12):
        with wave.open(str(slot / f"headroom-{db}/chip.wav"), "rb") as wav:
            if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (48000, 2, 2):
                raise RuntimeError("Unexpected SPU2 format")
            samples = array("h", wav.readframes(wav.getnframes()))
        if len(samples) != 624000:
            raise RuntimeError("Expected 390 NTSC refreshes of stereo audio")
        rms = math.sqrt(sum(x*x for x in samples[-96000:]) / 96000)
        if not db:
            initial, reference = samples[:20000], rms
        if not rms or not reference or samples[:20000] != initial:
            raise RuntimeError("Silent tail or changed sound before the menu opened")
        measured = 20 * math.log10(reference / rms)
        if abs(measured - db) > 0.02:
            raise RuntimeError(f"Expected {db} dB attenuation, got {measured:.3f}")
        print(f"Headroom {db}: measured {measured:.3f} dB")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runner", type=Path)
    parser.add_argument("disc", type=Path)
    parser.add_argument("game", type=Path)
    parser.add_argument("state", type=Path, help="1x Laguna Seca checkpoint at frame 4050")
    parser.add_argument("cache", type=Path, help="warm VU cache to copy")
    parser.add_argument("--only", nargs="+", choices=("api", "menu", "faults", "scales", "vsync", "audio"))
    args = parser.parse_args()
    compiler = shutil.which("clang++")
    if not compiler:
        parser.error("Add LLVM-MinGW to PATH")
    slot = Path(tempfile.mkdtemp(prefix="video-", dir=args.game.resolve()))
    print(slot, flush=True)
    shutil.copytree(args.cache, slot / "vu", ignore=shutil.ignore_patterns("work-*"))
    groups = args.only or ("api", "menu", "faults", "scales", "vsync", "audio")

    def check(name, scale, expected, *markers, api="vulkan", menu=(), vsync=None, **options):
        stage = slot / name
        stage.mkdir()
        shutil.copyfile(args.game / PROGRAM, stage / PROGRAM)
        env = environment(slot, compiler, api)
        set_vsync(env, vsync)
        env.update(PS2_SCALE=str(scale), PS2_WINDOW_SIZE="1280x720", PS2_PREWARM_STANDARD="0",
                   PS2_PREWARM_ULTRA="0", PS2_NO_LOG_COPY="1", **options)
        if menu:
            steps = ["4051 plug 0"] + [f"{4070 + i * 18} button 0 {key} 6"
                                      for i, key in enumerate(("guide", *menu, "b"))]
            pad = stage / "pad.txt"
            pad.write_text("\n".join(steps) + "\n")
            env["PS2_PAD_SCRIPT"] = str(pad)
            markers += ("[menu] the quick menu closes",)
        keys = stage / "keys.ini"
        keys.write_text("cross = Space, P\nlook = soft\nsharp_2d = soft\nscale = 3\n")
        end = 4440 if name.startswith("headroom-") else 4200
        command = [args.runner.resolve(), PROGRAM, "--disc", args.disc.resolve(), "--ntsc", "--window",
                   "--load-state", args.state.resolve(), "--game-dir", stage, "--quick-dir", stage,
                   "--frames", str(end), "--frame-every", "60", "--frames-dir", ".", "--no-record",
                   "--misses", "misses.txt", "--press", "4120:cross:60"]
        log = stage / "boot.log"
        with log.open("wb") as stream:
            subprocess.run(command, cwd=stage, env=env, stdout=stream, stderr=subprocess.STDOUT,
                           timeout=600, check=True)
        verify(stage, end)
        text = log.read_text(errors="replace")
        for marker in ("[state] loaded frame 4050", f"[video] render {expected}x", *markers):
            if marker not in text:
                raise RuntimeError(f"{name}: missing {marker}, see {log}")
        if "[gs] WebGPU unavailable" in text:
            raise RuntimeError(f"Unexpected CPU fallback: {log}")
        with (stage / f"frame_{end:05d}.ppm").open("rb") as frame:
            if frame.readline() != b"P6\n" or frame.readline().split() != [
                    str(n * expected).encode() for n in (640, 448)]:
                raise RuntimeError(f"Incorrect final resolution: {stage}")
        remember_api(slot, log, api)
        print(name, "passed", flush=True)
        return keys.read_text()

    if "vsync" in groups:
        for value, flag, mode in (("on", 1, "Fifo"), ("off", 0, "Immediate")):
            check(f"sdl-{value}", 1, 1, "[window] SDL driver", f"vsync flag {flag}",
                  PS2_SDL_RENDERER="1", vsync=value)
            check(f"standard-{value}", 1, 1, f"presenting with {mode} ", vsync=value)
    if "api" in groups:
        missing = str(slot / "missing-icd.json")
        check("fallback", 4, 4, "Direct3D 12 (Vulkan could not be used", api="auto",
              VK_DRIVER_FILES=missing, VK_ICD_FILENAMES=missing)
        forced = "Direct3D 12 (asked for by PS2_GPU_BACKEND)"
        check("remembered", 1, 1, forced, api="auto")
        check("override", 1, 1, "Vulkan (asked for by PS2_GPU_BACKEND)")
        check("after-override", 1, 1, forced, api="auto")
    scale_row = ("dpdown",) * 4
    if "menu" in groups:
        check("switch", 1, 2, "resolution scale switched to 2x", menu=(*scale_row, "dpright"))
        keys = check("reset", 1, 1, menu=(*scale_row, "dpdown", "dpdown", "a", "a"))
        for line in ("cross = Space, P", "scale = 3", "look = sharp_edges", "sharp_2d = sharp"):
            if line not in keys.splitlines():
                raise RuntimeError(f"Reset lost {line}: {keys!r}")
    if "faults" in groups:
        # 1x -> 8x -> 6x, applying the final choice only when the menu closes.
        menu = (*scale_row, "dpleft", "dpleft")
        check("allocation", 6, 1, "6x buffer reservation failed", "falling back to 1x",
              PS2_TEST_REJECT_ULTRA="1")
        check("pipeline", 6, 1, "startup pipeline rollback to 1x", PS2_TEST_REJECT_PIPELINE="1")
        check("live-allocation", 1, 1, "6x buffer reservation failed", "retained previous scale 1x",
              menu=menu, PS2_TEST_REJECT_ULTRA="1")
        check("live-pipeline", 1, 1, "pipeline rollback to 1x", menu=menu, PS2_TEST_REJECT_PIPELINE="1")
    if "scales" in groups:
        for scale in (3, 4, 6, 8):
            check(f"fixed-{scale}", scale, scale)
    if "audio" in groups:
        for steps in range(1, 6):
            db = steps * 3 % 15
            keys = check(f"headroom-{db}", 1, 1, menu=("dpdown",)*8 + ("dpright",)*steps,
                         PS2_DUMP_AUDIO="chip.wav")
            for line in ("cross = Space, P", "look = soft", f"mix_headroom_db = {db}"):
                if line not in keys.splitlines():
                    raise RuntimeError(f"Incorrect saved mix or changed controls: {keys!r}")
        check_gain(slot)


if __name__ == "__main__":
    main()
