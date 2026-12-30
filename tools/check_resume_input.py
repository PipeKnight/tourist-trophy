"""Verify released throttle after F8 and a fresh load in a private Laguna or Tsukuba ride."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from check_install import verify_preparation
from check_quick_saves import launch_timeout
from check_timing import check_adapter, checkpoint_version
from desktop import EUROPE, RUNNER, USA, environment, fingerprint, program_in, valid, video_mode
from field_audio import chip as pcm, check_span, resume_tail
from probe import PROGRAMS, check_compiler, check_frame_halt, verify
from retail_clocks import RELEASED, Observations, check_cycles


def resume_route(program, *, release=None):
    """Start frame, stereo frames per refresh and stop. ps2nr has no whole number of frames per refresh; retail_clocks checks its stop."""
    if program not in (USA, EUROPE):
        raise ValueError(f"Unknown program: {program}")
    start, samples = (4290, 960) if program == EUROPE else (4050, 800)
    # A v12 checkpoint keeps the EE clock of the build that saved it.
    return start, samples if release else None, RELEASED[release][program, "resume-input", start + 240] if release else None


def stop_cycles(log, end):
    check_frame_halt(log)
    stops = re.findall(r"^\[ee\] stopped after (.*)$", log, re.M)
    if len(stops) == 1:
        match = re.fullmatch(rf"{end} frames, ([1-9][0-9]*) cycles: frame limit reached", stops[0])
        if match:
            return int(match[1])
    raise RuntimeError(f"Expected a single frame-limit stop at {end}")


def observe(stage, program, end, results):
    """Keep unknown clocks separate from passing regression tests."""
    if set(results) != {"rewind", "neutral", "held", "idle"}:
        raise RuntimeError("Missing resume-input control")
    evidence = dict(program=program, end=end, runs=results)
    with (stage / "observations.json").open("x", encoding="utf-8") as file:
        json.dump(evidence, file, indent=2)
    clocks = {row["cycles"] for row in results.values()}
    if len(clocks) != 1:
        raise RuntimeError(f"Resume-input clocks disagree: {results}")
    print(f"Unverified {program} observation: {end} frames, {clocks.pop()} cycles, four stops")
    raise SystemExit(3)


def check_controls(log, program, name, initial, saved):
    """Distinguish a live F8 from a startup load and verify the input used for each control."""
    start, _, _ = resume_route(program)
    save = start + 120
    rewind = name == "rewind"
    options = {
        "rewind": f"--no-record --press {start+50}:cross:71",
        "neutral": "--record neutral.inputs",
        "idle": "--no-record",
        "held": f"--no-record --press {save+1}:cross:120",
    }
    commands = re.findall(r"^\[run\] started with: (.+)$", log, re.M)
    state = initial if rewind else saved
    tail = (f"--load-state {state.name} --game-dir {name} --quick-dir {name} --frames {start+240} "
            f"--misses misses.txt --frame-every 15 --frames-dir . --rtc 1797969482 {options[name]}")
    settings = re.findall(r"^\[env\] PS2_ variables set: (.+)$", log, re.M)
    flags = settings[0].split() if len(settings) == 1 else []
    keys = [f"PS2_TEST_KEYS={save}:save,{save+60}:load"] if rewind else []
    prefix = commands[0].removesuffix(" " + tail).split() if len(commands) == 1 else []
    if (prefix[1:4] != [program, video_mode(program), "--disc"] or not prefix[4:] or
            any(arg.startswith("--") for arg in prefix[4:]) or
            sorted(f for f in flags if f.startswith(("PS2_TEST_KEYS=", "PS2_PAD_SCRIPT=", "PS2_EE_LIVE=",
                                                     "PS2_DUMP_AUDIO="))) !=
            ["PS2_DUMP_AUDIO=chip.wav", "PS2_EE_LIVE=0", *keys]):
        raise RuntimeError(f"Unexpected {name} resume command or controls")
    events = re.findall(r"^\[state\] (quick (?:save|load) .*)$", log, re.M)
    if (rewind and (len(events) != 2 or not events[0].startswith(f"quick save {saved} (") or
                    events[1] != f"quick load {saved} (frame {save})")) or (not rewind and events):
        raise RuntimeError(f"Unexpected F5/F8 sequence in {name}")


def playback(out, log, start, samples, cycles, *, rewind, prefix=None, pal=False):
    """Validate a captured process without modifying its files.

    samples None: a ps2nr run. prefix is then the sound of a separate run up to the load, to split the output of F8."""
    save, end = start + 120, start + 240
    frames = 300 if rewind else 120
    actual = stop_cycles(log, end)
    if cycles is not None and actual != cycles:
        raise RuntimeError(f"Expected {cycles} cycles, got {actual} in {out}")
    if (re.findall(r"^\[pace\] (\d+ new pictures in \d+ refreshes)\b", log, re.M) !=
            [f"{frames} new pictures in {frames} refreshes"] or
            re.findall(r"^\[state\] loaded frame (.*)$", log, re.M) != [str(start if rewind else save)] or
            "[mc] card" in log or (out / "misses.txt").exists() or any(out.rglob("*.ps2"))):
        raise RuntimeError(f"Unexpected playback length, state or card in {out}")
    audio = pcm(out)
    expected = [f"frame_{n:05d}.ppm" for n in range((start if rewind else save) + 15, end + 1, 15)]
    if (samples and len(audio) != frames * samples * 4) or sorted(p.name for p in out.glob("frame_*.ppm")) != expected:
        raise RuntimeError(f"Unexpected audio or picture count in {out}")
    if samples:
        audio = audio[-120 * samples * 4:]
    elif rewind:
        audio = resume_tail(audio, prefix, first=start, save=save, load=start + 180, last=end, pal=pal)
    else:
        check_span(audio, first=save, last=end, pal=pal)
    return actual, [fingerprint(out / name) for name in expected[-8:]], audio


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("slot", type=Path)
    parser.add_argument("disc", type=Path)
    parser.add_argument("state", type=Path, help="cardless 1× Laguna 4050 or Tsukuba 4290 checkpoint")
    parser.add_argument("work", type=Path, help="private output directory outside the installation")
    parser.add_argument("--timeout", type=launch_timeout, default=600,
                        help="wall-clock seconds per process, including host suspension (default: 600)")
    parser.add_argument("--api", choices=("vulkan", "dx12", "metal", "software"), required=True)
    parser.add_argument("--adapter", help="expected hardware name substring, required for GPU runs")
    parser.add_argument("--low-power", action="store_true")
    clocks = parser.add_mutually_exclusive_group()
    clocks.add_argument("--release", choices=RELEASED, help="slot and checkpoint are of this released version")
    clocks.add_argument("--observe-clocks", action="store_true",
                        help="measure four stops on a newly prepared build; exits 3 even when they agree")
    args = parser.parse_args(argv)
    compiler = shutil.which(os.environ.get("CXX", "clang++"))
    slot, disc, initial, work = (p.resolve(strict=True) for p in (args.slot, args.disc, args.state, args.work))
    if not compiler or not valid(slot) or work.is_relative_to(slot) or checkpoint_version(initial) != (12 if args.release else 13):
        parser.error("Use a verified installation, its compiler, a checkpoint of the same engine and a separate workspace")
    if args.api == "software":
        if args.adapter or args.low_power:
            parser.error("Software runs have no GPU selection")
    elif not (args.adapter or "").strip() or (args.api == "metal" and sys.platform != "darwin"):
        parser.error("Select an available graphics API and name the expected hardware adapter")
    program = program_in(slot / "game")
    pal = program == EUROPE
    start, samples, cycles = resume_route(program, release=args.release)
    save, load, end = start + 120, start + 180, start + 240
    results = {}
    programs = PROGRAMS
    if args.observe_clocks:
        # Keep setup and input stop counts separate; check every load against
        # the independent CPU reload of this exact installation.
        *_, programs = verify_preparation(slot, observations=Observations())
    stage = Path(tempfile.mkdtemp(dir=work, prefix="resume-input-"))
    print(stage, flush=True)
    protected = {p: fingerprint(p) for p in (slot / "ready.json", initial)}
    shutil.copytree(slot / "vu", stage / "vu", ignore=shutil.ignore_patterns("work-*"))
    settings = environment(stage, compiler, "auto" if args.api == "metal" else args.api)
    settings.update(PS2_SCALE="1", PS2_PREWARM_STANDARD="0", PS2_NO_BEEP="1",
                    PS2_NO_LOG_COPY="1", PS2_VU_LIVE_JOBS="1", PS2_DUMP_AUDIO="chip.wav")
    if args.low_power:
        settings["PS2_GPU_LOW_POWER"] = "1"

    def run(name, state, *options, prefix=None):
        out = stage / name
        out.mkdir()
        shutil.copyfile(slot / "game" / program, out / program)
        rewind = name == "rewind"
        stop = load if name == "prefix" else end
        env = dict(settings, PS2_TEST_KEYS=f"{save}:save,{load}:load") if rewind else settings
        command = [slot / "build" / RUNNER, program, video_mode(program), "--disc", disc,
                   "--load-state", state, "--game-dir", out, "--quick-dir", out,
                   "--frames", str(stop), "--misses", "misses.txt", "--frame-every", "15",
                   "--frames-dir", ".", "--rtc", "1797969482", *options]
        with (out / "boot.log").open("wb") as stream:
            subprocess.run(command, cwd=out, env=env, stdin=subprocess.DEVNULL, stdout=stream,
                           stderr=subprocess.STDOUT, timeout=args.timeout, check=True)
        verify(out, stop)
        log = (out / "boot.log").read_text(errors="replace")
        if args.adapter:
            check_adapter(log, args.api, args.adapter)
        check_compiler(log, stage / "vu", False, programs)
        if name == "prefix":
            if (f"[state] loaded frame {start}" not in log.splitlines() or "[mc] card" in log or
                    f"[pace] {load-start} new pictures in {load-start} refreshes" not in log):
                raise RuntimeError(f"Unexpected playback length, state or card in {out}")
            audio = pcm(out)
            check_span(audio, first=start, last=load, pal=pal)
            return audio
        actual, images, tail = playback(out, log, start, samples, cycles, rewind=rewind, prefix=prefix, pal=pal)
        if not args.observe_clocks:
            check_cycles(log, program, "resume-input", end, release=args.release)
        saved = state
        if rewind:
            saved, = (out / "states").glob("quick_*.state")
            protected[saved] = fingerprint(saved)
        check_controls(log, program, name, initial, saved)
        if args.observe_clocks:
            results[name] = dict(cycles=actual, log=fingerprint(out / "boot.log"), images=images,
                                 audio=fingerprint(out / "chip.wav"), state=protected[state])
        return images, tail

    # Release on the first frame after saving. F8 should sample that same neutral
    # pad, even though its host-side value hasn't changed for nearly a second.
    throttle = ("--no-record", "--press", f"{start+50}:cross:71")
    rewind = run("rewind", initial, *throttle, prefix=None if args.release else run("prefix", initial, *throttle))
    state, = (stage / "rewind/states").glob("quick_*.state")
    neutral = run("neutral", state, "--record", "neutral.inputs")
    held = run("held", state, "--no-record", "--press", f"{save+1}:cross:120")
    idle = run("idle", state, "--no-record")
    inputs = (stage / "neutral/neutral.inputs").read_text(errors="replace").splitlines()
    if ([s for s in inputs if s.startswith("p1 ")] != [f"p1 {save+1} 0000 128 128 128 128 255 255 1"] or
            any(a == b for a, b in zip(neutral[0], held[0])) or neutral[1] == held[1]):
        raise RuntimeError("The recorded neutral and full-throttle controls did not separate")
    if not valid(slot) or any(fingerprint(p) != value for p, value in protected.items()):
        raise RuntimeError("The installation or a checkpoint changed during the test")
    failures = []
    for action, result in (("startup", idle), ("F8", rewind)):
        matches = sum(a == b for a, b in zip(neutral[0], result[0]))
        print(f"{action}: {matches}/8 neutral pictures; {len(result[1])//4} stereo frames, "
              f"exact audio: {result[1] == neutral[1]}")
        if result != neutral:
            failures.append(f"{action}: " + ("retained saved throttle" if result == held else "unexpected output"))
    if failures:
        raise RuntimeError("; ".join(failures))
    if args.observe_clocks:
        observe(stage, program, end, results)


if __name__ == "__main__":
    main()
