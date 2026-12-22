"""Paired, paced Laguna benchmarks on the Windows desktop runner."""
import argparse
import csv
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from translate import fingerprint


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("runner", type=Path)
    p.add_argument("disc", type=Path)
    p.add_argument("game", type=Path)
    p.add_argument("state", type=Path, help="Laguna at 4050, 1×")
    p.add_argument("cache", type=Path, help="copy of a warmed race cache to use as baseline")
    p.add_argument("--rounds", type=int, default=3)
    p.add_argument("--devices", nargs="+", choices=("low", "high"), default=["low", "high"])
    p.add_argument("--apis", nargs="+", choices=("dx12", "vulkan"), default=["dx12", "vulkan"])
    p.add_argument("--cold", action="store_true", help="also pair an empty VU cache with its next run")
    p.add_argument("--timer-off", action="store_true")
    p.add_argument("--single-scale", action="store_true", help="skip initial compilation of 2×–4× pipelines")
    p.add_argument("--latency", type=int, choices=range(1, 9), help="WebGPU maximum queued frames")
    args = p.parse_args()
    compiler = shutil.which("clang++")
    if not compiler or args.rounds < 1:
        p.error("Select a positive round count and add LLVM-MinGW to PATH")
    stage = Path(tempfile.mkdtemp(prefix="timing-", dir=args.game.resolve()))
    print(stage, flush=True)
    shutil.copyfile(args.game / "SCUS_975.02", stage / "SCUS_975.02")
    print("Runner", fingerprint(args.runner), "state", fingerprint(args.state), flush=True)
    matrix = [(device, api, presenter, mode) for device in args.devices for api in args.apis
              for presenter in ("standard", "sdl") for mode in ("immediate", "fifo")]
    trials = []
    if args.cold:
        for device in args.devices:
            for api in args.apis:
                trials.extend((0, phase, (device, api, "standard", "immediate")) for phase in ("cold", "repeat"))
    for i in range(args.rounds):
        trials.extend((i+1, "warm", case) for case in (reversed(matrix) if i % 2 else matrix))
    reference_audio = None
    for number, phase, (device, api, presenter, mode) in trials:
        run = f"{number}-{device}-{api}-{presenter}-{mode}-{phase}"
        print(run, flush=True)
        if phase == "warm":
            cache = stage / f"vu-{run}"
            shutil.copytree(args.cache, cache, ignore=shutil.ignore_patterns("work-*"))
        else:
            cache = stage / f"vu-{device}-{api}"
        env = dict(os.environ, PS2_VU_CXX=compiler, PS2_SCALE="1", PS2_GPU_BACKEND=api,
                   PS2_PRESENT_MODE=mode, PS2_WINDOW_SIZE="1280x720", PS2_FRAME_TIMER="0" if args.timer_off else "1")
        for key in ("PS2_GS", "PS2_GPU_LOW_POWER", "PS2_SDL_RENDERER", "PS2_EXACT_GS_READS",
                    "PS2_PREWARM_STANDARD", "PS2_FRAME_LATENCY"):
            env.pop(key, None)
        if args.latency and presenter == "standard":
            env["PS2_FRAME_LATENCY"] = str(args.latency)
        if args.single_scale:
            env["PS2_PREWARM_STANDARD"] = "0"
        if device == "low":
            env["PS2_GPU_LOW_POWER"] = "1"
        if presenter == "sdl":
            env["PS2_SDL_RENDERER"] = "1"
        # SDL samples asynchronously during threaded play. Replay the exact
        # pressure values latched in a captured, single-threaded trigger run.
        recording = Path(__file__).resolve().parents[1] / "tests/laguna-pressure.inputs"
        result = subprocess.run([sys.executable, "-B", Path(__file__).with_name("routes.py"),
                                 args.runner, args.disc, stage, "--desktop", "--replay", recording, "--timed",
                                 "--frames", "4590", "--cache", cache, "--resume", args.state],
                                env=env, stdout=subprocess.PIPE, text=True)
        if result.returncode:
            raise RuntimeError(result.stdout)
        out = Path(result.stdout.splitlines()[0].removeprefix("Route: "))
        log = (out / "boot.log").read_text(errors="replace")
        adapter = re.search(r"^\[gpu\] (.*?) on (Vulkan|Direct3D 12)$", log, re.M)
        vsync = mode == "fifo"
        marker = f"vsync flag {int(vsync)}" if presenter == "sdl" else f"presenting with {mode.title()} "
        if not adapter or adapter[2] != ("Vulkan" if api == "vulkan" else "Direct3D 12") or marker not in log:
            raise RuntimeError(f"Unexpected GPU or presentation mode in {out}")
        if (("Intel" if device == "low" else "NVIDIA") not in adapter[1] or
                "[video] requested 1280x720, SDL 1280x720, windowed" not in log or
                "[video] render 1x 640x448" not in log or "[state] loaded frame 4050" not in log or
                "[ee] stopped after 4590 frames, 22560841697 cycles" not in log):
            raise RuntimeError(f"Different adapter, scale or guest execution in {out}")
        print(result.stdout.strip(), flush=True)
        stats = json.loads((out / "timing.json").read_text())
        if reference_audio is None:
            reference_audio = stats["chip_sha256"]
        if stats["chip_sha256"] != reference_audio:
            raise RuntimeError(f"Different guest sound at matched input: {out}")
        if (stats["presenter"] != ("SDL" if presenter == "sdl" else "WebGPU") or
                stats["pictures"] != 540 or stats["displays"] != 540 or stats["intervals"] != 539 or
                (phase != "cold" and stats["interpreted"])):
            raise RuntimeError(f"Unmatched presentation or VU workload in {out}")
        report = stage / "results.csv"
        record = dict(run=run, path=out.name, adapter=adapter[1], prewarm=not args.single_scale,
                      latency=env.get("PS2_FRAME_LATENCY", "default"), timer=not args.timer_off, **stats)
        with report.open("a", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=record)
            if not stream.tell():
                writer.writeheader()
            writer.writerow(record)


if __name__ == "__main__":
    main()
