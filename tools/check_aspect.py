"""Verify the game's saved 16:9 projection independently of the host viewport."""
import argparse
from pathlib import Path
import re

from PIL import Image, ImageChops, ImageStat
from routes import TIME_TRIAL, verify_viewport


def compare(normal, wide):
    cycles = []
    for folder, widescreen in ((normal, False), (wide, True)):
        text = (folder / "boot.log").read_text(errors="replace")
        stop = re.search(r"\[ee\] stopped after 4800 frames, (\d+) cycles: frame limit reached", text)
        if ("--load-state" in text or re.findall(r"--press (\S+)", text) != list(TIME_TRIAL)
                or "[pace] 4794 new pictures in 4800 refreshes" not in text
                or "[mc] card use so far: 391 page reads, 0 page writes, 0 block erases" not in text
                or not stop):
            raise RuntimeError(f"Expected a cold, read-only Time Trial on the initial profile: {folder}")
        verify_viewport(folder, widescreen, False, "1280x720")
        cycles.append(int(stop[1]))
    for frame in (3960, 4320, 4680):
        name = f"frame_{frame:05d}.ppm"
        with Image.open(normal / name) as a, Image.open(wide / name) as b:
            if a.size != (640, 448) or b.size != a.size:
                raise ValueError(f"{name}: use native scale")
            # At equal display heights the normal image spans 480 of 640
            # wide pixels. Compare the rider and track, excluding the HUD.
            box = (128, 98, 352, 430)
            center = a.resize((480, 448), Image.Resampling.BOX).crop(box)
            projected = b.crop((208, 98, 432, 430))
            stretched = b.resize((480, 448), Image.Resampling.BOX).crop(box)
            error = ImageStat.Stat(ImageChops.difference(center, projected)).mean
            control = ImageStat.Stat(ImageChops.difference(center, stretched)).mean
            print(f"{frame}: center error <= {max(error):.3f}, stretch error >= {min(control):.3f}")
            if max(error) > 4 or 3 * max(error) >= min(control):
                raise ValueError(f"{name}: check Options > Screen > Aspect Ratio on both cards")
    # Changing the in-game projection changes guest work. A window-only
    # change keeps the original cycle count and must fail the image check.
    if cycles != [23593010082, 23593013205]:
        raise RuntimeError(f"Unexpected guest cycle counts (4:3, 16:9): {cycles}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("normal", type=Path)
    parser.add_argument("wide", type=Path)
    args = parser.parse_args()
    compare(args.normal, args.wide)
