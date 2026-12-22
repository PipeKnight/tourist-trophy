"""Reproduce the USA menu routes, using only private disposable profiles."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from probe import verify


LAGUNA = (
    "420:cross:12", "540:right:12", "600:cross:12", "1200:start:12", "1560:start:12",
    *(f"{frame}:cross:12" for frame in range(1800, 3241, 240)), "3660:cross:12",
)
DRIVE = ("4100:cross:1000", "5100:square:300")
CREATE = (
    "660:cross:12", "1160:left:12", "1220:cross:12", "1280:start:12",
    "1340:cross:12", "1620:right:12", "1680:cross:12", "2160:cross:12",
    "2820:cross:12", "3060:cross:12", "3300:cross:12", "3540:cross:12",
    "3780:right:12", "3840:cross:12",
)


def presses(route):
    return [arg for press in route for arg in ("--press", press)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runner", type=Path)
    parser.add_argument("disc", type=Path)
    parser.add_argument("game", type=Path, help="directory with prepared SCUS_975.02")
    parser.add_argument("--route", choices=("laguna", "create", "reload", "idle"), default="laguna")
    parser.add_argument("--card", type=Path, help="copy an existing card for the reload route")
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--save", type=int)
    parser.add_argument("--frames", type=int)
    parser.add_argument("--every", type=int, default=120)
    parser.add_argument("--press", action="append", default=[])
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--desktop", action="store_true", help="use the desktop backend")
    parser.add_argument("--window", action="store_true")
    parser.add_argument("--timed", action="store_true", help="paced window, no screen capture")
    parser.add_argument("--triggers", action="store_true", help="drive via virtual SDL triggers")
    parser.add_argument("--cache", type=Path, help="dedicated QA VU cache")
    parser.add_argument("--reference", type=Path)
    args = parser.parse_args()
    if (args.route == "reload" and not args.card) or (args.card and args.route not in ("reload", "idle")):
        parser.error("Use --route reload --card PATH, or idle for a checkpoint")
    args.window |= args.timed or args.triggers
    if (args.window or args.cache) and not args.desktop:
        parser.error("Use --desktop for SDL and VU cache tests")
    if args.triggers and args.route != "laguna":
        parser.error("The virtual trigger script requires the laguna route")
    if args.timed and (args.reference or args.save):
        parser.error("Timing runs cannot capture frames or states")
    if args.resume and args.route == "reload":
        parser.error("A memory card reload must start from boot")
    frames = args.frames or {"create": 5220, "laguna": 5460, "idle": 600, "reload": 1200}[args.route]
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
    if args.route == "laguna":
        command.extend(presses(LAGUNA))
        if not args.triggers:
            command.extend(presses(DRIVE))
    if args.route == "create":
        command.extend(presses(CREATE))
    command.extend(presses(args.press))
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GT4_", "PS2_")) or
           k in ("PS2_VU_CXX", "PS2_GPU_BACKEND", "PS2_SCALE", "PS2_WINDOW_SIZE", "PS2_PRESENT_MODE",
                 "PS2_GPU_LOW_POWER", "PS2_GS", "PS2_FRAME_TIMER", "PS2_SDL_RENDERER", "PS2_EXACT_GS_READS")}
    env.update(PS2_WHEEL_FFB="trace", PS2_EE_LIVE="0", PS2_VU_LIVE="0",
               PS2_NO_LOG_COPY="1", PS2_WINDOW_TITLE="Tourist Trophy • QA")
    if args.desktop:
        if not args.timed:
            env["PS2_PREWARM_STANDARD"] = "0"
        command.extend(["--game-dir", out, "--quick-dir", out, "--no-record"])
        if args.cache:
            env.update(PS2_VU_LIVE=str(args.cache.resolve()), PS2_VU_LIVE_DRAIN="1")
    else:
        env["PS2_VU_INTERPRET"] = "1"
    if args.window:
        command.append("--window")
    if args.triggers:
        (out / "pad.txt").write_text(
            "1 plug 0\n4100 axis 0 righttrigger 16384 60\n"
            "4160 axis 0 righttrigger 32767 90\n4250 axis 0 lefttrigger 32767 300\n",
            encoding="ascii")
        env.update(PS2_PAD_PROFILE="racing-triggers", PS2_PAD_SCRIPT=str(out / "pad.txt"), PS2_PAD_LOG="1")
    if args.timed:
        env.update(PS2_NO_LIMIT="0", PS2_FRAME_LOG="frames.txt", PS2_AUDIO_HEARD="heard.wav",
                   PS2_AUDIO_DUMP="mixed.wav", PS2_PRESENT_LOG="1")
    else:
        command.extend(["--frame-every", str(args.every), "--frames-dir", "."])
    with (out / "boot.log").open("wb") as log:
        subprocess.run(command, cwd=out, env=env, stdout=log, stderr=subprocess.STDOUT,
                       check=True, timeout=args.timeout)
    verify(out, frames, args.reference, captures=not args.timed)
    if args.save and not (out / "checkpoint.state").stat().st_size:
        raise RuntimeError("Missing checkpoint")
    if args.route == "create" and (out / "qa.ps2").stat().st_size != 528 * 16384:
        raise RuntimeError("Card was not persisted")


if __name__ == "__main__":
    main()
