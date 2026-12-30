"""Locate the exact 32-frame SPU2 batches at each VBlank in a continuous recording."""
import math
import re
import wave
from hashlib import sha256


def field_lengths(events, fields):
    """Count stereo bytes at each refresh, including both visits after a rewind."""
    sequence = iter(fields)
    target, count, previous = next(sequence, None), 0, 0.0
    for line in events:
        wall, size, queued, frame = line.split()
        wall, queued, frame = float(wall), float(queued), int(frame)
        if not (math.isfinite(wall) and wall >= previous and math.isfinite(queued) and queued >= 0):
            raise ValueError(f"Bad SPU2 timestamp or queue: {line}")
        previous = wall
        if target is None:
            raise ValueError("Trailing SPU2 event")
        if size == "32" and frame == target-1:
            count += 128
        elif size == "100000" and frame == target:
            yield target, count
            target, count = next(sequence, None), 0
        else:
            raise ValueError(f"Unexpected SPU2 event for field {target}: {line}")
    if target is not None:
        raise ValueError("Incomplete field log")


def field_offsets(events, pcm, *, first, last):
    """Map the last completed guest field to its byte offset in stereo S16 PCM."""
    if not 0 <= first < last:
        raise ValueError("Invalid field interval")
    offsets = {first: 0}
    for frame, count in field_lengths(events, range(first+1, last+1)):
        offsets[frame] = offsets[frame-1]+count
    if offsets[last] != len(pcm):
        raise ValueError("Incomplete field log or chip recording")
    return offsets


def check_span(pcm, *, first, last, pal):
    """Check a running chip's duration; batch phase is unknown at each endpoint."""
    fifths = 4800 if pal else 4004
    if (not 0 <= first < last or len(pcm) % 128 or not any(pcm) or
            abs(5*len(pcm) - 4*(last-first)*fifths) > 4*5*32):
        raise ValueError(f"Unexpected SPU2 recording for fields {first} to {last}")


def active_tail(reference, offsets, *, start, last, pal):
    """Bound each measured position relative to a field after oscillator startup."""
    if not 0 <= start < last or offsets[last] != len(reference) or not 0 <= offsets[start] < len(reference):
        raise ValueError("Missing audio segment")
    tail = reference[offsets[start]:]
    check_span(tail, first=start, last=last, pal=pal)
    fifths = 4800 if pal else 4004
    for frame in range(start+1, last+1):
        for origin in (start, frame-1):
            diff = offsets[frame]-offsets[origin]
            if diff % 128 or abs(5*diff - 4*(frame-origin)*fifths) > 4*5*32:
                raise ValueError(f"Unexpected SPU2 clock at field {frame}")
    return tail


def chip(folder, name="chip"):
    with wave.open(str(folder / f"{name}.wav")) as audio:
        if (audio.getframerate(), audio.getnchannels(), audio.getsampwidth()) != (48000, 2, 2):
            raise RuntimeError(f"Unexpected audio format: {folder}/{name}.wav")
        data = audio.readframes(audio.getnframes())
        if len(data) != 4 * audio.getnframes():
            raise RuntimeError(f"Truncated audio: {folder}/{name}.wav")
        return data


def measured_audio(folder, *, first, last, pal, active_from=None):
    """Validate a windowed capture; a cold boot can start the oscillator late."""
    data = chip(folder)
    with (folder / "pushes.txt").open() as events:
        offsets = field_offsets(events, data, first=first, last=last)
    active_tail(data, offsets, start=first if active_from is None else active_from, last=last, pal=pal)
    return data, offsets


def stopped(log, last):
    results = re.findall(r"^\[ee\] stopped after (.+)$", log, re.M)
    if len(results) != 1:
        raise ValueError("Expected one guest stop")
    match = re.fullmatch(rf"{last} frames, ([1-9]\d*) cycles: frame limit reached", results[0])
    if not match:
        raise ValueError(f"Unexpected stop: {results[0]}")
    return int(match[1])


