"""Exercise API recovery, F1 and scale failures on a private Windows race state."""
import argparse
from array import array
import math
from pathlib import Path
import shutil
import subprocess
import tempfile

from check_timing import check_adapter, checkpoint_version
from desktop import EUROPE, device_loss, environment, program_in, remember_api, video_mode
from field_audio import active_tail, chip, field_offsets
from routes import set_vsync, timing
from probe import verify


V13_SWITCH_PCM = {}


def menu_audio(folder, first, pal, version):
    """Measure all 390 fields of the ride, excluding time spent inside F1."""
    data = chip(folder)
    if version == 13:
        with (folder / "pushes.txt").open() as events:
            offsets = field_offsets(events, data, first=first, last=first+390)
        active_tail(data, offsets, start=first, last=first+390, pal=pal)
        return data, offsets
    if len(data) != 4*390*(960 if pal else 800):
        raise RuntimeError("Expected 390 refreshes of stereo audio")
    return data, None


def check_gain(slot, first, pal, version):
    """Same race and input; after closing F1 the last second has settled."""
    for db in (0, 3, 6, 9, 12):
        data, offsets = menu_audio(slot / f"headroom-{db}", first, pal, version)
        samples = array("h", data)
        rms = math.sqrt(sum(x*x for x in samples[-96000:]) / 96000)
        if not db:
            initial, reference, boundaries = samples[:20000], rms, offsets
        if offsets != boundaries:
            raise RuntimeError("Headroom changed the SPU2 batch boundaries")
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
    parser.add_argument("state", type=Path, help="1x USA Laguna at 4050 or PAL Tsukuba at 4290")
    parser.add_argument("cache", type=Path, help="warm VU cache to copy")
    parser.add_argument("--intel-dx12", action="store_true",
                        help="verify the initial state upload and live F1 switch on integrated Intel DX12")
    parser.add_argument("--only", nargs="+", choices=("api", "menu", "faults", "scales", "vsync", "audio", "switch-audio"))
    args = parser.parse_args()
    if args.intel_dx12 and (not args.only or set(args.only) - {"menu", "switch-audio"}):
        parser.error("--intel-dx12 requires --only menu and/or switch-audio")
    version = checkpoint_version(args.state)
    program = program_in(args.game)
    pal = program == EUROPE
    first, height = (4290, 512) if pal else (4050, 448)
    samples = (first + 30, first + 90, first + 150)
    compiler = shutil.which("clang++")
    if not compiler:
        parser.error("Add LLVM-MinGW to PATH")
    slot = Path(tempfile.mkdtemp(prefix="video-", dir=args.game.resolve()))
    print(slot, flush=True)
    shutil.copytree(args.cache, slot / "vu", ignore=shutil.ignore_patterns("work-*"))
    groups = args.only or ("api", "menu", "faults", "scales", "vsync", "audio", "switch-audio")

    def check(name, scale, expected, *markers, api="vulkan", menu=(), vsync=None, **options):
        stage = slot / name
        stage.mkdir()
        shutil.copyfile(args.game / program, stage / program)
        if args.intel_dx12:
            api = "dx12"
            options["PS2_GPU_LOW_POWER"] = "1"
        env = environment(slot, compiler, api)
        set_vsync(env, vsync)
        env.update(PS2_SCALE=str(scale), PS2_WINDOW_SIZE="1280x720", PS2_PREWARM_STANDARD="0",
                   PS2_PREWARM_ULTRA="0", PS2_NO_LOG_COPY="1", **options)
        if menu:
            steps = [f"{first + 1} plug 0"] + [
                f"{first + 20 + i * 18} button 0 {key} 6" for i, key in enumerate(("guide", *menu, "b"))]
            pad = stage / "pad.txt"
            pad.write_text("\n".join(steps) + "\n")
            env["PS2_PAD_SCRIPT"] = str(pad)
            markers += ("[menu] the quick menu closes",)
        keys = stage / "keys.ini"
        keys.write_text("cross = Space, P\nlook = soft\nsharp_2d = soft\nscale = 3\n")
        timed = name == "switch-audio"
        end = first + (390 if timed or name.startswith("headroom-") else 150)
        command = [args.runner.resolve(), program, "--disc", args.disc.resolve(), video_mode(program), "--window",
                   "--load-state", args.state.resolve(), "--game-dir", stage, "--quick-dir", stage,
                   "--frames", str(end), "--no-record",
                   "--misses", "misses.txt", "--press", f"{first + 70}:cross:60"]
        if timed:
            env.update(PS2_FRAME_LOG="frames.txt", PS2_PRESENT_TRACE="presents.txt",
                       PS2_DUMP_AUDIO="chip.wav", PS2_AUDIO_DUMP="mixed.wav", PS2_AUDIO_HEARD="heard.wav")
        else:
            command.extend(["--frame-every", "60", "--frames-dir", "."])
        if version == 13 and "PS2_DUMP_AUDIO" in env:
            env["PS2_AUDIO_PUSHLOG"] = "pushes.txt"
        log = stage / "boot.log"
        with log.open("wb") as stream:
            subprocess.run(command, cwd=stage, env=env, stdout=stream, stderr=subprocess.STDOUT,
                           timeout=600, check=True)
        verify(stage, end, captures=not timed)
        text = log.read_text(errors="replace")
        for marker in (f"[state] loaded frame {first}", f"[video] render {expected}x", *markers):
            if marker not in text:
                raise RuntimeError(f"{name}: missing {marker}, see {log}")
        if "[gs] WebGPU unavailable" in text:
            raise RuntimeError(f"Unexpected CPU fallback: {log}")
        if args.intel_dx12:
            check_adapter(text, api, "Intel")
            if text.count("Submitted initial Intel DX12 state uploads before play") != 1:
                raise RuntimeError(f"Expected one state upload at startup only: {log}")
        if timed:
            stats = timing(stage)
            pcm = ("25aff81230d6b400ce7f2c0ae9fce61f0cc97d8c6e2cd422694301c54eb8bbf1" if pal else
                   "387df0193a40621391e146ed644d8c4e8e9fc1f15ae8c3c204e90ee5fd3ac192")
            if version == 12:
                pcm = ("af2af22ec6491b3ac13dc648863dbdb45dae1766fd9e24d74c9f206ff1c31f44" if pal else
                       "3465e3cbe9e1e42548cfb299087fbcfd67c1b14166df935b13c68bee8b8f62bc")
            elif version == 13:
                pcm = V13_SWITCH_PCM.get(program)
            data, _ = menu_audio(stage, first, pal, version)
            duration = len(data) / (4*48000)
            # F1 deliberately stops the guest while the player selects a scale.
            # The audio queue must survive that pause and the shader build.
            if (stats["underruns"] or stats["drops"] or stats["discarded_s"] or
                    stats["chip_s"] != round(duration, 4) or stats["consumed_s"] is None or
                    stats["consumed_s"] < duration - 0.25 or
                    stats["pictures"] != 390 or stats["presents"] != 390 or
                    "[gpu] prepared 2x programs" in text or
                    text.index("resolution scale switched to 2x") > text.index("[menu] the quick menu closes")):
                raise RuntimeError(f"Live resolution switch interrupted playback or ran outside F1: {log}")
            if pcm is None or stats["chip_sha256"] != pcm:
                raise RuntimeError(f"Unverified switch audio for {program} v{version}: {stats['chip_sha256']}")
        else:
            with (stage / f"frame_{end:05d}.ppm").open("rb") as frame:
                if frame.readline() != b"P6\n" or frame.readline().split() != [
                        str(n * expected).encode() for n in (640, height)]:
                    raise RuntimeError(f"Incorrect final resolution: {stage}")
        remember_api(slot, log, api)
        print(name, "passed", flush=True)
        return keys.read_text()

    if "vsync" in groups:
        for value, flag, mode in (("on", 1, "Fifo"), ("off", 0, "Immediate")):
            check(f"sdl-{value}", 1, 1, "[window] SDL driver", f"vsync flag {flag}",
                  PS2_SDL_RENDERER="1", vsync=value)
            check(f"standard-{value}", 1, 1, f"presenting with {mode} ", vsync=value)
        # Compare guest captures, independently of how often the presenter
        # returns. A correct swap mode alone does not establish game progress.
        pictures = {tuple((slot / f"{presenter}-{value}" / f"frame_{frame:05d}.ppm").read_bytes()
                          for frame in samples)
                    for presenter in ("standard", "sdl") for value in ("on", "off")}
        if len(pictures) != 1 or len(set(pictures.pop())) != 3:
            raise RuntimeError(f"VSync or presenter changed the ride, or the picture froze: {slot}")
    if "api" in groups:
        missing = str(slot / "missing-icd.json")
        check("fallback", 4, 4, "Direct3D 12 (Vulkan could not be used", api="auto",
              VK_DRIVER_FILES=missing, VK_ICD_FILENAMES=missing)
        forced = "Direct3D 12 (asked for by PS2_GPU_BACKEND)"
        check("remembered", 1, 1, forced, api="auto")
        check("override", 1, 1, "Vulkan (asked for by PS2_GPU_BACKEND)")
        check("after-override", 1, 1, forced, api="auto")
        # Replay the diagnostic from a fatal surface acquire without taking
        # down the GPU. The following three runs use the real graphics APIs.
        loss = slot / "loss.log"
        loss.write_text("[gpu] graphics API: Direct3D 12 (asked for by PS2_GPU_BACKEND)\n"
                        "Error in wgpuSurfaceGetCurrentTexture: Validation Error\n\n"
                        "Caused by:\n  Parent device is lost\n")
        if not device_loss(slot, loss, "auto") or (slot / "api.txt").exists():
            raise RuntimeError("Device loss did not invalidate the failed automatic choice")
        check("loss-override", 1, 1, forced, api="dx12")
        check("loss-retry", 1, 1, "Vulkan (asked for by PS2_GPU_BACKEND)", api="auto")
        if (slot / "api-retry.txt").exists() or (slot / "api.txt").read_text() != "vulkan":
            raise RuntimeError("Successful retry not remembered")
        check("loss-remembered", 1, 1, "Vulkan (asked for by PS2_GPU_BACKEND)", api="auto")
    scale_row = ("dpdown",) * 4
    if "switch-audio" in groups:
        check("switch-audio", 1, 2, "resolution scale switched to 2x", menu=(*scale_row, "dpright"),
              vsync="off")
    if "menu" in groups:
        keys = check("switch", 1, 2, "resolution scale switched to 2x", menu=(*scale_row, "dpright"))
        if "scale = 2" not in keys.splitlines():
            raise RuntimeError("The new scale was not saved")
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
        for fault in ("live-allocation", "live-pipeline"):
            if "scale = 3" not in (slot / fault / "keys.ini").read_text().splitlines():
                raise RuntimeError(f"{fault} overwrote the saved scale")
        for frame in samples:
            captures = {(slot / case / f"frame_{frame:05d}.ppm").read_bytes()
                        for case in ("allocation", "pipeline", "live-allocation", "live-pipeline")}
            if len(captures) != 1:
                raise RuntimeError(f"Different 1x recovery pictures at {frame}")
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
        check_gain(slot, first, pal, version)


if __name__ == "__main__":
    main()
