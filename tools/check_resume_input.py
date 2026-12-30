"""Verify released throttle after F8 and a fresh load in a private Laguna or Tsukuba ride."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from check_timing import check_adapter, checkpoint_version
from check_install import verify_preparation
from desktop import EUROPE, RUNNER, environment, fingerprint, program_in, valid, video_mode
from field_audio import chip as pcm, check_span, resume_tail
from probe import PROGRAMS, check_compiler, verify
from retail_clocks import Observations, check_cycles


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("slot", type=Path)
    parser.add_argument("disc", type=Path)
    parser.add_argument("state", type=Path, help="cardless 1× Laguna 4050 or Tsukuba 4290 checkpoint")
    parser.add_argument("work", type=Path, help="private output directory outside the installation")
    parser.add_argument("--api", choices=("vulkan", "dx12", "metal", "software"), required=True)
    parser.add_argument("--adapter", help="expected hardware name substring, required for GPU runs")
    parser.add_argument("--low-power", action="store_true")
    parser.add_argument("--observe-clocks", action="store_true",
                        help="report the four v13 stop counts; always exit nonzero")
    args = parser.parse_args()
    observations = Observations() if args.observe_clocks else None
    compiler = shutil.which(os.environ.get("CXX", "clang++"))
    slot, disc, initial, work = (p.resolve(strict=True) for p in (args.slot, args.disc, args.state, args.work))
    if not compiler or not valid(slot) or work.is_relative_to(slot) or checkpoint_version(initial) != 13:
        parser.error("Use a verified installation, its compiler, a ps2nr v13 checkpoint and a separate workspace")
    if args.api == "software":
        if args.adapter or args.low_power:
            parser.error("Software runs have no GPU selection")
    elif not (args.adapter or "").strip() or (args.api == "metal" and sys.platform != "darwin"):
        parser.error("Select an available graphics API and name the expected hardware adapter")
    program = program_in(slot / "game")
    pal = program == EUROPE
    expected = PROGRAMS
    if observations is not None:
        # Keep setup and input stop counts separate; check every load against
        # the independent CPU reload of this exact installation.
        *_, expected = verify_preparation(slot, observations=Observations())
    start = 4290 if pal else 4050
    save, load, end = start + 120, start + 180, start + 240
    stage = Path(tempfile.mkdtemp(dir=work, prefix="resume-input-"))
    print(stage, flush=True)
    protected = {p: fingerprint(p) for p in (slot / "ready.json", initial)}
    shutil.copytree(slot / "vu", stage / "vu", ignore=shutil.ignore_patterns("work-*"))
    settings = environment(stage, compiler, "auto" if args.api == "metal" else args.api)
    settings.update(PS2_SCALE="1", PS2_PREWARM_STANDARD="0", PS2_NO_BEEP="1",
                    PS2_NO_LOG_COPY="1", PS2_DUMP_AUDIO="chip.wav")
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
            subprocess.run(command, cwd=out, env=env, stdout=stream, stderr=subprocess.STDOUT,
                           timeout=600, check=True)
        verify(out, stop)
        log = (out / "boot.log").read_text(errors="replace")
        if args.adapter:
            check_adapter(log, args.api, args.adapter)
        check_compiler(log, stage / "vu", False, expected)
        first = start if state == initial else save
        frames = stop - first + (load - save if rewind else 0)
        audio = pcm(out)
        if (f"[pace] {frames} new pictures in {frames} refreshes" not in log or
                f"[state] loaded frame {first}" not in log.splitlines() or
                "[mc] card in slot" in log):
            raise RuntimeError(f"Unexpected playback length, state or card in {out}")
        if name == "prefix":
            check_span(audio, first=start, last=load, pal=pal)
            return audio
        check_cycles(log, program, "resume-input", end, observations=observations)
        if rewind:
            saved, = (out / "states").glob("quick_*.state")
            if log.count(f"[state] quick load {saved} (frame {save})") != 1:
                raise RuntimeError(f"Expected F8 to restore this ride's F5 file: {out}")
            protected[saved] = fingerprint(saved)
            audio = resume_tail(audio, prefix, first=start, save=save, load=load, last=end, pal=pal)
        else:
            check_span(audio, first=save, last=end, pal=pal)
        images = [fingerprint(out / f"frame_{n:05d}.ppm") for n in range(save + 15, end + 1, 15)]
        return images, audio

    # Release on the first frame after saving. F8 should sample that same neutral
    # pad, even though its host-side value hasn't changed for nearly a second.
    throttle = ("--no-record", "--press", f"{start+50}:cross:71")
    prefix = run("prefix", initial, *throttle)
    rewind = run("rewind", initial, *throttle, prefix=prefix)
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
    if observations is not None:
        observations.finish(program, {("resume-input", end): 4})


if __name__ == "__main__":
    main()
