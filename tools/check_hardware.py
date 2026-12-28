"""Reproduce the 1x race benchmark from a local retail installation, without importing a save."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from check_install import verify_preparation
from check_timing import WORKLOADS, check_adapter, check_geometry, checkpoint_version, laguna_recording
from desktop import EUROPE, RUNNER, environment, fingerprint, program_in, valid
from field_audio import race_reference, verify_race
from probe import check_compiler
from routes import PAL_DRIVE, presses


def check_reference(out, first, last, workload):
    log = (out / "boot.log").read_text(errors="replace")
    # Windowed runs print --memcard in a usage hint outside the command line.
    commands = re.findall(r"^\[run\] started with: (.+)$", log, re.M)
    if (len(commands) != 1 or "--memcard" in commands[0].split() or
            "[mc] card in slot" in log or "[mc] card use" in log or any(out.rglob("*.ps2")) or
            f"[state] saved frame {first} to checkpoint.state" not in log):
        raise RuntimeError("Expected a cardless race checkpoint")
    if not re.search(r"\[gpu\] .*dispatches: .* decode [1-9]\d*", log):
        raise RuntimeError("Expected texture predecode on the continuous ride")
    if checkpoint_version(out / "checkpoint.state") != 13:
        raise RuntimeError("The installed build did not save a ps2nr v13 checkpoint")
    cycles, tail, lengths = race_reference(out, first, last, workload == "tsukuba")
    print(f"Continuous {workload}: {cycles} cycles, {len(tail)//4} stereo frames, "
          f"SHA-256 {hashlib.sha256(tail).hexdigest()}. Inspect the ride in {out}", flush=True)
    return cycles, tail, lengths


def verify_restore(stage, reference, runner, disc, env, api, adapter, first, last, step, workload, recording):
    """Compare direct sampling after reload with uninterrupted predecoded gameplay."""
    pal = workload == "tsukuba"
    state = reference / "checkpoint.state"
    route = (["--route", "idle", *presses(PAL_DRIVE)] if pal else
             ["--replay", laguna_recording(state, workload)])
    result = subprocess.run([sys.executable, "-B", Path(__file__).with_name("routes.py"),
                             runner, disc, stage, "--desktop", *route, "--resume", state,
                             "--frames", str(last), "--every", str(step), "--cache", stage / "vu",
                             "--capture-audio"], env=dict(env, PS2_DECODE="0"), check=True,
                            stdout=subprocess.PIPE, text=True)
    print(result.stdout.strip(), flush=True)
    out = Path(result.stdout.splitlines()[0].removeprefix("Route: "))
    log = (out / "boot.log").read_text(errors="replace")
    check_adapter(log, api, adapter)
    check_geometry(log, out, workload)
    check_compiler(log, stage / "vu", False, 76 if pal else 75)
    counts = re.search(r"\[gpu\] .*dispatches: .* raster (\d+) .* decode (\d+)", log)
    if (not counts or (int(counts[1]), int(counts[2])) != (WORKLOADS[workload][2], 0) or
            f"[state] loaded frame {first}" not in log.splitlines()):
        raise RuntimeError(f"Expected direct texture sampling from the checkpoint: {out}")
    frames = range((first // step + 1) * step, last + 1, step)
    for frame in frames:
        name = f"frame_{frame:05d}.ppm"
        if fingerprint(reference / name) != fingerprint(out / name):
            raise RuntimeError(f"Restored direct-sampling image differs: {out / name}")
    verify_race(out, recording, first, last, window=False)
    print(f"Restored direct sampling matched {len(frames)} images and all guest audio", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("slot", type=Path, help="freshly prepared v1.00 directory containing ready.json")
    parser.add_argument("disc", type=Path)
    parser.add_argument("work", type=Path, help="private output directory outside the installation")
    parser.add_argument("--adapter", required=True, help="expected substring of the selected GPU name")
    parser.add_argument("--low-power", action="store_true", help="request the low-power GPU for every run")
    parser.add_argument("--wheel", action="store_true", help="use the USA Laguna virtual wheel and pedal recording")
    parser.add_argument("--api", required=True, choices=("metal", "vulkan", "dx12"))
    parser.add_argument("--modes", nargs="+", choices=("immediate", "fifo"), default=["immediate", "fifo"])
    args = parser.parse_args()
    if not args.adapter.strip() or (args.api == "metal" and sys.platform != "darwin"):
        parser.error("Choose an adapter and a native graphics API for this host")
    compiler = shutil.which(os.environ.get("CXX", "clang++"))
    slot = args.slot.resolve(strict=True)
    work = args.work.resolve(strict=True)
    if not compiler or not valid(slot) or work.is_relative_to(slot):
        parser.error("Expected the setup compiler, verified installation and a separate output directory")
    verify_preparation(slot)
    program = program_in(slot / "game")
    pal = program == EUROPE
    track, first, last, step = ("tsukuba", 4290, 5090, 50) if pal else ("laguna", 4050, 4590, 30)
    if pal and args.wheel:
        parser.error("The wheel recording requires USA Laguna")
    workload = "tsukuba" if pal else ("wheel" if args.wheel else "pressure")
    stage = Path(tempfile.mkdtemp(prefix="hardware-", dir=work))
    print(stage, flush=True)
    runner = slot / "build" / RUNNER
    receipt = fingerprint(slot / "ready.json")
    shutil.copyfile(slot / "game" / program, stage / program)
    shutil.copytree(slot / "vu", stage / "vu")
    env = environment(stage, compiler, "auto" if args.api == "metal" else args.api)
    if args.low_power:
        env["PS2_GPU_LOW_POWER"] = "1"
    env.update(PS2_SCALE="1", PS2_WINDOW_SIZE="1280x720", PS2_PRESENT_MODE="fifo", PS2_DECODE="1")
    # The US recordings come from the virtual SDL scripts. PAL uses
    # the same timed button presses as the no-card setup route.
    command = [sys.executable, "-B", Path(__file__).with_name("routes.py"), runner, args.disc, stage,
               "--desktop", "--route", track, "--save", str(first), "--frames", str(last),
               "--every", str(step), "--cache", stage / "vu", "--capture-audio", "--window"]
    if not pal:
        # Laguna retains a console clock reading in the RAM slice checked at
        # frame 4110. Recreate the original checkpoint at guest second 67.
        command.extend(["--wheel" if args.wheel else "--triggers", "--rtc", "1797969482"])
    subprocess.run(command, env=env, check=True)
    out, = stage.glob(f"{track}-*")
    log = (out / "boot.log").read_text(errors="replace")
    print(check_adapter(log, args.api, args.adapter))
    check_compiler(log, stage / "vu", False, 76 if pal else 75)
    recording = check_reference(out, first, last, workload)
    verify_restore(stage, out, runner, args.disc, env, args.api, args.adapter,
                   first, last, step, workload, recording)
    result = subprocess.run([sys.executable, "-B", Path(__file__).with_name("check_timing.py"),
                             runner, args.disc, stage, out / "checkpoint.state", slot / "vu",
                             "--input", workload, "--adapter", args.adapter, "--apis", args.api,
                             *(["--low-power"] if args.low_power else []),
                             "--single-scale", "--rounds", "1", "--modes", *args.modes,
                             "--require-continuity"], env=env)
    if not valid(slot) or fingerprint(slot / "ready.json") != receipt:
        raise RuntimeError("The installed build changed during the benchmark")
    result.check_returncode()


if __name__ == "__main__":
    main()
