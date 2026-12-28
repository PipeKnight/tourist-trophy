"""Measure audio drift during an untouched 46-second NTSC or PAL boot."""
import argparse
import csv
import json
from pathlib import Path
import re
import wave

from check_timing import interruptions, presentation_fault
from field_audio import movie_positions
from probe import verify
from routes import timing
from translate import EUROPE, USA, video_mode


# The public v12 hashes are only for explicit comparison of archived captures.
V13_MOVIES = {}


def movie(folder, *, legacy=False):
    log = (folder / "boot.log").read_text(errors="replace")
    pal = f" {EUROPE} --disc " in log
    program, hz, skipped = (EUROPE, 50, 5) if pal else (USA, 60, 6)
    frames = hz * 46
    pictures = frames - skipped
    verify(folder, frames, captures=False)
    expected = ("8cc1ede82cb24391c71f66ebc044e0fbec47968ab889c907ce0cca1714dba4a0" if pal else
                "2a0374cdeb08b102b872240e7443e01ddf3af19e08486052582a9c6218f187de")
    if (f" {program} --disc " not in log or f" {video_mode(program)} " not in log or
            "--press " in log or "--load-state" in log or "[ipu] bad code" in log or
            not re.search(r"\[ipu\] commands: .* 2:\d{7,}", log)):
        raise RuntimeError("Expected uninterrupted opening movie decoding")
    stats = timing(folder)
    if ((stats["frames"], stats["intervals"], stats["pictures"]) != (frames, frames - 1, pictures) or
            f"[pace] {pictures} new pictures in {frames} refreshes" not in log or
            f"gaps of 1 refresh {pictures-1}, 2 0, 3 0, 4 or more 0;" not in log):
        raise RuntimeError(f"Expected the {frames}-frame timed boot with a formatted card")
    problem = presentation_fault(stats, pictures)
    if problem:
        raise RuntimeError(f"Opening movie: {problem}")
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
    if legacy:
        positions = {n: len(chip) - (frames-n)*(48000//hz)*4 for n in range(10*hz, frames, hz)}
    else:
        with (folder / "pushes.txt").open() as events:
            positions = movie_positions(events, chip, pal=pal)
        expected = V13_MOVIES.get(program)
    anchors = []
    for frame, offset in positions.items():
        snippet = chip[offset:offset+512*4]
        if len(snippet) != 512*4 or len(set(snippet)) < 32:
            continue
        matches = [tap.find(snippet) for tap in (mixed, heard)]
        if any(pos < 0 or pos % 4 or tap.find(snippet, pos+1) >= 0
               for tap, pos in zip((mixed, heard), matches)):
            continue
        anchors.append((frame, clock[frame], *(pos / 192 for pos in matches)))
    if len(anchors) < 30 or anchors[-1][0] - anchors[0][0] < 30 * hz:
        raise RuntimeError("Insufficient unique, sample-exact audio matches across 30 seconds")
    errors = [heard_ms - wall_ms for _, wall_ms, _, heard_ms in anchors]
    span = round(max(errors) - min(errors), 3)
    print(f"{len(anchors)} exact PCM anchors, frame {anchors[0][0]} to {anchors[-1][0]}, "
          f"device vs frame-clock drift range {span:.3f} ms")
    report = {"anchors_frame_wall_mixed_heard_ms": anchors, "range_ms": span, "timing": stats,
              "field_rate": hz if legacy or pal else 60000/1001,
              "chip_offset_bytes": positions, "expected_chip_sha256": expected}
    (folder / "movie.json").write_text(json.dumps(report, indent=2) + "\n")
    if expected is None:
        raise RuntimeError(f"Unverified v13 opening movie for {program}: {stats['chip_sha256']}; see movie.json")
    if not legacy and len(anchors) != 36:
        raise RuntimeError("Missing one or more v13 movie landmarks; see movie.json")
    if (max(errors) - min(errors) > 1000 / hz or interruptions(stats) or
            stats["chip_sha256"] != expected):
        raise RuntimeError("Boot or playback fault; see movie.json for anchors and session totals")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--legacy", action="store_true", help="check an archived public v12 capture")
    movie(**vars(parser.parse_args()))
