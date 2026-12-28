"""Locate the exact 32-frame SPU2 batches at each VBlank in a continuous recording."""
import math


def field_offsets(events, pcm, *, first, last):
    """Map the last completed guest field to its byte offset in stereo S16 PCM."""
    offsets = {first: 0}
    field, count, previous = first, 0, 0.0
    for line in events:
        wall, size, queued, frame = line.split()
        wall, queued, frame = float(wall), float(queued), int(frame)
        if not (math.isfinite(wall) and wall >= previous and math.isfinite(queued) and queued >= 0):
            raise ValueError(f"Bad SPU2 timestamp or queue: {line}")
        previous = wall
        if field >= last:
            raise ValueError("Trailing SPU2 event")
        if size == "32" and frame == field:
            count += 32
        elif size == "100000" and frame == field+1:
            field += 1
            offsets[field] = 4*count
        else:
            raise ValueError(f"Unexpected SPU2 event after field {field}: {line}")
    if field != last or 4*count != len(pcm):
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
