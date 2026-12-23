"""Paired GPU benchmarks: USA Laguna (recording) or PAL Tsukuba (scripted pad)."""
import argparse
import csv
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

from probe import check_compiler
from translate import EUROPE, USA, fingerprint, program_in


# GS primitive/register summary, SPU2 PCM, raster and predecode dispatches
# from each single-threaded virtual controller capture at native scale.
WORKLOADS = {
    "pressure": ("7e82439cfa9f8df0fb83c1ecccb4861295495ae1f746047de721abd8709203e8",
                 "6e3406ebd532442e104a0f80c84940d8ad57156ac6a39cabaff9a42128c2db0f", 118037, 9615),
    "wheel": ("b7a6dc6e63be8b62698143958b0b4389e53d5bb75095558b4a181d070a407da5",
              "f79b5f63418579419b973d448e489072afc2217e6c77b0ea8a698f79b395f68d", 118026, 9603),
    "tsukuba": ("abf6e76122957128dacf8275ca9a7d52b777bb059c2cf57ea319e54bc22e444b",
                "7e747cbd4abfc4f0c6470089d5fe613d62a421d5dee3a361041c3b3427f57261", 185390, 15153),
}


def check_geometry(log, out, recording="pressure"):
    gs = re.search(r"^\[gs\] (\d+) primitives drawn, register writes: .+$", log, re.M)
    if not gs or hashlib.sha256(gs[0].encode()).hexdigest() != WORKLOADS[recording][0]:
        raise RuntimeError(f"Different primitive or GS register counts in {out}")
    return int(gs[1])


