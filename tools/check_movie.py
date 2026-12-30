"""Measure audio drift during an untouched 46-second NTSC or PAL boot."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import wave

from check_timing import (capture_flags, check_timed_outputs, interruptions, native_captures,
                          presentation_fault, speed_fault)
from field_audio import movie_positions, stopped
from probe import verify
from retail_clocks import RELEASED
from routes import audio_events, audio_gaps, presentation_ns, timing, verify_route_card
from translate import EUROPE, USA, video_mode


def check_presenter(log, stats, pictures, software):
    if not software:
        problem = presentation_fault(stats, pictures)
        if problem:
            raise RuntimeError(f"Opening movie: {problem}")
        return
    # CPU GS has no GPU dispatch counter. Require every SDL return and
    # explicit software selection, never an automatic hardware fallback.
    if (not re.search(r"^\[env\] .* PS2_GS=cpu(?: |$)", log, re.M) or
            "[gs] WebGPU unavailable" in log or "[gpu] graphics API:" in log or
            "[window] presenting through SDL" not in log or stats["displays"] is not None or
            stats["presenter"] != "SDL" or stats.get("presents") != pictures):
        raise RuntimeError("Expected explicit CPU GS with every picture presented through SDL")


def drift_metrics(anchors, hz):
    """Return the full drift range and the first prefix exceeding one frame."""
    # Six ticks per microsecond represent both the wall clock and each
    # 48 kHz stereo frame (125 ticks) exactly, including the NTSC limit.
    errors = [round(heard * 48) * 125 - round(wall * 1000) * 6
              for _, wall, _, heard in anchors]
    span = round((max(errors) - min(errors)) / 6000, 3)
    low = high = errors[0]
    for i, error in enumerate(errors[1:], 1):
        low, high = min(low, error), max(high, error)
        if (high - low) * hz > 6_000_000:
            # Missing PCM matches can make this interval longer than a second.
            previous, current = anchors[i-1], anchors[i]
            wall, mixed, heard = (current[k] - previous[k] for k in (1, 2, 3))
            return span, dict(previous_frame=previous[0], frame=current[0],
                              range_ms=round((high - low) / 6000, 3), wall_ms=round(wall, 3),
                              mixed_ms=round(mixed, 3), heard_ms=round(heard, 3),
                              change_ms=round((error - errors[i-1]) / 6000, 3))
    return span, None


def shared_frames(a, b):
    """Count complete matching 16-bit stereo frames, including a partial last chunk."""
    shared = min(len(a), len(b))
    for pos in range(0, shared, 4096):
        end = min(pos + 4096, shared)
        if a[pos:end] != b[pos:end]:
            return next(i for i in range(pos, end) if a[i] != b[i]) // 4
    return shared // 4


def device_silence(mixed, heard):
    """Identify a single unambiguous internal insertion of silent stereo frames."""
    extra = len(heard) - len(mixed)
    if extra <= 0 or extra % 4 or len(mixed) % 4:
        return None
    start = shared_frames(mixed, heard) * 4
    # Require sound on both sides. Adjacent silence in the mix would make
    # the first sample of the insertion ambiguous. Exclude shutdown tails.
    if (not start or start == len(mixed) or not any(mixed[start-4:start]) or
            any(memoryview(heard)[start:start+extra]) or
            memoryview(heard)[start+extra:] != memoryview(mixed)[start:]):
        return None
    return dict(start_frame=start // 4, silent_frames=extra // 4,
                resumed_frame=(start + extra) // 4, matching_suffix_frames=(len(mixed) - start) // 4)


def audio_alignment(chip, mixed, anchors, hz, *, positions=None):
    """Separate sample changes from a clock slip between two PCM matches."""
    # WSOLA can select the natural continuation for every hop even when
    # the runtime reports stretching. Compare the actual shared prefix.
    intervals = []
    for a, b in zip(anchors, anchors[1:]):
        # A missing anchor can span several guest seconds. Positions come
        # from exact stereo sample indices converted to ms at 48 kHz.
        # NTSC fields of ps2nr have no whole number of samples: use the measured byte positions.
        guest = (positions[b[0]] - positions[a[0]]) // 4 if positions else (b[0] - a[0]) * (48000 // hz)
        mix = round(b[2] * 48) - round(a[2] * 48)
        heard = round(b[3] * 48) - round(a[3] * 48)
        intervals.append(dict(previous_frame=a[0], frame=b[0], mix_extra_frames=mix-guest,
                              device_extra_frames=heard-mix,
                              wall_extra_ms=round(b[1] - a[1] - guest / 48, 3)))
    return dict(matching_prefix_frames=shared_frames(chip, mixed), compared_frames=min(len(chip), len(mixed)) // 4,
                largest_wall_change=max(intervals, key=lambda x: abs(x["wall_extra_ms"])),
                sample_shifts=[x for x in intervals if x["mix_extra_frames"] or x["device_extra_frames"]])


def marker_drift(path, anchors, frames, hz, *, samples=None):
    """Cross-check rounded frame durations using the absolute audio marker clock."""
    markers = []
    pushed = 0
    for now, kind, number in audio_events(path):
        if kind == "32":
            if number != len(markers) or number >= frames:
                raise RuntimeError(f"Unexpected movie push after frame {number}")
            pushed += 32
            continue
        if number != len(markers) + 1:
            raise RuntimeError(f"Invalid movie marker: {number}")
        # This is the same linear 46 s boot used to locate the PCM anchors.
        # Work back from the chip length to include the partial first field.
        if samples is not None and pushed != max(0, samples - (frames-number) * (48000 // hz)):
            raise RuntimeError(f"Unexpected movie audio count at frame {number}: {pushed}")
        markers.append(now)
    if len(markers) != frames:
        raise RuntimeError(f"Incomplete movie marker clock: {path}")
    # Subtract absolute timestamps in integer microseconds.
    timed = [(n, (markers[n-1] - markers[0]) / 1000, mixed, heard)
             for n, _, mixed, heard in anchors]
    return drift_metrics(timed, hz)


def check_boot(log, *, release=None, folder=None):
    """The EE correction changes the final cycle count even with identical decoded video and PCM."""
    verify_route_card(log, expected=(391, 0, 0), folder=folder)
    # Archived timing traces can be checked without retaining a copy of the ELF.
    command = re.search(r"^\[run\] started with: (.*)$", log, re.M)[1].split()
    program = command[1]
    if program == EUROPE:
        hz, skipped, decoded = 50, 5, 1158801
    elif program == USA:
        hz, skipped, decoded = 60, 6, 1166973
    else:
        raise RuntimeError(f"Unknown movie program: {program}")
    frames = hz * 46
    pictures = frames - skipped
    cycles = stopped(log, frames)
    ipu = re.findall(r"^\[ipu\] commands: (.*)$", log, re.M)
    cadence = re.findall(r"^\[pace\] (\d+ new pictures in \d+ refreshes.*)$", log, re.M)
    if (command[1:3] != [program, "--disc"] or command.count("--disc") != 1 or
            [arg for arg in command if arg in ("--pal", "--ntsc")] != [video_mode(program)] or
            command.count("--frames") != 1 or command[-1] == "--frames" or
            command[command.index("--frames")+1] != str(frames) or
            command.count("--no-record") != 1 or
            {"--press", "--load-state", "--save-state", "--replay", "--record"}.intersection(command) or
            any(marker in log for marker in ("[state] loaded", "[state] saved", "[state] quick ",
                                             "PS2_TEST_KEYS=", "PS2_PAD_SCRIPT=")) or
            (release and cycles != RELEASED[release][program, "movie", frames]) or
            len(ipu) != 1 or (re.findall(r"(?:^| )2:(\d+)\b", ipu[0]) != [str(decoded)] if release else
                              not re.search(r"(?:^| )2:\d{7,}\b", ipu[0])) or
            "[ipu] bad code" in log or len(cadence) != 1 or
            not cadence[0].startswith(f"{pictures} new pictures in {frames} refreshes ") or
            f"gaps of 1 refresh {pictures-1}, 2 0, 3 0, 4 or more 0;" not in cadence[0]):
        raise RuntimeError(f"Expected uninterrupted {program} opening movie, {frames} frames at {cycles} cycles")
    return program, hz, skipped


CHIP = {EUROPE: "8cc1ede82cb24391c71f66ebc044e0fbec47968ab889c907ce0cca1714dba4a0",
        USA: "2a0374cdeb08b102b872240e7443e01ddf3af19e08486052582a9c6218f187de"}


# Add a digest only after separate retail captures of the ps2nr build agree.
V13_MOVIES = {}


def check_capture_settings(log, step):
    """Require the explicit CPU path, the chip tap and exactly ten capture intervals."""
    args, flags = capture_flags(log, step)
    selected = sorted(f for f in flags if f.startswith(("PS2_DUMP_AUDIO=", "PS2_EE_LIVE=", "PS2_GS=")))
    if (selected != ["PS2_DUMP_AUDIO=chip.wav", "PS2_EE_LIVE=0", "PS2_GS=cpu"] or
            "[gpu] graphics API:" in log or "[gs] WebGPU unavailable" in log or
            {"--window", "--fullscreen"}.intersection(args)):
        raise RuntimeError("Expected headless CPU GS captures with static EE and chip audio")


def captures(folder, *, release):
    """Check ten CPU GS captures and chip audio separately from the timed benchmark. No ps2nr references yet."""
    log = (folder / "boot.log").read_text(errors="replace")
    program, hz, _ = check_boot(log, release=release, folder=folder)
    frames = hz * 46
    verify(folder, frames, captures=False)
    check_capture_settings(log, frames // 10)
    images = ("a841745178a99deac26fde4c43c2ee99b5a2fae98d0b35af7f6c378360805c45" if program == EUROPE else
              "625687c6d81d0bfccd212bbbe533fc54007bf126e30d34ea3b9c83274e5cfd17")
    native_captures(folder, program, 0, frames, frames // 10, "CPU movie", expected_manifest=images)
    with wave.open(str(folder / "chip.wav")) as audio:
        samples = 2201472 if program == EUROPE else 2201152
        if ((audio.getframerate(), audio.getnchannels(), audio.getsampwidth(), audio.getnframes()) !=
                (48000, 2, 2, samples) or hashlib.sha256(audio.readframes(samples)).hexdigest() != CHIP[program]):
            raise RuntimeError("Different movie PCM")
    print(f"{program}: 10 CPU captures and {samples} stereo frames matched; no timing verdict")


def movie(folder, *, software=False, release=None):
    log = (folder / "boot.log").read_text(errors="replace")
    program, hz, skipped = check_boot(log, release=release)
    pal = program == EUROPE
    check_timed_outputs(log)
    frames = hz * 46
    pictures = frames - skipped
    verify(folder, frames, captures=False)
    stats = timing(folder)
    if (stats["frames"], stats["intervals"], stats["pictures"]) != (frames, frames - 1, pictures):
        raise RuntimeError(f"Expected the {frames}-frame timed boot with a formatted card")
    check_presenter(log, stats, pictures, software)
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
    expected = CHIP[program] if release else V13_MOVIES.get(program)
    if release:
        positions = {n: len(chip) - (frames-n)*(48000//hz)*4 for n in range(10*hz, frames, hz)}
    else:
        with (folder / "pushes.txt").open() as events:
            positions = movie_positions(events, chip, pal=pal)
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
    span, drift = drift_metrics(anchors, hz)
    print(f"{len(anchors)} exact PCM anchors, frame {anchors[0][0]} to {anchors[-1][0]}, "
          f"device vs frame-clock drift range {span:.3f} ms")
    alignment = audio_alignment(chip, mixed, anchors, hz, positions=None if release else positions)
    if stats["underruns"] == 1 and not stats["shutdown_s"]:
        silence = device_silence(mixed, heard)
        if silence:
            alignment["device_silence"] = silence
            print("Single silent interval in device output (zero-based stereo frames):", silence)
    report = {"anchors_frame_wall_mixed_heard_ms": anchors, "range_ms": span, "timing": stats,
              "field_rate": hz if release or pal else 60000/1001, "chip_offset_bytes": positions,
              "expected_chip_sha256": expected, "audio_alignment": alignment}
    print(f"Chip/mix identical prefix: {alignment['matching_prefix_frames']} of "
          f"{alignment['compared_frames']} shared stereo frames; "
          f"{len(alignment['sample_shifts'])} anchor intervals with sample shifts")
    # FrameLog rounds each interval to 0.01 ms. PushLog samples the same
    # counter just before FrameLog and records absolute times to 1 us.
    # The two observations need not coincide, especially during a stall.
    if (folder / "pushes.txt").is_file():
        marker_span, crossing = marker_drift(folder / "pushes.txt", anchors, frames, hz,
                                             samples=len(chip)//4 if release else None)
        report["marker_range_ms"] = marker_span
        if crossing:
            report["marker_first_drift"] = crossing
        print(f"Device vs audio marker drift range {marker_span:.3f} ms")
    if drift:
        # A short wake-up delay can move PCM anchors without a 100 ms stall.
        interval = (r for r in rows if drift["previous_frame"] < int(r["frame"]) <= drift["frame"])
        worst = max(interval, key=lambda r: float(r["wall_ms"]))
        frame = int(worst["frame"])
        drift.update(worst_frame=frame, worst_ms=float(worst["wall_ms"]))
        if (folder / "pushes.txt").is_file():
            drift["audio_gaps"] = audio_gaps(folder / "pushes.txt", {frame}).get(frame)
        report["first_drift"] = drift
        print("First anchor outside one frame of drift:", drift)
    # SDL may coalesce flips. Only map a return to a refresh when none
    # are missing, and keep the presentation clock separate from pacing.
    if stats["presents"] == pictures:
        returns = presentation_ns(folder, stats["presenter"])
        # Three ticks per nanosecond, 62,500 ticks per stereo frame.
        offsets = [round(heard_ms * 48) * 62500 - 3 * returns[frame - skipped - 1]
                   for frame, _, _, heard_ms in anchors]
        report["present_range_ms"] = round((max(offsets) - min(offsets)) / 3_000_000, 3)
        print(f"Device vs presentation return drift range {report['present_range_ms']:.3f} ms")
    speed = speed_fault(stats["intervals"], stats["wall_s"], hz)
    if speed:
        report["speed_fault"] = speed
        print("Outside original speed:", speed)
    (folder / "movie.json").write_text(json.dumps(report, indent=2) + "\n")
    if expected is None:
        raise RuntimeError(f"Unverified v13 opening movie for {program}: {stats['chip_sha256']}; see movie.json")
    if not release and len(anchors) != 36:
        raise RuntimeError("Missing one or more v13 movie landmarks; see movie.json")
    if speed or drift or interruptions(stats) or stats["chip_sha256"] != expected:
        raise RuntimeError("Boot or playback fault; see movie.json for anchors and session totals")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--release", choices=RELEASED, help="archived capture of this released version")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--software", action="store_true", help="require CPU GS and one SDL return per picture")
    mode.add_argument("--captures", action="store_true", help="untimed CPU GS, --every 276 (US) or 230 (PAL)")
    args = parser.parse_args()
    if args.captures:
        if not args.release:
            parser.error("--captures needs --release: there are no verified ps2nr captures yet")
        captures(args.folder, release=args.release)
    else:
        movie(args.folder, software=args.software, release=args.release)
