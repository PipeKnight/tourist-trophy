"""Reproduce disc-specific menu routes, using only private disposable profiles."""
import argparse
import array
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import wave

from probe import verify
from translate import EUROPE, program_in, video_mode


LAGUNA = (
    "420:cross:12", "540:right:12", "600:cross:12", "1200:start:12", "1560:start:12",
    *(f"{frame}:cross:12" for frame in range(1800, 3241, 240)), "3660:cross:12",
)
DRIVE = ("4100:cross:1000", "5100:square:300")
FIRST_SCHOOL = (
    "1200:start:12", "1560:down:12", "1680:cross:12", "2460:cross:12",
    "2700:cross:12", "2940:cross:12",
)
# After the first award, TT boots straight to the garage icon in TT World.
SCHOOL = ("1200:start:12", "1740:left:12", "1860:up:12", "2100:cross:12", "2400:cross:12", "2640:cross:12")
RANKINGS = (*SCHOOL, "3600:right:12", "3720:right:12", "3900:cross:12")
BRAKING = (*FIRST_SCHOOL, "3180:cross:12", "3420:cross:12", "3660:cross:12",
           "3900:cross:1439", "5339:square:300", "6420:down:12", "6480:cross:12",
           "7740:triangle:12", "7980:triangle:12", "8220:triangle:12")
TSUKUBA = (
    "1200:start:12", "1560:cross:12", "1800:cross:12", "1920:right:10", "1980:right:10",
    "2100:cross:12", "2220:right:12", "2280:right:12", "2400:cross:12", "2640:cross:12",
    "2880:cross:12", "3120:cross:12", "3360:cross:12", "3780:cross:12",
    "4040:cross:300", "4340:square:300",
)
MOTEGI = (
    "1200:start:12", "1560:cross:12", "1800:cross:12",
    *(f"{frame}:right:10" for frame in range(1980, 2461, 60)),
    *(f"{frame}:cross:12" for frame in range(2580, 3781, 240)),
    "4200:cross:12", "4450:cross:10400",
)
SAVE_REPLAY = (*MOTEGI, "15840:start:12", "16140:right:12", "16260:right:12", "16380:right:12",
               "16560:cross:12", "16920:cross:12", "17340:cross:12", "17700:cross:12")
PLAY_REPLAY = ("1200:start:12", "1560:down:12", "1680:down:12", "1800:cross:12",
               "2460:right:12", "2700:cross:12", "2820:right:12", "2940:cross:12")
SAVE_PHOTO = (*MOTEGI, "19860:start:12", "20160:right:12", "20280:right:12", "20580:cross:12",
              "22440:left:12", "22680:cross:12", "23340:cross:12", "24300:start:12",
              "24720:cross:12", "25080:cross:12")
# Enter and leave License School to reproduce the first TT World autosave.
PHOTO_LAB = ("1200:start:12", "1560:down:12", "1680:cross:12", "2700:cross:12", "3180:cross:12",
             "3720:triangle:12", "4080:down:12", "4200:right:12", "4320:cross:12", "4800:cross:12",
             "5400:down:12", "5580:cross:12", "5760:right:12", "6000:cross:12", "6180:right:12",
             "6300:cross:12")
OPTIONS = ("1200:start:12", "1560:down:12", "1680:down:12", "1800:down:12",
           "1920:down:12", "2040:cross:12")
SAVE_WIDE = (*OPTIONS, "2640:right:12", "2760:right:12", "2880:cross:12", "3120:cross:12",
             "3240:down:12", "3360:cross:12", *(f"{frame}:down:12" for frame in range(3600, 3961, 120)),
             "4140:cross:12", "4500:triangle:12", "4860:cross:12", "5400:down:12",
             "5580:cross:12", "5820:right:12", "6060:cross:12", "6660:cross:12")
MUSIC = (*OPTIONS[:4], "1920:cross:12", "2760:right:12", "2880:down:12",
         "3000:cross:12", "3120:right:12", "3240:cross:12", "4020:down:12", "4140:cross:12")
TIME_TRIAL = ("1200:start:12", "1560:cross:12", "1680:right:12", "1740:right:12",
              *(f"{frame}:cross:12" for frame in range(1860, 3541, 240)),
              "3960:cross:12", "4140:cross:540")
SUZUKI = (*TIME_TRIAL[:7], *(f"{frame}:right:12" for frame in range(2580, 3301, 240)),
          *(f"{frame}:cross:12" for frame in range(3540, 4261, 240)),
          "4920:cross:12", "5040:cross:1380", "5160:select:12", "5700:circle:240", "6180:select:12")
MOTEGI_CAMERAS = (*TIME_TRIAL[:5], *(f"{frame}:right:10" for frame in range(2040, 2521, 60)),
                  *(f"{frame}:cross:12" for frame in range(2640, 4081, 240)),
                  "4500:cross:12", "4680:cross:2900",
                  *(f"{frame}:select:12" for frame in range(5220, 6841, 540)))
CREATE = (
    "660:cross:12", "1160:left:12", "1220:cross:12", "1280:start:12",
    "1340:cross:12", "1620:right:12", "1680:cross:12", "2160:cross:12",
    "2820:cross:12", "3060:cross:12", "3300:cross:12", "3540:cross:12",
    "3780:right:12", "3840:cross:12",
)

# The European first boot asks for a language. Its default track is Tsukuba,
# not Laguna Seca. Once the profile is saved, the language prompt is skipped.
PAL_CREATE = ("300:cross:12", *CREATE[:8], "2340:right:12", "2460:cross:12", *CREATE[8:])
PAL_ARCADE = ("300:cross:12", "660:cross:12", "780:right:12", "840:cross:12",
              "1440:start:12", "1800:start:12", "2045:cross:12")