def interruptions(stats):
    """Include actual audio output, even if a stopped callback never counted an underrun."""
    failures = [k for k in ("underruns", "drops", "discarded_s", "over100", "present_over100") if stats[k]]
    # Allow for two-decimal log precision and the final queued block. Compare
    # consumed to guest time, played to stretched output, not to one another.
    if (stats["consumed_s"] is None or stats["played_s"] is None or
            abs(stats["guest_audio_s"] - stats["chip_s"]) > 0.006 or
            not -0.006 <= stats["chip_s"] - stats["consumed_s"] <= 0.15 or
            abs(stats["played_s"] - stats["mixed_s"]) > 0.006 or
            not stats["device_match"] or
            abs(stats["device_s"] - stats["mixed_s"]) > 0.1):
        failures.append("device audio")
    return failures


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("runner", type=Path)
    p.add_argument("disc", type=Path)
    p.add_argument("game", type=Path)
    p.add_argument("state", type=Path, help="USA Laguna at 4050 or PAL Tsukuba at 4290, 1×")
    p.add_argument("cache", type=Path, help="copy of a warmed race cache to use as baseline")
    p.add_argument("--rounds", type=int, default=3)
    p.add_argument("--input", choices=WORKLOADS, default="pressure", help="USA triggers/wheel or PAL throttle/brake")
    p.add_argument("--require-continuity", action="store_true",
                   help="finish the matrix, then fail on audio loss or frame/present gaps over 100 ms")
    p.add_argument("--devices", nargs="+", choices=("low", "high"), default=["low", "high"])
    p.add_argument("--apis", nargs="+", choices=("dx12", "vulkan"), default=["dx12", "vulkan"])
    p.add_argument("--cold", action="store_true", help="also pair an empty VU cache with its next run")
    p.add_argument("--timer-off", action="store_true")
    p.add_argument("--hitch-ms", type=int, help="diagnostic only: trace slow frames and disable async submission")
    startup = p.add_mutually_exclusive_group()
    startup.add_argument("--single-scale", action="store_true", help="skip initial compilation of 2×–4× pipelines")
    startup.add_argument("--compare-startup", action="store_true", help="pair standard and quick startup")
    p.add_argument("--latency", type=int, choices=range(1, 9), help="WebGPU maximum queued frames")
    p.add_argument("--sampling", nargs="+", choices=("predecode", "direct"), default=["predecode"])
    p.add_argument("--presenters", nargs="+", choices=("standard", "sdl"), default=["standard", "sdl"])
    p.add_argument("--modes", nargs="+", choices=("immediate", "fifo"), default=["immediate", "fifo"])
    args = p.parse_args()
    pal = args.input == "tsukuba"
    program = EUROPE if pal else USA
    if program_in(args.game) != program:
        p.error(f"This benchmark requires {program}")
    if pal:
        from routes import PAL_DRIVE, presses
        route = ["--route", "idle", *presses(PAL_DRIVE)]
        first, last, cycles, height = 4290, 5090, 30022110767, 512
    else:
        recording = Path(__file__).resolve().parents[1] / f"tests/laguna-{args.input}.inputs"
        route = ["--replay", recording]
        first, last, cycles, height = 4050, 4590, 22560841697, 448
    frames = last - first
    compiler = shutil.which("clang++")
    if not compiler or args.rounds < 1:
        p.error("Select a positive round count and add clang++ to PATH")
    if args.hitch_ms is not None and args.hitch_ms <= 0:
        p.error("Select a positive hitch threshold")
    stage = Path(tempfile.mkdtemp(prefix="timing-", dir=args.game.resolve()))
    print(stage, flush=True)
    shutil.copyfile(args.game / program, stage / program)
    print("Runner", fingerprint(args.runner), "state", fingerprint(args.state), flush=True)
    startup_modes = (False, True) if args.compare_startup else (args.single_scale,)
    matrix = [(device, api, presenter, mode, sampling, quick) for device in args.devices for api in args.apis
              for presenter in args.presenters for mode in args.modes for sampling in args.sampling
              for quick in startup_modes]
    trials = []
    if args.cold:
        for device in args.devices:
            for api in args.apis:
                trials.extend((0, phase, (device, api, "standard", "immediate", "predecode", args.single_scale))
                              for phase in ("cold", "repeat"))
    for i in range(args.rounds):
        trials.extend((i+1, "warm", case) for case in (reversed(matrix) if i % 2 else matrix))
    # Replay latched values: the SDL script is sampled asynchronously in threaded play.
    _, reference_audio, raster, decode = WORKLOADS[args.input]
    columns = None
    built = {}
    interrupted_runs = []
    output_failures = []
    for number, phase, (device, api, presenter, mode, sampling, quick) in trials:
        run = f"{number}-{device}-{api}-{presenter}-{mode}-{sampling}-{phase}"
        if quick:
            run += "-quick"
        print(run, flush=True)
        if phase == "warm":
            cache = stage / f"vu-{run}"
            shutil.copytree(args.cache, cache, ignore=shutil.ignore_patterns("work-*"))
        else:
            cache = stage / f"vu-{device}-{api}"
        env = dict(os.environ, PS2_VU_CXX=compiler, PS2_SCALE="1", PS2_GPU_BACKEND=api,
                   PS2_DECODE="1" if sampling == "predecode" else "0",
                   PS2_PRESENT_MODE=mode, PS2_WINDOW_SIZE="1280x720", PS2_FRAME_TIMER="0" if args.timer_off else "1")
        for key in ("PS2_GS", "PS2_GPU_LOW_POWER", "PS2_SDL_RENDERER", "PS2_EXACT_GS_READS",
                    "PS2_PREWARM_STANDARD", "PS2_FRAME_LATENCY", "PS2_PACE", "PS2_AUDIO_WAIT_VIDEO",
                    "PS2_QA_FIRST_PRESENT_STALL", "PS2_VU_CHECK", "PS2_VU_INTERPRET"):
            env.pop(key, None)
        if args.latency and presenter == "standard":
            env["PS2_FRAME_LATENCY"] = str(args.latency)
        if quick:
            env["PS2_PREWARM_STANDARD"] = "0"
        if device == "low":
            env["PS2_GPU_LOW_POWER"] = "1"
        if presenter == "sdl":
            env["PS2_SDL_RENDERER"] = "1"
        diagnostic = ["--hitch-ms", str(args.hitch_ms)] if args.hitch_ms else []
        start = time.monotonic()
        result = subprocess.run([sys.executable, "-B", Path(__file__).with_name("routes.py"),
                                 args.runner, args.disc, stage, "--desktop", *route, "--timed",
                                 "--frames", str(last), "--cache", cache, "--resume", args.state, *diagnostic],
                                env=env, stdout=subprocess.PIPE, text=True)
        elapsed = time.monotonic() - start
        if result.returncode:
            raise RuntimeError(result.stdout)
        out = Path(result.stdout.splitlines()[0].removeprefix("Route: "))
        log = (out / "boot.log").read_text(errors="replace")
        adapter = re.search(r"^\[gpu\] (.*?) on (Vulkan|Direct3D 12)$", log, re.M)
        vsync = mode == "fifo"
        marker = f"vsync flag {int(vsync)}" if presenter == "sdl" else f"presenting with {mode.title()} "
        if not adapter or adapter[2] != ("Vulkan" if api == "vulkan" else "Direct3D 12") or marker not in log:
            raise RuntimeError(f"Unexpected GPU or presentation mode in {out}")
        if presenter == "standard" and f"frame latency {args.latency or 'default'}\n" not in log:
            raise RuntimeError(f"Unexpected swap chain latency in {out}")
        if ("[gpu] prepared 2x programs" in log) == quick:
            raise RuntimeError(f"Unexpected shader preparation in {out}")
        primitives = check_geometry(log, out, args.input)
        counts = re.search(r"\[gpu\] .*dispatches: .* raster (\d+) .* decode (\d+)", log)
        if not counts or (int(counts[1]), int(counts[2])) != (raster, decode if sampling == "predecode" else 0):
            raise RuntimeError(f"Unexpected texture sampling path in {out}")
        if (("Intel" if device == "low" else "NVIDIA") not in adapter[1] or
                "[video] requested 1280x720, SDL 1280x720, windowed" not in log or
                f"[video] render 1x 640x{height}" not in log or f"[state] loaded frame {first}" not in log or
                f"[ee] stopped after {last} frames, {cycles} cycles" not in log):
            raise RuntimeError(f"Different adapter, scale or guest execution in {out}")
        print(result.stdout.strip(), flush=True)
        stats = json.loads((out / "timing.json").read_text())
        compiled, last_batch = check_compiler(log, cache, phase == "cold",
                                              built[cache] if phase == "repeat" else None)
        if phase == "cold":
            built[cache] = compiled
        if phase == "cold" and not stats["interpreted"]:
            raise RuntimeError(f"Expected a cold vector cache: {out}")
        timer_used = "[window] High resolution frame timer" in log
        if args.timer_off and timer_used:
            raise RuntimeError(f"High resolution timer active during fallback test: {out}")
        if stats["chip_sha256"] != reference_audio:
            raise RuntimeError(f"Different guest sound at matched input: {out}")
        minimum = frames * 4 // 5 if presenter == "sdl" else frames
        if (stats["presenter"] != ("SDL" if presenter == "sdl" else "WebGPU") or
                stats["pictures"] != frames or stats["intervals"] != frames - 1 or
                (phase != "cold" and stats["interpreted"])):
            raise RuntimeError(f"Unmatched presentation or VU workload in {out}")
        # A saturated readback queue may drop most of the visible output
        # despite correct guest progress. Keep the row and its paired control.
        if stats["displays"] != frames or not minimum <= stats.get("presents", 0) <= frames:
            output_failures.append(f"{run} ({out.name}): {stats['displays']}/{frames} displays, "
                                   f"{stats.get('presents', 0)} returns (expected {minimum}–{frames})")
        faults = interruptions(stats)
        if faults:
            interrupted_runs.append(f"{run} ({out.name}): {', '.join(faults)}")
        report = stage / "results.csv"
        record = dict(run=run, path=out.name, input=args.input, adapter=adapter[1], prewarm=not quick,
                      route_s=round(elapsed, 3), sampling=sampling, primitives=primitives,
                      raster=int(counts[1]), decode=int(counts[2]),
                      latency=env.get("PS2_FRAME_LATENCY", "default"), timer=not args.timer_off,
                      timer_used=timer_used, hitch_ms=args.hitch_ms, compiled=compiled,
                      last_batch_s=last_batch, **stats)
        if columns is None:
            columns = list(record)
        elif record.keys() != set(columns):
            raise RuntimeError(f"Timing fields changed during the benchmark: {out}")
        with report.open("a", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=columns)
            if not stream.tell():
                writer.writeheader()
            writer.writerow(record)
    if output_failures:
        print("Presentation failures:\n" + "\n".join(output_failures))
    if interrupted_runs:
        print("Continuity failures:\n" + "\n".join(interrupted_runs))
    if output_failures or (args.require_continuity and interrupted_runs):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
