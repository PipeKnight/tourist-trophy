"""Compare Laguna runs built with tests/pause-consumer.patch, before and after the fix."""
import argparse
import csv
import json
from pathlib import Path
import re
import statistics
import wave

from check_timing import race_reference


def measure(folder, reference, *, recovered=False):
    log = (folder / "boot.log").read_text(errors="replace")
    for marker in ("[test] device paused at frame 4170", "[test] device resumed at frame 4260",
                   "[replay] same to the end: frames 4050 to 4590, 36 checkpoints all equal",
                   f"[ee] stopped after 4590 frames, {reference.cycles} cycles: frame limit reached"):
        if log.count(marker) != 1:
            raise RuntimeError(f"Missing test event: {marker} in {folder}")
    stats = json.loads((folder / "timing.json").read_text())
    with (folder / "frames.txt").open() as stream:
        rows = list(csv.DictReader(stream, delimiter=" "))
    if ([int(r["frame"]) for r in rows] != list(range(4052, 4591)) or stats["interpreted"] or
            stats["chip_sha256"] != reference.pcm):
        raise RuntimeError(f"Different guest workload: {folder}")
    if not stats["drops"] or stats["queue_max_ms"] < 490:
        raise RuntimeError(f"Did not reproduce the stopped consumer: {folder}")
    if recovered:
        discarded = stats.get("discarded_s", 0)
        if (log.count("device stopped consuming sound") != 1 or not 0.49 <= discarded <= 0.52 or
                not 0 <= stats["chip_s"] - stats["drops"]/48000 - discarded - stats["consumed_s"] <= 0.15 or
                any(not 4260 <= frame <= 4265 for frame in stats["dry_frames"])):
            raise RuntimeError(f"Unexpected audio loss or reset accounting: {folder}")
    tail = [float(r["audio_ms"]) for r in rows[-240:]]
    with wave.open(str(folder / "heard.wav")) as wav:
        wav.setpos(wav.getnframes() - 48000)
        if not any(wav.readframes(48000)):
            raise RuntimeError(f"Silent final second: {folder}")
    hold = max(float(r["wall_ms"]) for r in rows if 4170 <= int(r["frame"]) < 4260)
    print(f"{folder.name}: longest hold {hold} ms; final 4 s queue min/median/max "
          f"{min(tail)}/{statistics.median(tail)}/{max(tail)} ms; "
          f"dry {stats['underruns']}, dropped {stats['drops']}")
    settings = re.search(r"^\[env\] (.*)$", log, re.M)[1]
    device = re.search(r"^\[gpu\] .* on (?:Vulkan|Direct3D 12)$", log, re.M)[0]
    return statistics.median(tail), min(tail), max(tail), hold, stats["underruns"], settings, device


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("control", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--legacy", action="store_true", help="use the pre-1.0.0 Laguna pressure recording")
    parser.add_argument("--v11", action="store_true", help="legacy captures missing the last reverb step")
    args = parser.parse_args()
    if args.v11 and not args.legacy:
        parser.error("--v11 requires --legacy")
    reference = race_reference("pressure", 11 if args.v11 else 12, legacy=args.legacy)
    before = measure(args.control, reference)
    after = measure(args.candidate, reference, recovered=True)
    if before[5:] != after[5:]:
        raise RuntimeError("Different settings or graphics adapter")
    if before[0] < 400 or before[3] < 950:
        raise RuntimeError("The old device backlog did not reproduce")
    if after[1] <= 0 or after[2] > 135 or after[3] > 300 or after[4] > 1:
        raise RuntimeError("Device did not recover cleanly")
