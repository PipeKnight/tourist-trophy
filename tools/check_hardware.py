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
import wave

from check_install import check_route, verify_preparation
from check_timing import (check_adapter, check_geometry, check_restored_ride, checkpoint_version,
                          laguna_recording, native_captures, race_dispatches, race_reference)
from desktop import EUROPE, RUNNER, USA, environment, fingerprint, program_in, valid
from probe import check_compiler
from routes import LAGUNA, PAL_DRIVE, PAL_TSUKUBA, presses, verify_input


def check_checkpoint_boot(log, first, last, cycles, workload):
    """Validate the uninterrupted ride before using any part of it as a reference."""
    pal = workload == "tsukuba"
    check_route(log, EUROPE if pal else USA, last, cycles, last - (5 if pal else 6),
                (*PAL_TSUKUBA, *PAL_DRIVE) if pal else LAGUNA)
    command = re.search(r"^\[run\] started with: (.+)$", log, re.M)[1].split()
    settings = re.findall(r"^\[env\] (.+)$", log, re.M)
    flags = settings[0].split() if len(settings) == 1 else []
    profile = "wheel" if workload == "wheel" else "racing-triggers"
    controls = [] if pal else ["PS2_PAD_PROFILE=" + profile, "PS2_PAD_SCRIPT=pad.txt"]
    expected = {"--save-state": [f"{first}:checkpoint.state"], "--rtc": [] if pal else ["1797969482"],
                "--frame-every": ["50" if pal else "30"]}
    for key, values in expected.items():
        if command.count(key) != len(values) or [v for k, v in zip(command, command[1:]) if k == key] != values:
            raise RuntimeError(f"Unexpected {key} in race checkpoint boot")
    if (command.count("--no-record") != 1 or {"--record", "--replay"}.intersection(command) or
            "[state] loaded" in log or "[state] quick " in log or "PS2_TEST_KEYS=" in log or
            re.findall(r"^\[state\] saved frame (\d+ to \S+)", log, re.M) != [f"{first} to checkpoint.state"] or
            sorted(f for f in flags if f.startswith(("PS2_PAD_PROFILE=", "PS2_PAD_SCRIPT="))) != controls or
            sorted(f for f in flags if f.startswith(("PS2_DECODE=", "PS2_EE_LIVE=", "PS2_SCALE="))) !=
            ["PS2_DECODE=1", "PS2_EE_LIVE=0", "PS2_SCALE=1"]):
        raise RuntimeError("Unexpected race checkpoint, controller profile or rendering settings")


def check_reference(out, first, last, workload, *, legacy=False):
    log = (out / "boot.log").read_text(errors="replace")
    reference = race_reference(workload, 12, legacy=legacy)
    check_checkpoint_boot(log, first, last, reference.cycles, workload)
    step = 50 if workload == "tsukuba" else 30
    if any(out.rglob("*.ps2")):
        raise RuntimeError("Expected a cardless race")
    native_captures(out, EUROPE if workload == "tsukuba" else USA, 0, last, step, workload)
    if workload != "tsukuba":
        verify_input(out, workload == "wheel")
    if not race_dispatches(log)[1]:
        raise RuntimeError("Expected texture predecode on the continuous ride")
    if checkpoint_version(out / "checkpoint.state") != 12:
        raise RuntimeError("The installed build did not save a v12 checkpoint")
    count = (last - first) * (960 if workload == "tsukuba" else 800)
    check_audio(out, count, reference.pcm, continuous=True)
    print(f"Continuous ride: {count} matched stereo frames. Inspect the ride in {out}", flush=True)


def check_audio(out, count, expected_pcm, *, continuous=False):
    with wave.open(str(out / "chip.wav")) as audio:
        if ((audio.getframerate(), audio.getnchannels(), audio.getsampwidth()) != (48000, 2, 2) or
                (audio.getnframes() <= count if continuous else audio.getnframes() != count)):
            raise RuntimeError(f"Unexpected audio format or duration: {out}")
        audio.setpos(audio.getnframes() - count)
        if hashlib.sha256(audio.readframes(count)).hexdigest() != expected_pcm:
            raise RuntimeError(f"Guest audio differs from the race reference: {out}")


def check_capture_settings(log, step, predecode):
    settings = re.findall(r"^\[env\] PS2_ variables set: (.+)$", log, re.M)
    flags = settings[0].split() if len(settings) == 1 else []
    starts = re.findall(r"^\[run\] started with: (.+)$", log, re.M)
    args = starts[0].split() if len(starts) == 1 else []
    for key, value in (("--frame-every", str(step)), ("--frames-dir", ".")):
        if args.count(key) != 1 or args[-1] == key or args[args.index(key)+1] != value:
            raise RuntimeError(f"Unexpected restored race capture option {key}")
    if sorted(f for f in flags if f.startswith(("PS2_DECODE=", "PS2_DUMP_AUDIO=", "PS2_EE_LIVE=", "PS2_SCALE="))) != [
            f"PS2_DECODE={int(predecode)}", "PS2_DUMP_AUDIO=chip.wav", "PS2_EE_LIVE=0", "PS2_SCALE=1"]:
        raise RuntimeError("Unexpected restored race sampling, sound capture, EE mode or scale")