PAL_TSUKUBA = (*PAL_ARCADE, *(f"{frame}:cross:12" for frame in range(2280, 3481, 240)),
               "3900:cross:12")
PAL_DRIVE = ("4340:cross:400", "4740:square:300")
PAL_MOTEGI = (*MOTEGI[:3], *(f"{frame}:right:10" for frame in range(1980, 2341, 60)),
              *(f"{frame}:cross:12" for frame in range(2460, 3661, 240)),
              "4080:cross:12", "4300:cross:9000")
PAL_SAVE_REPLAY = (*PAL_MOTEGI, "13500:start:12", "13800:right:12", "13920:right:12", "14040:right:12",
                   "14220:cross:12", "14580:cross:12", "15000:cross:12", "15360:cross:12")


def cardless_motegi(program):
    # PAL adds the language screen before Arcade. Track selection starts
    # 240 frames later without a profile; preserve every button duration.
    if program == EUROPE:
        return (*PAL_ARCADE, *(f"{int(frame) + 240}:{press}" for frame, press in
                              (item.split(":", 1) for item in PAL_MOTEGI[3:])))
    return (*LAGUNA[:6], *MOTEGI[3:])


def presses(route):
    return [arg for press in route for arg in ("--press", press)]


LOW_SPEC = ("low-spec", "low-spec-single")


def set_scale(env, scale, fullscreen):
    if scale in LOW_SPEC:
        env.update(PS2_AUTO_SCALE="0", PS2_SCALE="1", PS2_NO_VU_THREAD="1", PS2_HW_CHECK_THREADS="0",
                   PS2_VU_LIVE_JOBS="1", PS2_EE_LIVE_JOBS="1")
        if scale == "low-spec-single":
            env["PS2_ONE_THREAD"] = "1"
        if not fullscreen:
            env.setdefault("PS2_WINDOW_SIZE", "640x480")
    elif scale:
        env["PS2_SCALE"] = "2" if scale == "auto" else scale
        env["PS2_AUTO_SCALE"] = "1" if scale == "auto" else "0"


def set_vsync(env, vsync):
    if vsync:
        env["PS2_PRESENT_MODE"] = "fifo" if vsync == "on" else "immediate"
        # SDL_CreateRenderer also handles fallback after a failed surface attach.
        env["SDL_RENDER_VSYNC"] = "1" if vsync == "on" else "0"


def wheel_profile(out):
    # SDL 2.32.10 on Windows. Map independent stick axes as pedals so
    # falling back to the GameController triggers cannot satisfy this test.
    guid = "ff00755170733272756e207669007601-0"
    bindings = ("0 0 -32768", "0 0 32767", "3 0 32767", "1 0 32767",
                "9 0 0", "10 0 0", "1 0 0", "0 0 0", "6 0 0")
    (out / "wheel.ini").write_text("wheel-v1 0 100\n" + "".join(f"{guid} {b}\n" for b in bindings))
    (out / "pad.txt").write_text(
        "4098 plug 0\n4100 axis 0 righty 16384 60\n4120 axis 0 leftx -32768 5\n"
        "4130 axis 0 leftx 32767 5\n4160 axis 0 righty 32767 75\n"
        "4250 axis 0 lefty 32767 325\n4525 unplug 0\n4530 plug 0\n"
        "4543 axis 0 lefty 28000 20\n4572 unplug 0\n")


def shift_pad(out, offset):
    """Keep durations and analog values intact when starting at a later checkpoint."""
    path = out / "pad.txt"
    lines = [line.split(" ", 1) for line in path.read_text().splitlines()]
    path.write_text("".join(f"{int(frame) + offset} {event}\n" for frame, event in lines), encoding="ascii")


def verify_input(out, wheel, classic=False, offset=0):
    text = (out / "boot.log").read_text(errors="replace")
    pattern = (r"\[pad\] frame (\d+) port 1 buttons (\w+) .*?, left stick (\d+) 128,"
               r" right stick 128 128, lt (\d+) rt (\d+)")
    events = [" ".join([str(int(frame) - offset), *values]) for frame, *values in re.findall(pattern, text)
              if int(frame) >= 4100 + offset]
    if classic:
        # SDL unplug while holding Cross must release it before the new
        # controller navigates Pause, resumes the ride and brakes.
        bindings = re.findall(r"\[pad\] ps2run virtual controller 0 (.*?) port 1$", text, re.M)
        if bindings != ["(virtual) in", "unplugged from", "(virtual) in"]:
            raise RuntimeError(f"Unexpected classic pad hotplug sequence: {bindings}")
        wanted = [f"{frame} {buttons} 128 0 0" for frame, buttons in (
            (4100, "4000"), (4160, "0000"), (4200, "0008"), (4212, "0000"),
            (4320, "0040"), (4332, "0000"), (4440, "0010"), (4452, "0000"),
            (4560, "4000"), (4572, "0000"), (4680, "8000"), (4980, "0000"))]
    elif wheel:
        wanted = ["4100 4000 128 0 128", "4120 4000 0 0 128", "4125 4000 128 0 128",
                  "4130 4000 255 0 128", "4135 4000 128 0 128", "4160 4000 128 0 255",
                  "4235 0000 128 0 0", "4250 8000 128 255 0", "4525 0000 128 0 0",
                  "4543 8000 128 218 0", "4563 0000 128 0 0"]
    else:
        wanted = ["4100 4000 128 0 127", "4160 4000 128 0 255",
                  "4250 8000 128 255 0", "4550 0000 128 0 0"]
    if events != wanted or "pad is in analog with pressure (id 79)" not in text:
        raise RuntimeError(f"Unexpected guest pad transitions: {events}")
    print(f"Pressure mode, {len(events)} virtual input transitions verified")