def race_reference(folder, first, last, pal):
    """Measure an uninterrupted run, independent of the restore and its selected renderer."""
    log = (folder / "boot.log").read_text(errors="replace")
    size_kb = (folder/"checkpoint.state").stat().st_size >> 10
    expected = f"{first} to checkpoint.state ({size_kb} KB)"
    if (not size_kb or "[state] loaded frame" in log or "[state] quick load" in log or
            re.findall(r"^\[state\] saved frame (.+)$", log, re.M) != [expected]):
        raise ValueError("Expected a single checkpoint during uninterrupted play")
    samples = chip(folder)
    with (folder / "pushes.txt").open() as events:
        offsets = field_offsets(events, samples, first=0, last=last)
    if not offsets[first]:
        raise ValueError("Missing pre-checkpoint audio")
    tail = active_tail(samples, offsets, start=first, last=last, pal=pal)
    lengths = [offsets[n]-offsets[n-1] for n in range(first+1, last+1)]
    return stopped(log, last), tail, lengths


def verify_race(folder, reference, first, last, *, window):
    cycles, tail, lengths = reference
    log = (folder / "boot.log").read_text(errors="replace")
    if ("[state] quick load" in log or re.findall(r"^\[state\] loaded frame (.+)$", log, re.M) != [str(first)] or
            stopped(log, last) != cycles or chip(folder) != tail):
        raise ValueError(f"Restore differs from continuous ride: {folder}")
    if window:
        with (folder / "pushes.txt").open() as events:
            if [size for _, size in field_lengths(events, range(first+1, last+1))] != lengths:
                raise ValueError(f"Different SPU2 batches after restore: {folder}")
    return sha256(tail).hexdigest()


def movie_positions(events, samples, *, pal):
    """Keep 36 picture landmarks; base their exact sample positions on the chip trace."""
    step = 50 if pal else 60
    last = 46*step
    offsets = field_offsets(events, samples, first=0, last=last)
    active_tail(samples, offsets, start=10*step, last=last, pal=pal)
    return {frame: offsets[frame] for frame in range(10*step, last, step)}


def resume_tail(rewind, prefix, *, first, save, load, last, pal):
    """Split headless F8 output using a separate run stopped at the load frame."""
    if not first < save < load < last or not rewind.startswith(prefix):
        raise ValueError("Unexpected pre-load audio")
    check_span(prefix, first=first, last=load, pal=pal)
    tail = rewind[len(prefix):]
    check_span(tail, first=save, last=last, pal=pal)
    return tail


def quick_pcm(reference, offsets, *, start, pal):
    """Use the continuous timeline to predict startup and live Quick playback."""
    if not 0 < offsets[start] < offsets[480] < len(reference):
        raise ValueError("Missing Quick audio segment")
    tail = active_tail(reference, offsets, start=start, last=600, pal=pal)
    return tail, reference[:offsets[480]]+tail


def verify_quick(reference, offsets, actual, *, start, pal, action, events=None):
    """Require the exact continuous samples and field order on both sides of F8."""
    tail, rewind = quick_pcm(reference, offsets, start=start, pal=pal)
    expected = {"load": tail, "rewind": rewind, "threaded": rewind, "rollback": reference}[action]
    if actual != expected:
        raise ValueError(f"Guest PCM changed during {action}")
    if action == "load" and events is None:
        return  # Headless startup has no device log.
    if events is None:
        raise ValueError(f"Missing SPU2 log for {action}")
    fields = list(range(start+1 if action == "load" else 1, 601))
    if action in ("rewind", "threaded"):
        fields[480:] = range(start+1, 601)
    for i, (frame, length) in enumerate(field_lengths(events, fields), 1):
        if length != offsets[frame]-offsets[frame-1]:
            raise ValueError(f"Unexpected SPU2 batch count at refresh {i}, frame {frame}")
