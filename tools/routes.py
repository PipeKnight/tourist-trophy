"""Reproduce the USA menu routes, using only private disposable profiles."""
import argparse
import csv
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import wave

from probe import verify


LAGUNA = (
    "420:cross:12", "540:right:12", "600:cross:12", "1200:start:12", "1560:start:12",
    *(f"{frame}:cross:12" for frame in range(1800, 3241, 240)), "3660:cross:12",
)
DRIVE = ("4100:cross:1000", "5100:square:300")
FIRST_SCHOOL = (
    "1200:start:12", "1560:down:12", "1680:cross:12", "2460:cross:12",
    "2700:cross:12", "2940:cross:12",
)
# After the first award, TT boots straight to the garage icon in TT World.
SCHOOL = ("1200:start:12", "1740:left:12", "1860:up:12", "2100:cross:12", "2400:cross:12", "2640:cross:12")
RANKINGS = (*SCHOOL, "3600:right:12", "3720:right:12", "3900:cross:12")
BRAKING = (*FIRST_SCHOOL, "3180:cross:12", "3420:cross:12", "3660:cross:12",
           "3900:cross:1439", "5339:square:300", "6420:down:12", "6480:cross:12",
           "7740:triangle:12", "7980:triangle:12", "8220:triangle:12")
TSUKUBA = (
    "1200:start:12", "1560:cross:12", "1800:cross:12", "1920:right:10", "1980:right:10",
    "2100:cross:12", "2220:right:12", "2280:right:12", "2400:cross:12", "2640:cross:12",
    "2880:cross:12", "3120:cross:12", "3360:cross:12", "3780:cross:12",
    "4040:cross:300", "4340:square:300",
)
CREATE = (
    "660:cross:12", "1160:left:12", "1220:cross:12", "1280:start:12",
    "1340:cross:12", "1620:right:12", "1680:cross:12", "2160:cross:12",
    "2820:cross:12", "3060:cross:12", "3300:cross:12", "3540:cross:12",
    "3780:right:12", "3840:cross:12",
)


def presses(route):
    return [arg for press in route for arg in ("--press", press)]


def wheel_profile(out):
    # SDL 2.32.10 on Windows. Map independent stick axes as pedals so
    # falling back to the GameController triggers cannot satisfy this test.
    guid = "ff00755170733272756e207669007601-0"
    bindings = ("0 0 -32768", "0 0 32767", "3 0 32767", "1 0 32767",
                "9 0 0", "10 0 0", "1 0 0", "0 0 0", "6 0 0")
    (out / "wheel.ini").write_text("wheel-v1 0 100\n" + "".join(f"{guid} {b}\n" for b in bindings))
    (out / "pad.txt").write_text(
        "4098 plug 0\n4100 axis 0 righty 16384 60\n4120 axis 0 leftx -32768 5\n"
        "4130 axis 0 leftx 32767 5\n4160 axis 0 righty 32767 75\n"
        "4250 axis 0 lefty 32767 325\n4525 unplug 0\n4530 plug 0\n"
        "4543 axis 0 lefty 28000 20\n4572 unplug 0\n")


def verify_input(out, wheel):
    text = (out / "boot.log").read_text(errors="replace")
    pattern = (r"\[pad\] frame (\d+) port 1 buttons (\w+) .*?, left stick (\d+) 128,"
               r" right stick 128 128, lt (\d+) rt (\d+)")
    events = [" ".join(row) for row in re.findall(pattern, text) if int(row[0]) >= 4100]
    wanted = ["4100 4000 128 0 128" if wheel else "4100 4000 128 0 127"]
    if wheel:
        wanted.extend(["4120 4000 0 0 128", "4125 4000 128 0 128",
                       "4130 4000 255 0 128", "4135 4000 128 0 128"])
    wanted.append("4160 4000 128 0 255")
    if wheel:
        wanted.append("4235 0000 128 0 0")
    wanted.append("4250 8000 128 255 0")
    if wheel:
        wanted.extend(["4525 0000 128 0 0", "4543 8000 128 218 0", "4563 0000 128 0 0"])
    else:
        wanted.append("4550 0000 128 0 0")
    if events != wanted or "pad is in analog with pressure (id 79)" not in text:
        raise RuntimeError(f"Unexpected guest pad transitions: {events}")
    print(f"Pressure mode, {len(events)} virtual input transitions verified")


