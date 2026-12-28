"""Locate the exact 32-frame SPU2 batches at each VBlank in a continuous recording."""
import math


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
    offsets = {first: 0}
    for frame, count in field_lengths(events, range(first+1, last+1)):
        offsets[frame] = offsets[frame-1]+count
    if offsets[last] != len(pcm):
        raise ValueError("Incomplete field log or chip recording")
    return offsets


def quick_pcm(reference, offsets, *, start, pal):
    """Use the continuous timeline to predict startup and live Quick playback."""
    if offsets[600] != len(reference) or not 0 < offsets[start] < offsets[480] < len(reference):
        raise ValueError("Missing Quick audio segment")
    # 48 kHz at 60000/1001 or 50 Hz. The oscillator can start part-way
    # through boot, so bound the error from a measured field after startup.
    fifths = 4800 if pal else 4004
    for frame in range(start+1, 601):
        diff = offsets[frame]-offsets[start]
        if abs(5*diff - 4*(frame-start)*fifths) > 4*5*32:
            raise ValueError(f"Unexpected SPU2 clock at field {frame}")
    tail = reference[offsets[start]:]
    if not any(tail):
        raise ValueError("Silent Quick reference")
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
