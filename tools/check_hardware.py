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
from check_timing import (capture_flags, check_adapter, check_geometry, check_restored_ride, checkpoint_version,
                          laguna_recording, native_captures, race_dispatches, race_reference)
from field_audio import race_reference as measured_ride, verify_race
from desktop import EUROPE, RUNNER, USA, environment, fingerprint, program_in, valid
from probe import check_compiler
from routes import LAGUNA, PAL_DRIVE, PAL_TSUKUBA, presses, verify_input


def check_checkpoint_boot(log, first, last, cycles, workload):
    """Validate the uninterrupted ride before using any part of it as a reference."""
    pal = workload == "tsukuba"
    check_route(log, EUROPE if pal else USA, last, cycles, last - (5 if pal else 6),
                (*PAL_TSUKUBA, *PAL_DRIVE) if pal else LAGUNA)
    command, flags = check_capture_settings(log, 50 if pal else 30, True)
    profile = "wheel" if workload == "wheel" else "racing-triggers"
    controls = [] if pal else ["PS2_PAD_PROFILE=" + profile, "PS2_PAD_SCRIPT=pad.txt"]
    expected = {"--save-state": [f"{first}:checkpoint.state"], "--rtc": [] if pal else ["1797969482"]}
    for key, values in expected.items():
        if command.count(key) != len(values) or [v for k, v in zip(command, command[1:]) if k == key] != values:
            raise RuntimeError(f"Unexpected {key} in race checkpoint boot")
    if (command.count("--no-record") != 1 or {"--record", "--replay"}.intersection(command) or
            "[state] loaded" in log or "[state] quick " in log or "PS2_TEST_KEYS=" in log or
            re.findall(r"^\[state\] saved frame (\d+ to \S+)", log, re.M) != [f"{first} to checkpoint.state"] or
            sorted(f for f in flags if f.startswith(("PS2_PAD_PROFILE=", "PS2_PAD_SCRIPT="))) != controls):
        raise RuntimeError("Unexpected race checkpoint, controller profile or rendering settings")


def check_reference(out, first, last, workload, *, release=None):
    """Return the reference for the restored rides and, for ps2nr, the measured uninterrupted recording."""
    log = (out / "boot.log").read_text(errors="replace")
    version = 12 if release else 13
    reference, recording = race_reference(workload, version, release=release), None
    if release is None:
        recording = measured_ride(out, first, last, workload == "tsukuba")
        reference = reference._replace(cycles=recording[0], pcm=hashlib.sha256(recording[1]).hexdigest())
    check_checkpoint_boot(log, first, last, reference.cycles, workload)
    step = 50 if workload == "tsukuba" else 30
    if any(out.rglob("*.ps2")):
        raise RuntimeError("Expected a cardless race")
    native_captures(out, EUROPE if workload == "tsukuba" else USA, 0, last, step, workload)
    if workload != "tsukuba":
        verify_input(out, workload == "wheel")
    if not race_dispatches(log)[1]:
        raise RuntimeError("Expected texture predecode on the continuous ride")
    if checkpoint_version(out / "checkpoint.state") != version:
        raise RuntimeError(f"The installed build did not save a v{version} checkpoint")
    if release:
        count = (last - first) * (960 if workload == "tsukuba" else 800)
        check_audio(out, count, reference.pcm, continuous=True)
        print(f"Continuous ride: {count} matched stereo frames. Inspect the ride in {out}", flush=True)
    else:
        print(f"Continuous {workload}: {reference.cycles} cycles, {len(recording[1])//4} stereo frames, "
              f"SHA-256 {reference.pcm}. Inspect the ride in {out}", flush=True)
    return reference, recording


def check_audio(out, count, expected_pcm, *, continuous=False):
    with wave.open(str(out / "chip.wav")) as audio:
        if ((audio.getframerate(), audio.getnchannels(), audio.getsampwidth()) != (48000, 2, 2) or
                (audio.getnframes() <= count if continuous else audio.getnframes() != count)):
            raise RuntimeError(f"Unexpected audio format or duration: {out}")
        audio.setpos(audio.getnframes() - count)
        if hashlib.sha256(audio.readframes(count)).hexdigest() != expected_pcm:
            raise RuntimeError(f"Guest audio differs from the race reference: {out}")


def check_capture_settings(log, step, predecode):
    args, flags = capture_flags(log, step)
    if sorted(f for f in flags if f.startswith(("PS2_DECODE=", "PS2_DUMP_AUDIO=", "PS2_EE_LIVE=", "PS2_SCALE="))) != [
            f"PS2_DECODE={int(predecode)}", "PS2_DUMP_AUDIO=chip.wav", "PS2_EE_LIVE=0", "PS2_SCALE=1"]:
        raise RuntimeError("Unexpected race sampling, sound capture, EE mode or scale")
    return args, flags