def verify_race_progress(out, first=12000):
    """Catch the sound-thread stall even when vertical blanks and EE cycles advance."""
    frames = [(int(name[6:-4]), digest) for digest, name in
              (line.split() for line in (out / "SHA256SUMS").read_text().splitlines())]
    samples = [(frame, digest) for frame, digest in frames if frame >= first]
    if len(samples) < 3 or samples[-1][0] - samples[0][0] < 600:
        raise RuntimeError("Need three or more race samples spanning at least 600 frames after frame 12000")
    start, previous = samples[0]
    for frame, digest in samples[1:]:
        if digest != previous:
            start, previous = frame, digest
        elif frame - start >= 600:
            raise RuntimeError(f"Frozen race image from frame {start} through {frame}")


def timing(out):
    log = (out / "boot.log").read_text(errors="replace")
    start = re.search(r"\[state\] loaded frame (\d+)", log)
    stop = re.search(r"\[ee\] stopped after (\d+) frames", log)
    audio = re.search(r"the device got ([\d.]+) s of sound in ([\d.]+) s; the queue ran dry "
                      r"(\d+) times .*?, (\d+) samples dropped", log)
    if not audio or not stop:
        raise RuntimeError("Missing completion or audio statistics")
    with (out / "frames.txt").open() as f:
        rows = list(csv.DictReader(f, delimiter=" ", skipinitialspace=True))
    first = int(start[1]) if start else 0
    last = int(stop[1])
    ids = [int(row["frame"]) for row in rows]
    if not ids or ids[0] not in (first + 1, first + 2) or ids != list(range(ids[0], last + 1)):
        raise RuntimeError("Incomplete frame timing trace")
    wall = sorted(float(row["wall_ms"]) for row in rows)
    tail = wall[-math.ceil(len(wall) / 100):]
    if not all(math.isfinite(x) and x >= 0 for x in wall) or not sum(wall):
        raise RuntimeError("Invalid frame times")
    shown = re.search(r"\[gpu\] .*dispatches: .*display (\d+)", log)
    pace = re.search(r"\[pace\] (\d+) new pictures in (\d+) refreshes", log)
    if "[gs] WebGPU unavailable" in log or (shown and int(shown[1]) == 0):
        raise RuntimeError("GPU fallback or no display dispatches in timed run")
    if pace:
        print(f"Pictures {pace[1]}/{pace[2]} refreshes, display dispatches {shown[1] if shown else 'n/a'}")
    print("Wall p50/p95/p99 (ms):", *(wall[math.ceil(len(wall)*p/100)-1] for p in (50, 95, 99)))
    for field in ("wait_window_ms", "wait_sound_ms", "cpu_ms"):
        print(f"{field}: {sum(float(row[field]) for row in rows):.2f}")
    print("Interpreted VU calls:", sum(int(row["interpreted"]) for row in rows))
    for tap in ("mixed", "heard"):
        with wave.open(str(out / f"{tap}.wav"), "rb") as wav:
            if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (48000, 2, 2):
                raise RuntimeError(f"Unexpected {tap} format")
            count = wav.getnframes()
            samples = wav.readframes(count)
            if len(samples) != count * 4 or not any(samples):
                raise RuntimeError(f"Silent or truncated {tap} capture")
            print(f"{tap}: {count / 48000:.3f}s stereo")
    seconds = float(audio[2])
    print(f"{last - first} guest frames in {seconds:.2f}s: {(last-first)/seconds:.2f} FPS, "
          f"slowest 1% {1000 * len(tail) / sum(tail):.2f} FPS, worst {max(wall):.2f}ms, "
          f"{sum(x > 100 for x in wall)} stalls >100ms, {audio[1]}s game audio, "
          f"{audio[3]} underruns, {audio[4]} samples dropped")


