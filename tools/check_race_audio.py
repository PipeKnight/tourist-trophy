"""Compare Laguna captures from frame 4050: coast, full throttle, brake, pause."""
import argparse
import array
import math
from pathlib import Path
import re
from field_audio import chip, measured_audio, stopped


RATE = 48000
V13_LAGUNA_CYCLES = None  # Requires independent retail measurements.


def capture(folder, presses, *, legacy):
    log = (folder / "boot.log").read_text(errors="replace")
    if (re.findall(r"^\[state\] loaded frame (.+)$", log, re.M) != ["4050"] or
            "[state] quick load" in log or
            re.findall(r"--press (\S+)", log) != presses):
        raise RuntimeError(f"Unexpected route in {folder}")
    cycles = stopped(log,4590)
    if legacy:
        data = chip(folder)
        # 0.1.x and 1.0.x. The caller requires the same count in all four rides.
        if cycles not in (22560841697, 22560842075) or len(data) != 9 * RATE * 4:
            raise RuntimeError("Unexpected legacy Laguna duration")
        offsets = {n: (n-4050)*800*4 for n in range(4050,4591)}
    else:
        data, offsets = measured_audio(folder, first=4050, last=4590, pal=False)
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


def check(coast, throttle, brake, pause, *, legacy=False):
    controls = ([], ["4100:cross:480"], ["4100:square:480"],
                ["4100:start:12", "4220:down:12", "4340:up:12", "4460:cross:12"])
    captures = [capture(path, buttons, legacy=legacy) for path, buttons in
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
    if not legacy and cycles != V13_LAGUNA_CYCLES:
        raise RuntimeError(f"Unverified v13 Laguna cycle count: {cycles}")
    print("Matched start, throttle pitch and upshift, idle, pause, two navigation effects and resume")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--legacy", action="store_true", help="archived 60 Hz runs without push logs")
    for role in ("coast", "throttle", "brake", "pause"):
        parser.add_argument(role, type=Path)
    check(**vars(parser.parse_args()))