def verify_restore(stage, reference, runner, disc, env, api, adapter, first, last, step, workload, *,
                   legacy=False, predecode=False):
    """Compare a restored texture path with uninterrupted predecoded gameplay."""
    pal = workload == "tsukuba"
    state = reference / "checkpoint.state"
    expected = race_reference(workload, checkpoint_version(state), legacy=legacy)
    recording = None if pal else laguna_recording(state, workload, legacy=legacy)
    route = ["--route", "idle", *presses(PAL_DRIVE)] if pal else ["--replay", recording]
    result = subprocess.run([sys.executable, "-B", Path(__file__).with_name("routes.py"),
                             runner, disc, stage, "--desktop", *route, "--resume", state,
                             "--frames", str(last), "--every", str(step), "--cache", stage / "vu",
                             "--capture-audio"], env=dict(env, PS2_DECODE=str(int(predecode))), check=True,
                            stdout=subprocess.PIPE, text=True)
    print(result.stdout.strip(), flush=True)
    out = Path(result.stdout.splitlines()[0].removeprefix("Route: "))
    log = (out / "boot.log").read_text(errors="replace")
    check_adapter(log, api, adapter)
    check_restored_ride(log, first, last, expected.cycles, recording)
    check_capture_settings(log, step, predecode)
    check_geometry(log, out, expected)
    check_compiler(log, stage / "vu", False, 76 if pal else 75)
    sampling = "predecode" if predecode else "direct sampling"
    if race_dispatches(log) != (expected.raster, expected.decode if predecode else 0):
        raise RuntimeError(f"Expected {sampling} from the checkpoint: {out}")
    frames = native_captures(out, EUROPE if pal else USA, first, last, step, workload)
    for name, digest in frames.items():
        if fingerprint(reference / name) != digest:
            raise RuntimeError(f"Restored {sampling} image differs: {out / name}")
    check_audio(out, (last - first) * (960 if pal else 800), expected.pcm)
    print(f"Restored {sampling} matched {len(frames)} images and all guest audio", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("slot", type=Path, help="freshly prepared v1.00 directory containing ready.json")
    parser.add_argument("disc", type=Path)
    parser.add_argument("work", type=Path, help="private output directory outside the installation")
    parser.add_argument("--adapter", required=True, help="expected substring of the selected GPU name")
    parser.add_argument("--low-power", action="store_true", help="request the low-power GPU for every run")
    parser.add_argument("--wheel", action="store_true", help="use the USA Laguna virtual wheel and pedal recording")
    parser.add_argument("--legacy", action="store_true", help="benchmark a pre-1.0.0 installation with v12 states")
    parser.add_argument("--captures-only", action="store_true",
                        help="compare restored direct and predecoded pictures and PCM without a timing verdict")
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
    verify_preparation(slot, legacy=args.legacy)
    program = program_in(slot / "game")
    pal = program == EUROPE
    track, first, last, step = ("tsukuba", 4290, 5090, 50) if pal else ("laguna", 4050, 4590, 30)
    if pal and args.wheel:
        parser.error("The wheel recording requires USA Laguna")
    workload = "tsukuba" if pal else ("wheel" if args.wheel else "pressure")
    race_reference(workload, 12, legacy=args.legacy)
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
               "--every", str(step), "--cache", stage / "vu", "--capture-audio"]
    if not pal:
        # Laguna retains a console clock reading in the RAM slice checked at
        # frame 4110. Recreate the original checkpoint at guest second 67.
        command.extend(["--wheel" if args.wheel else "--triggers", "--rtc", "1797969482"])
    subprocess.run(command, env=env, check=True)
    out, = stage.glob(f"{track}-*")
    log = (out / "boot.log").read_text(errors="replace")
    print(check_adapter(log, args.api, args.adapter))
    check_compiler(log, stage / "vu", False, 76 if pal else 75)
    check_reference(out, first, last, workload, legacy=args.legacy)
    verify_restore(stage, out, runner, args.disc, env, args.api, args.adapter,
                   first, last, step, workload, legacy=args.legacy)
    if args.captures_only:
        verify_restore(stage, out, runner, args.disc, env, args.api, args.adapter,
                       first, last, step, workload, legacy=args.legacy, predecode=True)
        if not valid(slot) or fingerprint(slot / "ready.json") != receipt:
            raise RuntimeError("The installed build changed during capture")
        print("Both texture paths matched. Frame pacing and device audio were not tested.")
        return
    result = subprocess.run([sys.executable, "-B", Path(__file__).with_name("check_timing.py"),
                             runner, args.disc, stage, out / "checkpoint.state", slot / "vu",
                              "--input", workload, "--adapter", args.adapter, "--apis", args.api,
                              *(["--legacy"] if args.legacy else []),
                             *(["--low-power"] if args.low_power else []),
                             "--single-scale", "--rounds", "1", "--modes", *args.modes,
                             "--require-continuity"], env=env)
    if not valid(slot) or fingerprint(slot / "ready.json") != receipt:
        raise RuntimeError("The installed build changed during the benchmark")
    result.check_returncode()


if __name__ == "__main__":
    main()