def verify_race_progress(out, first=12000):
    """Catch the sound-thread stall even when vertical blanks and EE cycles advance."""
    frames = [(int(name[6:-4]), digest) for digest, name in
              (line.split() for line in (out / "SHA256SUMS").read_text().splitlines())]
    samples = [(frame, digest) for frame, digest in frames if frame >= first]
    if len(samples) < 3 or samples[-1][0] - samples[0][0] < 600:
        raise RuntimeError(f"Need three or more samples spanning at least 600 frames after frame {first}")
    start, previous = samples[0]
    for frame, digest in samples[1:]:
        if digest != previous:
            start, previous = frame, digest
        elif frame - start >= 600:
            raise RuntimeError(f"Frozen race image from frame {start} through {frame}")


def verify_replay(out):
    """Reject the animated Replay Theater error dialog as well as a freeze."""
    verify_race_progress(out, first=3480)
    previous = None
    transitions = 0
    for path in sorted(out.glob("frame_*.ppm")):
        frame = int(path.stem[6:])
        if not 3480 <= frame <= 5220:
            continue
        # Ignore the scrolling caption and menu header. Sample a fixed grid
        # in the scene so the test works at different internal resolutions.
        _, dimensions, _, pixels = path.read_bytes().split(b"\n", 3)
        w, h = map(int, dimensions.split())
        scene = [pixels[3 * ((y*h//48)*w + x*w//64) + 1]
                 for y in range(8, 40) for x in range(64)]
        if previous is not None:
            changed = sum(abs(a-b) >= 20 for a, b in zip(previous, scene))
            if changed * 10 < len(scene):
                continue
            transitions += 1
        previous = scene
    if transitions < 2:
        raise RuntimeError("No substantial scene changes after Play; inspect Replay Theater for errors")


def single_card(log):
    """Return the sole mounted path, rejecting additional slots and malformed reports."""
    mounts = re.findall(r"^\[mc\] card in slot (.*)$", log, re.M)
    if len(mounts) != 1 or not mounts[0].startswith("1: ") or not mounts[0][3:]:
        raise RuntimeError("Expected exactly one mounted card in slot 1")
    return mounts[0][3:]


def verify_route_card(log, *, saving=False, expected=None, folder=None):
    """Require a single session using the disposable copy, even on archived runs."""
    starts = re.findall(r"^\[run\] started with: (.*)$", log, re.M)
    args = starts[0].split() if len(starts) == 1 else []
    if args.count("--memcard") != 1 or args[-1] == "--memcard" or args[args.index("--memcard")+1] != "qa.ps2":
        raise RuntimeError("Expected one launch with --memcard qa.ps2")
    reports = re.findall(r"^\[mc\] card use so far: (.*)$", log, re.M)
    allowed = {"qa.ps2"}
    if folder is not None and not saving:
        allowed.add(str(folder.resolve() / "qa.ps2"))
    if single_card(log) not in allowed or len(reports) != 1:
        raise RuntimeError("Expected one mounted qa.ps2 and one card use report")
    usage = re.fullmatch(r"(\d+) page reads, (\d+) page writes, (\d+) block erases", reports[0])
    if not usage:
        raise RuntimeError("Malformed card use report")
    counts = tuple(map(int, usage.groups()))
    if expected is not None and counts != expected:
        raise RuntimeError(f"Expected card operations {expected}, observed {counts}")
    reads, writes, erases = counts
    files = re.findall(r"^\[mc\] card file written: (.*)$", log, re.M)
    if saving:
        if not writes or not erases or not files or set(files) != {"qa.ps2"}:
            raise RuntimeError("Expected a save to the copied card")
    elif not reads or writes or erases or files:
        raise RuntimeError("Expected read-only access to the copied card")


def verify_save(out, card):
    log = (out / "boot.log").read_text(errors="replace")
    verify_route_card(log, saving=True)
    original = card.read_bytes()
    current = (out / "qa.ps2").read_bytes()
    if len(current) != 528 * 16384 or current == original:
        raise RuntimeError("The new card was not persisted")
    if not any(path.read_bytes() == original for path in (out / "qa.backups").glob("*.ps2")):
        raise RuntimeError("No matching backup of the original card")
    print("New card persisted, pre-save backup matches input")


def presentation_ns(out, presenter):
    """Keep the original nanosecond precision for whole runs and race segments."""
    rows = (out / "presents.txt").read_text().splitlines()
    clocks_ns = []
    for row in rows:
        api, value = row.split()
        ms = float(value)
        if api != presenter or not math.isfinite(ms) or ms < 0:
            raise RuntimeError(f"Unexpected presentation trace: {row}")
        # first_present.hpp writes six decimal places in milliseconds.
        # Subtract at that precision before applying the 50/100 ms limits.
        clocks_ns.append(round(ms * 1_000_000))
    return clocks_ns


def presentation(out, stats):
    # SDL may coalesce multiple completed readbacks into a single flip.
    # Count returns independently of both display dispatches and vblanks.
    clocks_ns = presentation_ns(out, stats["presenter"])
    gaps = [(b-a) / 1_000_000 for a, b in zip(clocks_ns, clocks_ns[1:])]
    # Keep one-based return numbers. SDL can merge pictures, so these
    # indices are not necessarily guest refresh numbers.
    stats["slow_returns_ms"] = {n: round(g, 3) for n, g in enumerate(gaps, 2) if g > 100}
    gaps.sort()
    if (not gaps or gaps[0] < 0 or gaps[-1] <= 0 or
            abs(clocks_ns[0] - round(stats["first_ms"] * 1_000_000)) > 6000):
        raise RuntimeError("Missing or inconsistent presentation clock")
    stats.update(presents=len(clocks_ns), present_fps=round(1000*len(gaps)/sum(gaps), 2),
                 present_worst_ms=round(gaps[-1], 3), present_over50=sum(g > 50 for g in gaps),
                 present_over100=len(stats["slow_returns_ms"]))
    for p in (50, 95, 99):
        stats[f"present_p{p}"] = round(gaps[math.ceil(len(gaps)*p/100)-1], 3)
    print(f"{len(clocks_ns)} {stats['presenter']} returns, {stats['present_fps']} per second, "
          f"worst gap {stats['present_worst_ms']} ms")
    return clocks_ns


def matches_device(mixed, heard, shutdown):
    """Only post-halt callbacks may extend the exact game mix, with a 2 ms fade to zero."""
    if not mixed or len(mixed) % 4 or len(heard) % 4:
        return False
    if not shutdown:
        return mixed == heard
    extra = len(heard) - len(mixed)
    if (extra <= 0 or abs(extra / 192000 - shutdown) > 0.000501 or
            not heard.startswith(mixed)):
        return False
    last = struct.unpack_from("<hh", mixed, len(mixed) - 4)
    count = min(96, extra // 4)
    fade = b"".join(struct.pack("<hh", *(int(v * (1 - i / count)) for v in last))
                    for i in range(1, count + 1))
    return heard.startswith(fade, len(mixed)) and not any(memoryview(heard)[len(mixed)+len(fade):])


def audio_events(path, *, run=None):
    """Read a linear push log, including a possible partial first refresh on reload."""
    # On a resumed run the first pushes carry the saved refresh number.
    previous, last, expected_samples = run if run is not None else (None, None, None)
    samples = 0
    last_us = 0
    with path.open() as stream:
        for line in stream:
            stamp, kind, waiting, number = line.split()
            clock = float(stamp) * 1_000_000
            if not math.isfinite(clock) or clock < 0 or round(clock) < last_us:
                raise RuntimeError(f"Invalid push clock: {line}")
            queue = float(waiting)
            if not math.isfinite(queue) or queue < 0:
                raise RuntimeError(f"Invalid audio queue: {line}")
            last_us = round(clock)
            frame = int(number)
            if last is not None and previous >= last:
                raise RuntimeError(f"Trailing audio event after refresh {last}: {line}")
            # Pushes use the preceding guest frame. Quick loads can change
            # it between markers and have a separate checker for that case.
            if kind == "32":
                if previous is not None and frame != previous:
                    raise RuntimeError(f"Unexpected audio push frame: {line}")
                samples += 32
            elif kind == "100000":
                if last is not None and frame != previous + 1:
                    raise RuntimeError(f"Unexpected audio marker after refresh {previous}: {line}")
                previous = frame
            else:
                raise RuntimeError(f"Unknown audio trace event: {line}")
            yield last_us, kind, frame
    # Motegi can emit an extra batch. Compare the total to the chip WAV
    # without imposing the opening movie's fixed batch schedule.
    if run is not None and (previous != last or samples != expected_samples):
        raise RuntimeError(f"Incomplete audio trace: refresh {previous}/{last}, "
                           f"{samples}/{expected_samples} stereo frames")


def audio_gaps(path, frames, *, run=None):
    """Split slow refreshes and optionally verify the whole (start, end, samples) run."""
    def ms(delta):
        return delta / 1000 if delta is not None else None

    gaps = {}
    previous = None
    pushes = []
    for end, kind, frame in audio_events(path, run=run):
        if kind == "32":
            if previous is not None and frame + 1 in frames:
                pushes.append(end)
            continue
        if frame in frames and previous is not None and previous[0] == frame - 1:
            gaps[frame] = {
                "pushes": len(pushes),
                "before_ms": ms(pushes[0] - previous[1]) if pushes else None,
                "max_between_ms": ms(max((b - a for a, b in zip(pushes, pushes[1:])), default=None)),
                "after_ms": ms(end - pushes[-1]) if pushes else None,
            }
        previous = frame, end
        pushes.clear()
        if run is None and len(gaps) == len(frames):
            break
    return gaps


def diagnostic_frames(rows, stats, leading_blanks):
    """Include display-only stalls when a route has a known 1:1 picture map."""
    frames = {int(row["frame"]) for row in rows if float(row["wall_ms"]) > 100}
    if leading_blanks is not None and stats.get("presents") == len(rows) + 1 - leading_blanks:
        for index in stats["slow_returns_ms"]:
            # The emulation thread posts a picture before pacing. A pause
            # after that post may delay the following return.
            frame = index + leading_blanks
            frames.update((frame - 1, frame))
    return frames


def timing(out):
    log = (out / "boot.log").read_text(errors="replace")
    start = re.search(r"\[state\] loaded frame (\d+)", log)
    stop = re.search(r"\[ee\] stopped after (\d+) frames", log)
    audio = re.search(r"the device got ([\d.]+) s of sound in ([\d.]+) s; the queue ran dry "
                      r"(\d+) times .*?, (\d+) samples dropped", log)
    if not audio or not stop:
        raise RuntimeError("Missing completion or audio statistics")
    with (out / "frames.txt").open() as f:
        rows = list(csv.DictReader(f, delimiter=" ", skipinitialspace=True))
    first = int(start[1]) if start else 0
    last = int(stop[1])
    ids = [int(row["frame"]) for row in rows]
    if not ids or ids[0] not in (first + 1, first + 2) or ids != list(range(ids[0], last + 1)):
        raise RuntimeError("Incomplete frame timing trace")
    wall = sorted(float(row["wall_ms"]) for row in rows)
    tail = wall[-math.ceil(len(wall) / 100):]
    if not all(math.isfinite(x) and x >= 0 for x in wall) or not sum(wall):
        raise RuntimeError("Invalid frame times")
    shown = re.search(r"\[gpu\] .*dispatches: .*display (\d+)", log)
    pace = re.search(r"\[pace\] (\d+) new pictures in (\d+) refreshes", log)
    if "[gs] WebGPU unavailable" in log or (shown and int(shown[1]) == 0):
        raise RuntimeError("GPU fallback or no display dispatches in timed run")
    if pace:
        print(f"Pictures {pace[1]}/{pace[2]} refreshes, display dispatches {shown[1] if shown else 'n/a'}")
    present = re.search(r"\[startup\] first (\w+) guest present returned ([\d.]+) ms after main", log)
    stats = {"presenter": present[1] if present else None, "first_ms": float(present[2]) if present else None}
    if present:
        print(f"First {present[1]} present returned after {present[2]} ms")
    if (out / "presents.txt").is_file() or "PS2_PRESENT_TRACE=" in log:
        presentation(out, stats)
    for p in (50, 95, 99):
        stats[f"p{p}"] = wall[math.ceil(len(wall)*p/100)-1]
    print("Wall p50/p95/p99 (ms):", stats["p50"], stats["p95"], stats["p99"])
    for field in ("wait_window_ms", "wait_sound_ms", "cpu_ms"):
        stats[field] = round(sum(float(row[field]) for row in rows), 2)
        print(f"{field}: {stats[field]:.2f}")
    # Interval deltas omit the work before the first timestamp and anything
    # still in the queue when the last timestamp is taken.
    measured = sum(int(row["interpreted"]) for row in rows)
    total = re.search(r"\[vu1\] (\d+) interpreted calls at exit", log)
    stats["interpreted"] = int(total[1]) if total else measured
    if stats["interpreted"] < measured:
        raise RuntimeError("VU total is smaller than the measured intervals")
    print("Interpreted VU calls:", stats["interpreted"])
    stretch = re.search(r"\[audio\] stretching: ([\d.]+) s of game sound played as ([\d.]+) s, "
                        r"([\d.]+) s of that stretched \(slowest tempo x[\d.]+; ([\d.]+) s at the limit", log)
    stats.update(zip(("consumed_s", "played_s", "stretched_s", "at_limit_s"),
                     map(float, stretch.groups()) if stretch else (None,) * 4))
    stats["dry_frames"] = [int(f) for f in re.findall(r"sound ran dry at frame (\d+)", log)]
    reset = re.search(r"\[audio\] discarded ([\d.]+) s of queued audio on reset", log)
    stats["discarded_s"] = float(reset[1]) if reset else 0.0
    stats["worst_frame"] = int(max(rows, key=lambda row: float(row["wall_ms"]))["frame"])
    # Only the full regional movie and Motegi boots have a verified
    # leading blank count. Reject incomplete cadence and resumed traces.
    leading_blanks = None
    if not start and pace and len(rows) == last - 1 and int(pace[2]) == last:
        blanks = {2300: 5, 16650: 5, 2760: 6, 18840: 6}.get(last)
        if (blanks is not None and int(pace[1]) == last - blanks and
                f"gaps of 1 refresh {last-blanks-1}, 2 0, 3 0, 4 or more 0;" in log):
            leading_blanks = blanks
    slow = diagnostic_frames(rows, stats, leading_blanks)
    stats["queue_min_ms"] = min(float(row["audio_ms"]) for row in rows)
    stats["queue_max_ms"] = max(float(row["audio_ms"]) for row in rows)
    shutdown = re.search(r"\[audio\] ([\d.]+) s of device callbacks after the final buffer drained during shutdown", log)
    stats["shutdown_s"] = float(shutdown[1]) if shutdown else 0.0
    chip_frames = None
    for tap in ("chip", "mixed", "heard"):
        if tap == "chip" and not (out / "chip.wav").exists() and "PS2_DUMP_AUDIO=" not in log:
            continue  # Older two-tap traces.
        with wave.open(str(out / f"{tap}.wav"), "rb") as wav:
            if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (48000, 2, 2):
                raise RuntimeError(f"Unexpected {tap} format")
            count = wav.getnframes()
            samples = wav.readframes(count)
            if len(samples) != count * 4 or not any(samples):
                raise RuntimeError(f"Silent or truncated {tap} capture")
            stats[tap + "_s"] = round(count / 48000, 4)
            stats[tap + "_sha256"] = hashlib.sha256(samples).hexdigest()
            if tap == "chip":
                chip_frames = count
            elif tap == "mixed":
                mixed = samples
            elif tap == "heard":
                stats["device_match"] = matches_device(mixed, samples, stats["shutdown_s"])
            print(f"{tap}: {count / 48000:.3f}s stereo")
    pushes = out / "pushes.txt"
    if "PS2_AUDIO_PUSHLOG=" in log and not pushes.is_file():
        raise RuntimeError(f"Missing requested audio trace: {pushes}")
    if pushes.is_file() and (chip_frames is not None or slow):
        run = (first, last, chip_frames) if chip_frames is not None else None
        gaps = audio_gaps(pushes, slow, run=run)
        if slow:
            stats["audio_gaps"] = gaps
        if stats["worst_frame"] in gaps:
            print("SPU2 pushes in the slowest refresh:", gaps[stats["worst_frame"]])
    # The first refresh only initializes the performance counter. Device
    # lifetime and measured inter-frame time cover different intervals.
    seconds = sum(wall) / 1000
    stats.update(frames=last-first, intervals=len(wall), wall_s=round(seconds, 5),
                 fps=round(len(wall)/seconds, 2), low=round(1000*len(tail)/sum(tail), 2),
                 worst=max(wall), over50=sum(x > 50 for x in wall), over100=sum(x > 100 for x in wall),
                 guest_audio_s=float(audio[1]), device_s=float(audio[2]), underruns=int(audio[3]),
                 drops=int(audio[4]), pictures=int(pace[1]) if pace else None,
                 displays=int(shown[1]) if shown else None)
    print(f"{len(wall)} frame intervals in {seconds:.2f}s: {stats['fps']:.2f} FPS, "
          f"slowest 1% {stats['low']:.2f} FPS, worst {max(wall):.2f}ms, "
          f"{stats['over50']} stalls >50ms, {stats['over100']} >100ms, "
          f"{audio[1]}s game audio in {audio[2]}s, "
          f"{audio[3]} underruns, {audio[4]} samples dropped")
    return stats


def verify_music(out, frames, hz=60):
    """Play the second library entry, then use Stop. Work backwards from the last vblank."""
    with wave.open(str(out / "chip.wav")) as audio:
        if (audio.getframerate(), audio.getnchannels(), audio.getsampwidth()) != (48000, 2, 2):
            raise RuntimeError("Unexpected Music Theater audio format")
        def second(frame):
            audio.setpos(audio.getnframes() - (frames - frame) * (48000 // hz))
            samples = array.array("h", audio.readframes(48000))
            if len(samples) != 96000:
                raise RuntimeError("Truncated Music Theater audio")
            return samples

        for frame in (3120, 3180, 4320, 4380):
            if max(map(abs, second(frame))) > 8:
                raise RuntimeError(f"Expected a quiet music player at {frame}")
        levels = []
        for frame in range(3360, 3360 + 12 * hz, hz):
            samples = second(frame)
            left, right = samples[::2], samples[1::2]
            rms = [math.sqrt(sum(v*v for v in channel) / len(channel)) for channel in (left, right)]
            if min(rms) < 100 or left == right:
                raise RuntimeError(f"Missing stereo music at {frame}")
            levels.extend(rms)
    print(f"Music Theater: quiet before/after, 12 s stereo, RMS {min(levels):.1f}–{max(levels):.1f}")


def verify_viewport(out, wide, fullscreen, requested):
    log = (out / "boot.log").read_text(errors="replace")
    surface = re.findall(r"\[video\] surface (\d+)x(\d+), viewport ([\d.]+)x([\d.]+) at "
                         r"([\d.]+),([\d.]+), aspect (\d+:\d+)", log)
    if not surface or (fullscreen and "desktop fullscreen" not in log):
        raise RuntimeError("No matching WebGPU surface")
    w, h, vw, vh, x, y, aspect = surface[-1]
    if requested and not fullscreen and f"{w}x{h}" != requested:
        raise RuntimeError(f"Requested {requested}, got {w}x{h}")
    ratio = 16/9 if wide else 4/3
    width, height = float(w), float(h)
    target_w, target_h = min(width, height * ratio), min(height, width / ratio)
    expected = (target_w, target_h, (width - target_w) / 2, (height - target_h) / 2)
    if aspect != ("16:9" if wide else "4:3") or any(
            abs(a - float(b)) > 0.02 for a, b in zip(expected, (vw, vh, x, y))):
        raise RuntimeError(f"Incorrect viewport: {surface[-1]}")
    print(f"{w}x{h}: {aspect} viewport {vw}x{vh} at {x},{y}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runner", type=Path)
    parser.add_argument("disc", type=Path)
    parser.add_argument("game", type=Path, help="directory with one prepared Tourist Trophy program")
    scripts = {"laguna": LAGUNA, "create": CREATE, "reload": (), "idle": (),
               "school": SCHOOL, "rankings": RANKINGS, "braking": BRAKING, "tsukuba": TSUKUBA,
               "motegi": MOTEGI, "save-replay": SAVE_REPLAY, "play-replay": PLAY_REPLAY,
               "save-photo": SAVE_PHOTO, "photo-lab": PHOTO_LAB,
               "options": OPTIONS, "save-wide": SAVE_WIDE, "music": MUSIC, "time-trial": TIME_TRIAL,
               "motegi-cameras": MOTEGI_CAMERAS, "suzuki": SUZUKI}
    parser.add_argument("--route", choices=scripts, default="laguna")
    parser.add_argument("--card", type=Path, help="copy an existing card for the reload route")
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--save", type=int)
    parser.add_argument("--rtc", type=int, help="fixed console clock epoch for a reproducible desktop boot")
    parser.add_argument("--frames", type=int)
    parser.add_argument("--every", type=int, default=120)
    parser.add_argument("--press", action="append", default=[])
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--desktop", action="store_true", help="use the desktop backend")
    parser.add_argument("--window", action="store_true")
    parser.add_argument("--fullscreen", action="store_true")
    parser.add_argument("--widescreen", action="store_true")
    parser.add_argument("--check-viewport", action="store_true")
    parser.add_argument("--timed", action="store_true", help="paced window, no screen capture")
    parser.add_argument("--trace-voices", action="store_true",
                        help="trace SPU2 voice activity and streamed input during an untimed desktop capture")
    parser.add_argument("--voice-bus", help="also measure a dry stereo bus, e.g. 1:22-23 (requires --trace-voices)")
    parser.add_argument("--capture-audio", action="store_true", help="also save guest PCM with screenshots")
    parser.add_argument("--trace-card", action="store_true", help="log card commands and page numbers for comparisons")
    scale = parser.add_mutually_exclusive_group()
    scale.add_argument("--auto-scale", action="store_true", help="start at 2x and enable live fallback to 1x")
    scale.add_argument("--low-spec", choices=LOW_SPEC)
    parser.add_argument("--hitch-ms", type=int, help="trace slow frames (diagnostic; changes submission timing)")
    profile = parser.add_mutually_exclusive_group()
    profile.add_argument("--classic", action="store_true", help="unplug the virtual pad, reconnect, pause and brake")
    profile.add_argument("--triggers", action="store_true", help="drive via virtual SDL triggers")
    profile.add_argument("--wheel", action="store_true", help="drive via virtual SDL wheel and pedals")
    profile.add_argument("--replay", type=Path, help="replay recorded guest pad samples from a matching state")
    parser.add_argument("--cache", type=Path, help="dedicated QA VU cache")
    parser.add_argument("--reference", type=Path)
    args = parser.parse_args()
    game = args.game.resolve(strict=True)
    program = program_in(game)
    pal = program == EUROPE
    if pal:
        scripts = {"idle": (), "create": PAL_CREATE, "reload": (), "tsukuba": PAL_TSUKUBA,
                   "motegi": PAL_MOTEGI, "save-replay": PAL_SAVE_REPLAY, "play-replay": PLAY_REPLAY,
                   "music": MUSIC}
        if args.route not in scripts:
            parser.error("PAL routes: " + ", ".join(scripts))
    track = "tsukuba" if pal else "laguna"
    no_card = ("create", track)
    if args.route != "idle" and bool(args.card) != (args.route not in no_card):
        parser.error(f"Provide --card for all routes except {' and '.join(no_card)}; optional for idle")
    virtual = args.triggers or args.wheel or args.classic
    args.window |= args.timed or virtual or args.fullscreen or args.check_viewport
    if (args.window or args.cache) and not args.desktop:
        parser.error("Use --desktop for SDL and VU cache tests")
    if virtual and args.route != track:
        parser.error(f"The virtual input script requires the {track} route")
    if args.replay and (not args.desktop or not args.resume or args.press or virtual or args.route != "laguna"):
        parser.error("Replay requires the desktop Laguna checkpoint without additional presses")
    if args.rtc is not None and (not args.desktop or args.resume or args.rtc <= 0):
        parser.error("--rtc requires a positive epoch and a fresh desktop boot")
    if args.timed and (args.reference or args.save):
        parser.error("Timing runs cannot capture frames or states")
    if args.trace_card and (not args.desktop or args.timed or not args.card):
        parser.error("Use --trace-card with --desktop and --card on an untimed route")
    if args.trace_voices and (not args.desktop or args.timed):
        parser.error("Use --trace-voices with --desktop on an untimed route")
    if args.voice_bus is not None:
        bus = re.fullmatch(r"[01]:(\d{1,2})-(\d{1,2})", args.voice_bus, re.ASCII)
        if not args.trace_voices or not bus or not 0 <= int(bus[1]) <= int(bus[2]) < 24:
            parser.error("Use --trace-voices and --voice-bus CORE:FIRST-LAST (core 0–1, voices 0–23)")
    if (args.auto_scale or args.low_spec) and not args.timed:
        parser.error("Use --timed for a paced Auto Scale or Low Spec trial")
    if args.hitch_ms is not None and (not args.timed or args.hitch_ms <= 0):
        parser.error("Hitch logging needs --timed and a positive threshold")
    read_only = args.route in ("reload", "school", "rankings", "play-replay", "music")
    if args.resume and (read_only or args.route in ("photo-lab", "save-wide")):
        parser.error("A memory card reload must start from boot")
    frames = args.frames or {"create": 5220, "laguna": 5460, "idle": 600, "reload": 1200,
                             "school": 3120, "rankings": 4620, "braking": 9120, "tsukuba": 16200,
                             "motegi": 16200, "save-replay": 18840, "play-replay": 5220,
                             "save-photo": 25620, "photo-lab": 6720, "save-wide": 7080,
                             "options": 2940, "music": 4560, "time-trial": 4740, "motegi-cameras": 7620,
                              "suzuki": 6480}[args.route]
    if pal and not args.frames:
        frames = {"tsukuba": 5340 if args.classic else 5100, "save-replay": 16650}.get(args.route, frames)
    if not 0 < args.every <= frames or args.timeout < 1:
        parser.error("Invalid frame limits or timeout")
    runner = args.runner.resolve(strict=True)
    disc = args.disc.resolve(strict=True)
    out = Path(tempfile.mkdtemp(prefix=args.route + "-", dir=game))
    print(f"Route: {out}", flush=True)
    shutil.copyfile(game / program, out / program)
    command = [runner, program, "--disc", disc, video_mode(program), "--frames", str(frames),
               "--misses", "misses.txt"]
    if args.resume:
        command.extend(["--load-state", args.resume.resolve(strict=True)])
    if args.save:
        command.extend(["--save-state", f"{args.save}:checkpoint.state"])
    if args.rtc is not None:
        command.extend(["--rtc", str(args.rtc)])
    if args.card:
        shutil.copyfile(args.card, out / "qa.ps2")
    if args.route == "create" or args.card:
        command.extend(["--memcard", "qa.ps2"])
    if args.replay:
        command.extend(["--replay", args.replay.resolve(strict=True)])
    else:
        command.extend(presses(scripts[args.route]))
        if args.route == track and not virtual:
            command.extend(presses(PAL_DRIVE if pal else DRIVE))
        command.extend(presses(args.press))
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GT4_", "PS2_")) or
            k in ("PS2_VU_CXX", "PS2_VU_LIVE_JOBS", "PS2_GPU_BACKEND", "PS2_SCALE", "PS2_WINDOW_SIZE", "PS2_PRESENT_MODE",
                 "PS2_GPU_LOW_POWER", "PS2_GS", "PS2_FRAME_TIMER", "PS2_SDL_RENDERER", "PS2_EXACT_GS_READS",
                 "PS2_PREWARM_STANDARD", "PS2_FRAME_LATENCY", "PS2_DECODE", "PS2_PACE",
                 "PS2_AUDIO_WAIT_VIDEO", "PS2_QA_FIRST_PRESENT_STALL", "PS2_VU_CHECK", "PS2_VU_INTERPRET")}
    env.update(PS2_WHEEL_FFB="trace", PS2_EE_LIVE="0", PS2_VU_LIVE="0",
               PS2_NO_LOG_COPY="1", PS2_WINDOW_TITLE="Tourist Trophy • QA")
    if args.desktop:
        if args.trace_voices:
            env.update(PS2_VOICE_TRACE="1", PS2_TRACE_ADMA="1", PS2_DUMP_ADMA="adma.bin")
            if args.voice_bus:
                env["PS2_VOICE_BUS"] = args.voice_bus
            args.capture_audio = True
        if args.trace_card:
            env["PS2_TRACE_MC"] = "1"
        if env.get("PS2_PRESENT_MODE") in ("fifo", "immediate"):
            set_vsync(env, "on" if env["PS2_PRESENT_MODE"] == "fifo" else "off")
        if not args.timed:
            env["PS2_PREWARM_STANDARD"] = "0"
        command.extend(["--game-dir", out, "--quick-dir", out, "--no-record"])
        if args.cache:
            env.update(PS2_VU_LIVE=str(args.cache.resolve()), PS2_VU_LIVE_DRAIN="1")
    else:
        env["PS2_VU_INTERPRET"] = "1"
    if args.window:
        command.append("--fullscreen" if args.fullscreen else "--window")
    if args.widescreen:
        command.append("--widescreen")
    if args.classic:
        (out / "pad.txt").write_text(
            "4098 plug 0\n4100 button 0 a 80\n4160 unplug 0\n4190 plug 0\n"
            "4200 button 0 start 12\n4320 button 0 dpdown 12\n4440 button 0 dpup 12\n"
            "4560 button 0 a 12\n4680 button 0 x 300\n", encoding="ascii")
        env.update(PS2_PAD_PROFILE="classic", PS2_PAD_SCRIPT=str(out / "pad.txt"), PS2_PAD_LOG="1")
    if args.wheel:
        wheel_profile(out)
        env.update(PS2_PAD_PROFILE="wheel", PS2_PAD_SCRIPT=str(out / "pad.txt"), PS2_PAD_LOG="1")
    if args.triggers:
        (out / "pad.txt").write_text(
            "1 plug 0\n4100 axis 0 righttrigger 16384 60\n"
            "4160 axis 0 righttrigger 32767 90\n4250 axis 0 lefttrigger 32767 300\n",
            encoding="ascii")
        env.update(PS2_PAD_PROFILE="racing-triggers", PS2_PAD_SCRIPT=str(out / "pad.txt"), PS2_PAD_LOG="1")
    offset = 240 if pal else 0
    if virtual and offset:
        shift_pad(out, offset)
    if args.timed:
        set_scale(env, "auto" if args.auto_scale else args.low_spec, args.fullscreen)
        if args.hitch_ms:
            env["PS2_HITCH_LOG"] = str(args.hitch_ms)
        env.update(PS2_NO_LIMIT="0", PS2_FRAME_LOG="frames.txt", PS2_PRESENT_TRACE="presents.txt",
                   PS2_AUDIO_PUSHLOG="pushes.txt", PS2_AUDIO_HEARD="heard.wav",
                   PS2_AUDIO_DUMP="mixed.wav", PS2_DUMP_AUDIO="chip.wav")
    else:
        command.extend(["--frame-every", str(args.every), "--frames-dir", "."])
        if args.capture_audio or args.route == "music":
            env["PS2_DUMP_AUDIO"] = "chip.wav"
    with (out / "boot.log").open("wb") as log:
        subprocess.run(command, cwd=out, env=env, stdout=log, stderr=subprocess.STDOUT,
                       check=True, timeout=args.timeout)
    verify(out, frames, args.reference, captures=not args.timed)
    if args.replay:
        text = (out / "boot.log").read_text(errors="replace")
        if f"[replay] same to the end: frames 4050 to {frames}, 36 checkpoints all equal" not in text:
            raise RuntimeError("Laguna recording did not match all 36 guest checkpoints")
        print("All 36 guest checkpoints matched")
    if not pal and args.route == "tsukuba" and not args.timed and frames >= 13200:
        verify_race_progress(out)
    if args.route == "play-replay" and not args.timed and frames >= 5220:
        verify_replay(out)
    if virtual:
        verify_input(out, args.wheel, args.classic, offset)
    if args.timed:
        (out / "timing.json").write_text(json.dumps(timing(out), indent=2) + "\n")
    if args.route == "music" and frames >= 4560:
        verify_music(out, frames, 50 if pal else 60)
    if args.check_viewport:
        verify_viewport(out, args.widescreen, args.fullscreen, env.get("PS2_WINDOW_SIZE"))
    if args.save and not (out / "checkpoint.state").stat().st_size:
        raise RuntimeError("Missing checkpoint")
    if args.route == "create" and (not (out / "qa.ps2").is_file() or (out / "qa.ps2").stat().st_size != 528 * 16384):
        raise RuntimeError("Card was not persisted")
    saves = {"save-replay": 16650 if pal else 18840, "braking": 9120, "save-photo": 25620,
             "photo-lab": 6720, "save-wide": 7080}
    if args.route in saves and frames >= saves[args.route]:
        verify_save(out, args.card)
    if read_only:
        text = (out / "boot.log").read_text(errors="replace")
        verify_route_card(text)
        if args.card.read_bytes() != (out / "qa.ps2").read_bytes():
            raise RuntimeError("Reload changed the copied card")


if __name__ == "__main__":
    main()
