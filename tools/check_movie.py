"""Measure audio drift during the USA opening movie in an untouched timed boot."""
import argparse
import csv
import json
from pathlib import Path
import re
import wave

from routes import timing


def movie(folder):
    log = (folder / "boot.log").read_text(errors="replace")
    if ("--press " in log or "--load-state" in log or "[ipu] bad code" in log or
            not re.search(r"\[ipu\] commands: .* 2:\d{7,}", log)):
        raise RuntimeError("Expected uninterrupted opening movie decoding")
    stats = timing(folder)
    if (stats["frames"], stats["intervals"], stats["pictures"], stats["displays"]) != (2760, 2759, 2754, 2754):
        raise RuntimeError("Expected the 2760-frame timed boot with a formatted card")
    with (folder / "frames.txt").open() as stream:
        rows = list(csv.DictReader(stream, delimiter=" ", skipinitialspace=True))
    clock = {1: 0.0}
    for row in rows:
        frame = int(row["frame"])
        clock[frame] = clock[frame-1] + float(row["wall_ms"])
    taps = []
    for tap in ("chip", "mixed", "heard"):
        with wave.open(str(folder / f"{tap}.wav")) as wav:
            taps.append(wav.readframes(wav.getnframes()))
    chip, mixed, heard = taps
    # 800 stereo samples per NTSC refresh. The SPU2 starts after boot and
    # emits batches of 32. Use differences, not an absolute scan-out time.
    anchors = []
    for frame in range(600, 2701, 60):
        offset = len(chip) - (2760 - frame) * 800 * 4
        snippet = chip[offset:offset+512*4]
        if len(snippet) != 512*4 or len(set(snippet)) < 32:
            continue
        positions = [tap.find(snippet) for tap in (mixed, heard)]
        if any(pos < 0 or pos % 4 or tap.find(snippet, pos+1) >= 0
               for tap, pos in zip((mixed, heard), positions)):
            continue
        anchors.append((frame, clock[frame], *(pos / 192 for pos in positions)))
    if len(anchors) < 30 or anchors[-1][0] - anchors[0][0] < 1800:
        raise RuntimeError("Insufficient unique, sample-exact audio matches across 30 seconds")
    errors = [heard_ms - wall_ms for _, wall_ms, _, heard_ms in anchors]
    span = round(max(errors) - min(errors), 3)
    print(f"{len(anchors)} exact PCM anchors, frame {anchors[0][0]} to {anchors[-1][0]}, "
          f"device vs frame-clock drift range {span:.3f} ms")
    report = {"anchors_frame_wall_mixed_heard_ms": anchors, "range_ms": span, "timing": stats}
    (folder / "movie.json").write_text(json.dumps(report, indent=2) + "\n")
    if (max(errors) - min(errors) > 1000 / 60 or stats["drops"] or stats["underruns"] or
            stats["discarded_s"] or stats["over100"] or stats.get("present_over100") or
            stats["chip_sha256"] != "2a0374cdeb08b102b872240e7443e01ddf3af19e08486052582a9c6218f187de"):
        raise RuntimeError("Boot or playback fault; see movie.json for anchors and session totals")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    movie(parser.parse_args().folder)
