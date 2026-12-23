"""Check a timed USA --route save-replay run against the two-lap Motegi finish."""
import argparse
import csv
import hashlib
import math
from pathlib import Path
import re

from check_timing import interruptions
from probe import verify
from routes import SAVE_REPLAY, timing


def check_card(folder, log):
    initial = "0cc3818fa65ee86e7e96691fbb1560c116deccac9151b4828d42f14d2e75a571"
    saved = bytearray((folder / "qa.ps2").read_bytes())
    backups = (folder / "qa.backups").glob("*.ps2")
    if len(saved) != 528 * 16384 or not any(hashlib.sha256(p.read_bytes()).hexdigest() == initial for p in backups):
        raise RuntimeError("Missing saved card or pre-race backup of the initial USA card")
    # The fixture always allocates the same clusters. Only creation/modification
    # dates on these directory pages and the corresponding ECC triplet can vary.
    for page in (82, 85, 3036, 3038, 3039, 3056, 3057, 16370, 16373):
        p = page * 528
        saved[p+8:p+16] = saved[p+24:p+32] = bytes(8)
        saved[p+512:p+515] = bytes(3)
    # The game makes icon0.ico from a rendered frame. Intel DX12 changes
    # 224 texels by one RGB555 level, changing its compressed length.
    expected = "4195c5abe8482d1ca8d75ae42113547f6fb877d8233d8e597275e675f7c89102"
    if re.search(r"^\[gpu\] Intel.*UHD Graphics 770 .* on Direct3D 12$", log, re.M):
        expected = "ceefe39bdfe89db2e1f43adc4148ebfaebebc5cd6c284c91cf331ec904715b3d"
    if hashlib.sha256(saved).hexdigest() != expected:
        raise RuntimeError("Saved card differs from the verified Motegi replay")


def check(folder, warm=False):
    log = (folder / "boot.log").read_text(errors="replace")
    verify(folder, 18840, captures=False)
    if ("--load-state" in log or re.findall(r"--press (\S+)", log) != list(SAVE_REPLAY) or
            "[ee] stopped after 18840 frames, 92602467789 cycles:" not in log or
            "[mc] card use so far: 731 page reads, 1526 page writes, 133 block erases" not in log):
        raise RuntimeError("Expected the complete power-on, race and save sequence")
    check_card(folder, log)
    gs = re.search(r"^\[gs\] \d+ primitives drawn, register writes: .+$", log, re.M)
    if not gs or hashlib.sha256(gs[0].encode()).hexdigest() != (
            "53c2143b5989b5b2147ab5fb80be32d2fd05168afdce0c0e1028d5d173310508"):
        raise RuntimeError("GS work differs from the 2:42.930 finish")
    stats = timing(folder)
    if (stats["chip_sha256"] != "0af6c9a01907752a8fe4444f462643b2b23bcf810c81f13a09a703695045cdc3" or
            (stats["intervals"], stats["pictures"], stats["displays"]) != (18839, 18834, 18834) or
            stats["presenter"] not in ("SDL", "WebGPU") or
            not 0.8 * stats["pictures"] <= stats.get("presents", 0) <= stats["pictures"] or
            (stats["presenter"] == "WebGPU" and stats["presents"] != stats["pictures"])):
        raise RuntimeError("Different audio, pictures or presentation from the reference ride")
    # First and last 120-frame captures with the race timer running.
    with (folder / "frames.txt").open() as stream:
        rows = list(csv.DictReader(stream, delimiter=" ", skipinitialspace=True))
    ride = [r for r in rows if 4440 < int(r["frame"]) <= 14160]
    wall = sorted(float(r["wall_ms"]) for r in ride)
    tail = wall[-math.ceil(len(wall) / 100):]
    print(f"Race 4440–14160: {len(wall)/60:.2f} guest seconds in {sum(wall)/1000:.2f} s, "
          f"{1000*len(wall)/sum(wall):.2f} FPS, 1% low {1000*len(tail)/sum(tail):.2f}, "
          f"worst {wall[-1]:.2f} ms, {sum(x > 100 for x in wall)} stalls >100 ms, "
          f"{sum(int(r['interpreted']) for r in ride)} interpreted VU calls")
    if warm and (stats["interpreted"] or "new vector programs compiled" in log or
                 "compiled vector programs from" not in log):
        raise RuntimeError("Expected full reuse of the Motegi vector cache")
    faults = interruptions(stats)
    if faults:
        raise RuntimeError(f"Playback interrupted during boot, race, replay or save: {', '.join(faults)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--warm", action="store_true", help="require no interpretation or compilation")
    args = parser.parse_args()
    check(args.folder, args.warm)
