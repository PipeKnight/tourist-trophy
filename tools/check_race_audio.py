"""Compare Laguna captures from frame 4050: coast, full throttle, brake, pause."""
import argparse
import array
import math
from pathlib import Path
import re

from check_timing import LAGUNA_CYCLES
from field_audio import chip, measured_audio, stopped


RATE = 48000
V13_LAGUNA_CYCLES = None  # Requires independent retail measurements.


def capture(folder, presses, *, release=None):
    """Samples, byte offset of every field and stop. release: archived rides of a released version, exactly 60 Hz without a push log."""
    log = (folder / "boot.log").read_text(errors="replace")
    commands = re.findall(r"^\[run\] started with: (.*)$", log, re.M)
    args = commands[0].split() if len(commands) == 1 else []
    if (args[1:2] != ["SCUS_975.02"] or args.count("--ntsc") != 1 or "--pal" in args or
            args.count("--load-state") != 1 or args.count("--no-record") != 1 or
            any(opt in args for opt in ("--memcard", "--replay", "--record")) or
            args.count("--press") != len(presses) or re.findall(r"--press (\S+)", commands[0]) != presses or
            "[mc] card" in log or "PS2_PAD_SCRIPT=" in log or (folder / "misses.txt").exists() or
            re.findall(r"^\[state\] loaded frame (.*)$", log, re.M) != ["4050"] or
            "[state] quick load" in log or
            re.findall(r"^\[pace\] (\d+ new pictures in \d+ refreshes)\b", log, re.M)
            != ["540 new pictures in 540 refreshes"]):
        raise RuntimeError(f"Unexpected route in {folder}")
    cycles = stopped(log, 4590)
    if release is None:
        data, offsets = measured_audio(folder, first=4050, last=4590, pal=False)
    else:
        data = chip(folder)
        if cycles != LAGUNA_CYCLES[release] or len(data) != 9 * RATE * 4:
            raise RuntimeError("Unexpected Laguna duration of a released version")
        offsets = {n: (n-4050)*800*4 for n in range(4050, 4591)}
    return array.array("h", data), offsets, cycles


def rms(samples):
    return math.sqrt(sum(x * x for x in samples) / len(samples))


def tone(samples, second, hz):
    # Hann-windowed amplitude in a one-second bin, averaged across channels.
    block = samples[second * RATE * 2:(second + 1) * RATE * 2]
    step = math.tau / RATE
    phase = complex(math.cos(hz * step), math.sin(hz * step))
    value = 0j
    for i, (left, right) in enumerate(zip(block[::2], block[1::2])):
        value = value * phase + (left + right) * (1 - math.cos(i * step))
    return abs(value) / RATE


def check(coast, throttle, brake, pause, *, release=None):
    controls = ([], ["4100:cross:480"], ["4100:square:480"],
                ["4100:start:12", "4220:down:12", "4340:up:12", "4460:cross:12"])
    captures = [capture(path, buttons, release=release) for path, buttons in
                zip((coast, throttle, brake, pause), controls, strict=True)]
    _, offsets, cycles = captures[0]
    if any((o,c) != (offsets,cycles) for _,o,c in captures[1:]):
        raise RuntimeError("Laguna captures disagree on cycles or SPU2 batches")
    neutral, gas, stop, menu = (s for s,_,_ in captures)
    if len({s[:offsets[4100]//2].tobytes() for s in (neutral, gas, stop, menu)}) != 1:
        raise RuntimeError("Audio differs before the first button")
    # The fourth-gear pitch climbs, drops at the upshift, then rises again.
    for second, hz in enumerate((83, 88, 93, 83, 88, 93, 96, 99), 1):
        level = tone(gas, second, hz)
        if level < 3500 or level < 2 * tone(neutral, second, hz):
            raise RuntimeError(f"Missing acceleration tone at {second} s ({hz} Hz)")
    for second in range(5, 9):
        if tone(stop, second, 63) < 2000 or tone(stop, second, 63) < 1.5 * tone(neutral, second, 63):
            raise RuntimeError("Missing stopped-bike idle tone")
    # Two identical navigation effects, apart from the decaying background.
    down, up = (menu[at:at+RATE] for at in (offsets[4218]//2, offsets[4338]//2))
    if (rms(down) < 300 or rms([a - b for a, b in zip(down, up)]) > 5 or
            rms(menu[offsets[4314]//2:offsets[4338]//2]) > 10 or rms(menu[-2 * RATE:]) < 2000):
        raise RuntimeError("Pause, navigation effects or resume failed")
    if release is None and cycles != V13_LAGUNA_CYCLES:
        raise RuntimeError(f"Unverified v13 Laguna cycle count: {cycles}")
    print("Matched start, throttle pitch and upshift, idle, pause, two navigation effects and resume")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", choices=LAGUNA_CYCLES, help="archived 60 Hz rides of this released version, without push logs")
    for role in ("coast", "throttle", "brake", "pause"):
        parser.add_argument(role, type=Path)
    check(**vars(parser.parse_args()))
