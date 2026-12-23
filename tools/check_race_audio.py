"""Compare Laguna captures from frame 4050: coast, full throttle, brake, pause."""
import argparse
import array
import math
from pathlib import Path
import re
import wave


RATE = 48000


def capture(folder, presses):
    log = (folder / "boot.log").read_text(errors="replace")
    if ("[state] loaded frame 4050" not in log or
            "[ee] stopped after 4590 frames, 22560841697 cycles" not in log or
            re.findall(r"--press (\S+)", log) != presses):
        raise RuntimeError(f"Unexpected route in {folder}")
    with wave.open(str(folder / "chip.wav")) as audio:
        if (audio.getframerate(), audio.getnchannels(), audio.getsampwidth()) != (RATE, 2, 2):
            raise RuntimeError("Expected 48 kHz stereo PCM16")
        samples = array.array("h", audio.readframes(audio.getnframes()))
    if len(samples) != 9 * RATE * 2:
        raise RuntimeError("Expected nine seconds of guest sound")
    return samples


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


def check(coast, throttle, brake, pause):
    neutral = capture(coast, [])
    gas = capture(throttle, ["4100:cross:480"])
    stop = capture(brake, ["4100:square:480"])
    menu = capture(pause, ["4100:start:12", "4220:down:12", "4340:up:12", "4460:cross:12"])
    if len({s[:80000].tobytes() for s in (neutral, gas, stop, menu)}) != 1:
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
    down, up = (menu[t * 9600:(t + 5) * 9600] for t in (28, 48))
    if (rms(down) < 300 or rms([a - b for a, b in zip(down, up)]) > 5 or
            rms(menu[44 * 9600:48 * 9600]) > 10 or rms(menu[-2 * RATE:]) < 2000):
        raise RuntimeError("Pause, navigation effects or resume failed")
    print("Matched start, throttle pitch and upshift, idle, pause, two navigation effects and resume")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for role in ("coast", "throttle", "brake", "pause"):
        parser.add_argument(role, type=Path)
    check(**vars(parser.parse_args()))