def verify_restore(stage, reference, runner, disc, env, api, adapter, first, last, step, workload, expected, programs, *,
                   recording=None, release=None, predecode=False):
    """Compare a restored texture path with uninterrupted predecoded gameplay."""
    pal = workload == "tsukuba"
    state = reference / "checkpoint.state"
    inputs = None if pal else laguna_recording(state, workload, release=release)
    route = ["--route", "idle", *presses(PAL_DRIVE)] if pal else ["--replay", inputs]
    result = subprocess.run([sys.executable, "-B", Path(__file__).with_name("routes.py"),
                             runner, disc, stage, "--desktop", *route, "--resume", state,
                             "--frames", str(last), "--every", str(step), "--cache", stage / "vu",
                             "--capture-audio"], env=dict(env, PS2_DECODE=str(int(predecode))), check=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True)
    print(result.stdout.strip(), flush=True)
    out = Path(result.stdout.splitlines()[0].removeprefix("Route: "))
    log = (out / "boot.log").read_text(errors="replace")
    check_adapter(log, api, adapter)
    check_restored_ride(log, first, last, expected.cycles, inputs)
    check_capture_settings(log, step, predecode)
    check_geometry(log, out, expected)
    check_compiler(log, stage / "vu", False, programs)
    sampling = "predecode" if predecode else "direct sampling"
    if race_dispatches(log) != (expected.raster, expected.decode if predecode else 0):
        raise RuntimeError(f"Expected {sampling} from the checkpoint: {out}")
    frames = native_captures(out, EUROPE if pal else USA, first, last, step, workload)
    for name, digest in frames.items():
        if fingerprint(reference / name) != digest:
            raise RuntimeError(f"Restored {sampling} image differs: {out / name}")
    if recording:
        verify_race(out, recording, first, last, window=False)
    else:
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
    parser.add_argument("--release", choices=("0.1", "1.0"), help="benchmark an installation of this released version, with v12 states")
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
    programs = verify_preparation(slot, release=args.release)[-1]
    program = program_in(slot / "game")
    pal = program == EUROPE
    track, first, last, step = ("tsukuba", 4290, 5090, 50) if pal else ("laguna", 4050, 4590, 30)
    if pal and args.wheel:
        parser.error("The wheel recording requires USA Laguna")
    workload = "tsukuba" if pal else ("wheel" if args.wheel else "pressure")
    race_reference(workload, 12 if args.release else 13, release=args.release)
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
    if args.captures_only:
        # Virtual controls require an SDL window. With the dummy video
        # driver it cannot supply a WebGPU surface; keep the GPU for GS.
        env["PS2_VU_LIVE_JOBS"] = "1"
        if env.get("SDL_VIDEODRIVER") == "dummy":
            env["PS2_SDL_RENDERER"] = "1"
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
    if env.get("PS2_SDL_RENDERER") == "1" and re.findall(
            r"^\[window\] presenting through (.+)$", log, re.M) != ["SDL"]:
        raise RuntimeError("The virtual controller capture needs the SDL presenter on dummy video")
    check_compiler(log, stage / "vu", False, programs)
    expected, recording = check_reference(out, first, last, workload, release=args.release)
    verify_restore(stage, out, runner, args.disc, env, args.api, args.adapter,
                   first, last, step, workload, expected, programs, recording=recording, release=args.release)
    if args.captures_only:
        verify_restore(stage, out, runner, args.disc, env, args.api, args.adapter,
                       first, last, step, workload, expected, programs, recording=recording, release=args.release,
                       predecode=True)
        if not valid(slot) or fingerprint(slot / "ready.json") != receipt:
            raise RuntimeError("The installed build changed during capture")
        print("Both texture paths matched. Frame pacing and device audio were not tested.")
        return
    result = subprocess.run([sys.executable, "-B", Path(__file__).with_name("check_timing.py"),
                             runner, args.disc, stage, out / "checkpoint.state", slot / "vu",
                              "--input", workload, "--adapter", args.adapter, "--apis", args.api,
                              *(["--release", args.release] if args.release else []),
                             *(["--low-power"] if args.low_power else []),
                             "--single-scale", "--rounds", "1", "--modes", *args.modes,
                              "--require-continuity", "--require-speed"], env=env)
    if not valid(slot) or fingerprint(slot / "ready.json") != receipt:
        raise RuntimeError("The installed build changed during the benchmark")
    result.check_returncode()


if __name__ == "__main__":
    main()