def verify_viewport(out, wide, fullscreen, requested):
    log = (out / "boot.log").read_text(errors="replace")
    surface = re.findall(r"\[video\] surface (\d+)x(\d+), viewport ([\d.]+)x([\d.]+) at "
                         r"([\d.]+),([\d.]+), aspect (\d+:\d+)", log)
    if not surface or (fullscreen and "desktop fullscreen" not in log):
        raise RuntimeError("No matching WebGPU surface")
    w, h, vw, vh, x, y, aspect = surface[-1]
    if requested and not fullscreen and f"{w}x{h}" != requested:
        raise RuntimeError(f"Requested {requested}, got {w}x{h}")
    ratio = 16/9 if wide else 4/3
    width, height = float(w), float(h)
    target_w, target_h = min(width, height * ratio), min(height, width / ratio)
    expected = (target_w, target_h, (width - target_w) / 2, (height - target_h) / 2)
    if aspect != ("16:9" if wide else "4:3") or any(
            abs(a - float(b)) > 0.02 for a, b in zip(expected, (vw, vh, x, y))):
        raise RuntimeError(f"Incorrect viewport: {surface[-1]}")
    print(f"{w}x{h}: {aspect} viewport {vw}x{vh} at {x},{y}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runner", type=Path)
    parser.add_argument("disc", type=Path)
    parser.add_argument("game", type=Path, help="directory with prepared SCUS_975.02")
    scripts = {"laguna": LAGUNA, "create": CREATE, "reload": (), "idle": (),
               "school": SCHOOL, "rankings": RANKINGS, "braking": BRAKING, "tsukuba": TSUKUBA}
    parser.add_argument("--route", choices=scripts, default="laguna")
    parser.add_argument("--card", type=Path, help="copy an existing card for the reload route")
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--save", type=int)
    parser.add_argument("--frames", type=int)
    parser.add_argument("--every", type=int, default=120)
    parser.add_argument("--press", action="append", default=[])
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--desktop", action="store_true", help="use the desktop backend")
    parser.add_argument("--window", action="store_true")
    parser.add_argument("--fullscreen", action="store_true")
    parser.add_argument("--widescreen", action="store_true")
    parser.add_argument("--check-viewport", action="store_true")
    parser.add_argument("--timed", action="store_true", help="paced window, no screen capture")
    profile = parser.add_mutually_exclusive_group()
    profile.add_argument("--triggers", action="store_true", help="drive via virtual SDL triggers")
    profile.add_argument("--wheel", action="store_true", help="drive via virtual SDL wheel and pedals")
    parser.add_argument("--cache", type=Path, help="dedicated QA VU cache")
    parser.add_argument("--reference", type=Path)
    args = parser.parse_args()
    if args.route != "idle" and bool(args.card) != (args.route in ("reload", "school", "rankings", "braking", "tsukuba")):
        parser.error("Provide --card for reload, school, rankings, braking and tsukuba; optional for idle")
    virtual = args.triggers or args.wheel
    args.window |= args.timed or virtual or args.fullscreen or args.check_viewport
    if (args.window or args.cache) and not args.desktop:
        parser.error("Use --desktop for SDL and VU cache tests")
    if virtual and args.route != "laguna":
        parser.error("The virtual input script requires the laguna route")
    if args.timed and (args.reference or args.save):
        parser.error("Timing runs cannot capture frames or states")
    if args.resume and args.route in ("reload", "school", "rankings"):
        parser.error("A memory card reload must start from boot")
    frames = args.frames or {"create": 5220, "laguna": 5460, "idle": 600, "reload": 1200,
                             "school": 3120, "rankings": 4620, "braking": 9120, "tsukuba": 16200}[args.route]
    if not 0 < args.every <= frames or args.timeout < 1:
        parser.error("Invalid frame limits or timeout")
    runner = args.runner.resolve(strict=True)
    disc = args.disc.resolve(strict=True)
    game = args.game.resolve(strict=True)
    out = Path(tempfile.mkdtemp(prefix=args.route + "-", dir=game))
    print(f"Route: {out}", flush=True)
    shutil.copyfile(game / "SCUS_975.02", out / "SCUS_975.02")
    command = [runner, "SCUS_975.02", "--disc", disc, "--ntsc", "--frames", str(frames),
               "--misses", "misses.txt"]
    if args.resume:
        command.extend(["--load-state", args.resume.resolve(strict=True)])
    if args.save:
        command.extend(["--save-state", f"{args.save}:checkpoint.state"])
    if args.card:
        shutil.copyfile(args.card, out / "qa.ps2")
    if args.route == "create" or args.card:
        command.extend(["--memcard", "qa.ps2"])
    command.extend(presses(scripts[args.route]))
    if args.route == "laguna" and not virtual:
        command.extend(presses(DRIVE))
    command.extend(presses(args.press))
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GT4_", "PS2_")) or
           k in ("PS2_VU_CXX", "PS2_GPU_BACKEND", "PS2_SCALE", "PS2_WINDOW_SIZE", "PS2_PRESENT_MODE",
                 "PS2_GPU_LOW_POWER", "PS2_GS", "PS2_FRAME_TIMER", "PS2_SDL_RENDERER", "PS2_EXACT_GS_READS")}
    env.update(PS2_WHEEL_FFB="trace", PS2_EE_LIVE="0", PS2_VU_LIVE="0",
               PS2_NO_LOG_COPY="1", PS2_WINDOW_TITLE="Tourist Trophy • QA")
    if args.desktop:
        if env.get("PS2_PRESENT_MODE") in ("fifo", "immediate"):
            env["SDL_RENDER_VSYNC"] = "1" if env["PS2_PRESENT_MODE"] == "fifo" else "0"
        if not args.timed:
            env["PS2_PREWARM_STANDARD"] = "0"
        command.extend(["--game-dir", out, "--quick-dir", out, "--no-record"])
        if args.cache:
            env.update(PS2_VU_LIVE=str(args.cache.resolve()), PS2_VU_LIVE_DRAIN="1")
    else:
        env["PS2_VU_INTERPRET"] = "1"
    if args.window:
        command.append("--fullscreen" if args.fullscreen else "--window")
    if args.widescreen:
        command.append("--widescreen")
    if args.wheel:
        wheel_profile(out)
        env.update(PS2_PAD_PROFILE="wheel", PS2_PAD_SCRIPT=str(out / "pad.txt"), PS2_PAD_LOG="1")
    if args.triggers:
        (out / "pad.txt").write_text(
            "1 plug 0\n4100 axis 0 righttrigger 16384 60\n"
            "4160 axis 0 righttrigger 32767 90\n4250 axis 0 lefttrigger 32767 300\n",
            encoding="ascii")
        env.update(PS2_PAD_PROFILE="racing-triggers", PS2_PAD_SCRIPT=str(out / "pad.txt"), PS2_PAD_LOG="1")
    if args.timed:
        env.update(PS2_NO_LIMIT="0", PS2_FRAME_LOG="frames.txt", PS2_AUDIO_HEARD="heard.wav",
                    PS2_AUDIO_DUMP="mixed.wav")
    else:
        command.extend(["--frame-every", str(args.every), "--frames-dir", "."])
    with (out / "boot.log").open("wb") as log:
        subprocess.run(command, cwd=out, env=env, stdout=log, stderr=subprocess.STDOUT,
                       check=True, timeout=args.timeout)
    verify(out, frames, args.reference, captures=not args.timed)
    if args.route == "tsukuba" and not args.timed and frames >= 13200:
        verify_race_progress(out)
    if virtual:
        verify_input(out, args.wheel)
    if args.timed:
        timing(out)
    if args.check_viewport:
        verify_viewport(out, args.widescreen, args.fullscreen, env.get("PS2_WINDOW_SIZE"))
    if args.save and not (out / "checkpoint.state").stat().st_size:
        raise RuntimeError("Missing checkpoint")
    if args.route == "create" and (out / "qa.ps2").stat().st_size != 528 * 16384:
        raise RuntimeError("Card was not persisted")
    if args.route in ("school", "rankings", "reload"):
        text = (out / "boot.log").read_text(errors="replace")
        if not re.search(r"\[mc\] card use so far: [1-9]\d* page reads, 0 page writes, 0 block erases", text):
            raise RuntimeError("Expected read-only access to the copied card")
        if args.card.read_bytes() != (out / "qa.ps2").read_bytes():
            raise RuntimeError("Reload changed the copied card")


if __name__ == "__main__":
    main()
