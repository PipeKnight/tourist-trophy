"""Compare matched native and scaled capture sequences for the Laguna Seca colour regression."""
import argparse
from pathlib import Path
from PIL import Image, ImageChops, ImageStat


def compare(native, scaled, first, last, step, scale):
    failed = []
    for frame in range(first, last + 1, step):
        name = f"frame_{frame:05d}.ppm"
        with Image.open(native / name) as a, Image.open(scaled / name) as b:
            if a.size not in ((640, 448), (640, 512)) or b.size != (640 * scale, a.height * scale):
                raise ValueError(f"{name}: wrong capture sizes {a.size}, {b.size}")
            reduced = b.resize(a.size, Image.Resampling.BOX)
            delta = ImageStat.Stat(ImageChops.difference(a, reduced)).mean
            print(f"{frame}: RGB mean absolute errors", *(round(d, 3) for d in delta))
            # The broken indexed-sprite pass shifts blue by over 50 levels.
            # A coarse colour guard only; still review motion, geometry and HUD.
            if max(delta) > 15:
                failed.append(frame)
    if failed:
        raise ValueError(f"Scaled colour mismatch at {failed}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("native", type=Path)
    parser.add_argument("scaled", type=Path)
    parser.add_argument("--first", type=int, default=4080)
    parser.add_argument("--last", type=int, default=4590)
    parser.add_argument("--step", type=int, default=30)
    parser.add_argument("--scale", type=int, default=2)
    args = parser.parse_args()
    if args.first > args.last or args.step <= 0 or args.scale < 2:
        parser.error("Expected an ordered frame range, positive step and scale >= 2")
    compare(args.native, args.scaled, args.first, args.last, args.step, args.scale)
