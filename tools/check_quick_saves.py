"""Test both v1.00 editions' quick saves via the menu and a fresh --load-state newest."""
import argparse
import csv
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import wave

from check_timing import check_adapter, checkpoint_version, clean_device_report, run_flags
from desktop import EUROPE, RUNNER, USA, environment, fingerprint, program_in, quick_directory, valid, video_mode
from field_audio import chip as pcm, field_offsets, quick_pcm, verify_quick
from probe import PROGRAMS, check_capture_times, check_compiler, verify
from retail_clocks import RELEASED, check_cycles
from routes import matches_device, presentation, single_card


def verify_chip(folder, action, start, pal, *, release=None):
    """Measure batch positions once on the continuous run, before comparing each load."""
    before = folder.parent / "save"
    reference = pcm(before)
    if release:
        # The old engine ran at exactly 50 or 60 Hz: 960 or 800 stereo frames a refresh after the start of the chip.
        size = 4 * (960 if pal else 800)
        offsets = {n: len(reference) - (600 - n) * size for n in range(start, 601)}
        tail, rewound = reference[offsets[start]:], reference[:offsets[480]] + reference[offsets[start]:]
        if len(tail) != (600 - start) * size or not any(tail):
            raise RuntimeError(f"Missing guest audio before quick load: {before}")
        if pcm(folder) != {"save": reference, "load": tail, "rollback": reference}.get(action, rewound):
            raise RuntimeError(f"Different guest audio after quick load: {folder}")
        return None
    with (before / "pushes.txt").open() as events:
        offsets = field_offsets(events, reference, first=0, last=600)
    if action == "save":
        quick_pcm(reference, offsets, start=start, pal=pal)
        print("Stereo frames through save, F8 and end:", *(offsets[n] // 4 for n in (start, 480, 600)))
    elif action == "load":
        verify_quick(reference, offsets, pcm(folder), start=start, pal=pal, action=action)
    else:
        with (folder / "pushes.txt").open() as events:
            verify_quick(reference, offsets, pcm(folder), start=start, pal=pal, action=action, events=events)
    return offsets


def check_taps(folder, log, *, require_handoff=False):
    """Compare every active callback. Only a logged hold can insert a fade and zeroes."""
    mixed, heard = pcm(folder, "mixed"), pcm(folder, "heard")
    block = 1024 * 4  # SDL requests 1024 stereo frames per callback
    shutdown = re.search(r"([\d.]+) s of device callbacks after the final buffer", log)
    tail = float(shutdown[1]) if shutdown else 0
    played = re.search(r"s of game sound played as ([\d.]+) s", log)
    if not played or abs(len(mixed) / 192000 - float(played[1])) > 0.006:
        raise RuntimeError(f"Missing mixed samples: {folder}")
    pause = sum(float(x) for x in re.findall(r"the quick menu closes .*? after ([\d.]+) s", log))
    handoff = re.findall(r"^\[audio\] menu to quick key: (\d+\.\d+) ms$", log, re.M)
    if (len(handoff) != log.count("[audio] menu to quick key:") or
            (require_handoff and not handoff) or len(handoff) > 1 or
            (handoff and (not re.search(r"the quick menu closes \(Quick (save|load)\)", log) or
                          "game stood still for " not in log))):
        raise RuntimeError(f"Unexpected menu pause: {folder}")
    pause += sum(float(x) / 1000 for x in handoff)
    pause += sum(float(x) / 1000 for x in re.findall(r"game stood still for (\d+) ms", log))
    pause += sum(float(x) for x in re.findall(r"([\d.]+) s of device callbacks priming", log))
    skip = len(heard) - len(mixed) - round(tail * 48000 / 1024) * block
    if skip < 0 or skip % block or abs(skip / 192000 - pause) > 0.12:
        raise RuntimeError(f"Unaccounted device pause: {folder}")
    # Older builds can play a block between the menu and the key service.
    # A continuous menu hold must have only one fade.
    i = j = holds = 0
    while i < len(mixed) and skip:
        if mixed[i:i+block] == heard[j:j+block]:
            i += block
            j += block
            continue
        if not i or holds == (1 if handoff else 2) or not matches_device(mixed[i-4:i], heard[j-4:j+block], block / 192000):
            raise RuntimeError(f"Bad device fade at {j // 4}: {folder}")
        holds += 1
        j += block
        skip -= block
        while skip and not any(heard[j:j+block]):
            j += block
            skip -= block
    if skip or not matches_device(mixed[i:], heard[j:], tail):
        raise RuntimeError(f"Different device output: {folder}")


def check_audio(log, action, frames):
    device = clean_device_report(log)
    priming = re.findall(r"^\[audio\] (\d+\.\d+) s of device callbacks priming after quick load$", log, re.M)
    discard = re.findall(r"^\[audio\] discarded (\d+\.\d+) s of queued audio on reset$", log, re.M)
    rewound = action in ("rewind", "threaded")
    if (not device or abs(device.pushed - frames / 48000) > 0.006 or
            len(priming) != log.count("device callbacks priming") or len(discard) != log.count("[audio] discarded") or
            len(priming) > int(rewound) or len(discard) > int(rewound)):
        raise RuntimeError(f"Unexpected audio interruption during {action}")
    if priming and float(priming[0]) > 0.15:
        raise RuntimeError(f"Audio priming after {action}: {priming[0]} s exceeds 0.150 s")
    old = float(discard[0]) if discard else 0
    if old > 0.25:
        raise RuntimeError(f"Old audio queued at {action}: {old:.3f} s exceeds 0.250 s")
    available = frames / 48000 - old
    if not available - 0.25 <= device.consumed <= available + 0.006 or device.played < available - 0.25:
        raise RuntimeError(f"Incomplete device playback during {action}")


def refresh_sequence(action, start):
    frames = list(range(start + 1 if action == "load" else 1, 601))
    if action in ("rewind", "threaded"):
        frames[480:] = range(start + 1, 601)
    return frames


def check_session(log, program, action, card, state, start, *, trace=False, release=None):
    """Tie the state event and regional card to one invocation of the Quick test."""
    pal = program == EUROPE
    loading = action == "load"
    quick = ("damaged" if action == "rollback" else quick_directory(card.parent, program).name if release is None else
             program if pal else "player")
    args, flags = run_flags(log)
    expected = [video_mode(program), "--memcard", card.name, "--game-dir", "player", "--quick-dir", quick,
                "--no-record", "--frames", "600", "--misses", "misses.txt"]
    if action != "threaded":
        expected.extend(["--frame-every", "60", "--frames-dir", "."])
    expected.extend(["--load-state", "newest"] if loading else ["--window"])
    # The log prints the basename of the disc, which can contain spaces.
    disc = args[3:-len(expected)]
    if (args[1:3] != [program, "--disc"] or not disc or any(s.startswith("--") for s in disc) or
            args[-len(expected):] != expected):
        raise RuntimeError(f"Unexpected {program} {action} launch")
    keys = ("PS2_DUMP_AUDIO=", "PS2_EE_LIVE=", "PS2_PAD_SCRIPT=", "PS2_TEST_KEYS=", "PS2_AUDIO_DUMP=",
            "PS2_AUDIO_HEARD=", "PS2_AUDIO_PUSHLOG=", "PS2_FRAME_LOG=", "PS2_PRESENT_TRACE=")
    settings = ["PS2_DUMP_AUDIO=chip.wav", "PS2_EE_LIVE=0"]
    if not loading:
        settings.extend(["PS2_AUDIO_DUMP=mixed.wav", "PS2_AUDIO_HEARD=heard.wav", "PS2_AUDIO_PUSHLOG=pushes.txt"])
        settings.append("PS2_PAD_SCRIPT=pad.txt" if action in ("save", "rewind") else "PS2_TEST_KEYS=480:load")
        if trace:
            settings.extend(["PS2_FRAME_LOG=frames.txt", "PS2_PRESENT_TRACE=presents.txt"])
    if sorted(f for f in flags if f.startswith(keys)) != sorted(settings):
        raise RuntimeError(f"Unexpected {action} controls or output paths")
    usage = re.findall(r"^\[mc\] card use so far: (.*)$", log, re.M)
    if (Path(single_card(log)) != card or "[mc] card file written:" in log or
            (not loading and not usage) or len(usage) > 1 or
            any(not re.fullmatch(r"[1-9]\d* page reads, 0 page writes, 0 block erases", s) for s in usage)):
        raise RuntimeError(f"Unexpected {action} card activity")
    events = re.findall(r"^\[state\] (.*)$", log, re.M)
    if action == "save":
        valid_event = len(events) == 1 and events[0].startswith(f"quick save {state} (")
    elif action == "rollback":
        valid_event = events == ["quick load failed: state section mismatch at iop"]
    elif loading:
        valid_event = events == [f"loaded frame {start}"]
    else:
        valid_event = events == [f"quick load {state} (frame {start})"]
    refreshes = len(refresh_sequence(action, start))
    pictures = refreshes if loading else refreshes - (5 if pal else 6)
    pace = re.findall(r"^\[pace\] (\d+ new pictures in \d+ refreshes)\b", log, re.M)
    if (not valid_event or "could not be undone" in log or
            pace != [f"{pictures} new pictures in {refreshes} refreshes"]):
        raise RuntimeError(f"Unexpected {program} {action} state or progress")


def check_trace(out, log, action, start, samples, *, captures=None, offsets=None):
    """Verify both frame sequences, including the repeated section after a successful load."""
    frames = refresh_sequence(action, start)
    with (out / "frames.txt").open() as stream:
        rows = list(csv.DictReader(stream, delimiter=" ", skipinitialspace=True))
    if [int(row["frame"]) for row in rows] != frames[1:]:
        raise RuntimeError(f"Incomplete frame trace: {out}")
    queues = [float(row["audio_ms"]) for row in rows]
    if any(not math.isfinite(q) or q < 0 for q in queues):
        raise RuntimeError(f"Bad audio queue trace: {out}")
    # These v1.00 boot routes start the SPU2 partway through refresh 9
    # (US) or 7 (PAL). A successful load restores the guest frame counter
    # before the first new push. A failed load resumes from 480 instead.
    first_audio, initial, regular = {300: (9, 11, 25), 360: (7, 6, 30)}[start]
    index = blocks = 0
    pushed = 0
    last_time = 0.0
    after_capture = []
    marker = None
    with (out / "pushes.txt").open() as stream:
        for line in stream:
            clock, size, waiting, frame = line.split()
            now, queue = float(clock), float(waiting)
            if not (math.isfinite(now) and now >= last_time and math.isfinite(queue) and queue >= 0):
                raise RuntimeError(f"Bad audio trace clock or queue: {line}")
            last_time = now
            if index >= len(frames):
                raise RuntimeError(f"Trailing audio trace event: {line}")
            target = frames[index]
            if size == "100000":
                # ps2nr: NTSC fields alternate between 25 and 26 batches. Compare with the measured continuous run.
                expected = ((offsets[target] - offsets[target-1]) // 128 if offsets else
                            regular if target > first_audio else initial if target == first_audio else 0)
                if int(frame) != target or blocks != expected:
                    raise RuntimeError(f"Bad audio trace at refresh {index+1}: frame {frame}, "
                                       f"{blocks} pushes; expected frame {target}, {expected} pushes")
                index += 1
                blocks = 0
                marker = now
            elif size == "32":
                if int(frame) != target - 1:
                    raise RuntimeError(f"Bad audio trace before frame {target}: {line}")
                # dump_frame runs after the pacing marker on the emulation
                # thread. The next batch can belong to a restored frame.
                # Pair by refresh ordinal to keep both visits to 480.
                if captures and not blocks and index and frames[index-1] % 60 == 0:
                    after_capture.append((index, round(now * 1_000_000) - round(marker * 1_000_000)))
                blocks += 1
                pushed += 32
            else:
                raise RuntimeError(f"Unexpected audio trace event: {line}")
    if index != len(frames) or pushed != samples:
        raise RuntimeError(f"Incomplete audio trace: {out}")
    first = re.findall(r"\[startup\] first (\w+) guest present returned ([\d.]+) ms after main", log)
    if len(first) != 1 or first[0][0] not in ("WebGPU", "SDL"):
        raise RuntimeError(f"Expected one known first presentation: {out}")
    stats = {"presenter": first[0][0], "first_ms": float(first[0][1])}
    returns = presentation(out, stats)
    # Screen captures can add GPU display dispatches. Only count the guest
    # pictures and actual returns, excluding the initial blank refreshes.
    blanks = 6 if start == 300 else 5
    pictures = len(frames) - blanks
    pace = re.findall(r"^\[pace\] (\d+) new pictures in (\d+) refreshes", log, re.M)
    if pace != [(str(pictures), str(len(frames)))] or stats["presents"] != pictures:
        raise RuntimeError(f"Incomplete quick-save presentation trace: {out}")
    if captures:
        # A rewind has two runs of consecutive pictures. Count::picture
        # does not count the backwards transition as a one-refresh gap.
        consecutive = pictures - (2 if action == "rewind" else 1)
        if f"gaps of 1 refresh {consecutive}, 2 0, 3 0, 4 or more 0;" not in log:
            raise RuntimeError(f"Cannot map captures to presentation returns: {out}")
        # Both capture and present use steady_clock since main. A WebGPU
        # submit can finish during display readback, which drains that job.
        # SDL already returned before dump_frame. The next guest picture
        # cannot start until fclose. Capture timestamps truncate to us.
        for (index, gap), times in zip([*after_capture, (len(frames), None)], captures, strict=True):
            begin, display, opened, written, closed = times
            picture = index - blanks
            returned = returns[picture-1]
            latest = begin if stats["presenter"] == "SDL" else display
            if (returned > (latest+1)*1000 or
                    (picture < pictures and returns[picture] < closed*1000)):
                raise RuntimeError(f"Capture and presentation disagree at refresh {index}: {out}")
            # The last PPM has no following push or return. Keep SDL
            # clock durations separate: its rate can differ under WSL.
            if gap is not None:
                print(f"Capture at refresh {index}, frame {frames[index-1]} -> {frames[index]}: "
                      f"marker to next push {gap} us; PPM {closed-begin} us "
                      f"(display {display-begin}, open {opened-display}, write {written-opened}, "
                      f"close {closed-written}); begin minus present return {begin-returned/1000:.3f} us, "
                      f"close to next return {returns[picture]/1000-closed:.3f} us", flush=True)
    print(f"{len(frames)} refreshes, {pushed} stereo frames, peak queue {max(queues):g} ms")
    return after_capture


def launch_timeout(value):
    seconds = int(value)
    if seconds <= 0:
        raise argparse.ArgumentTypeError("Use a positive timeout in seconds")
    return seconds


def main(argv=None, *, before_launch=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for region in ("usa", "pal"):
        for item in ("slot", "disc", "card"):
            parser.add_argument(f"{region}_{item}", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--timeout", type=launch_timeout, default=300,
                        help="wall-clock seconds per process, including host suspension (default: 300)")
    parser.add_argument("--release", choices=RELEASED, help="both slots are of this released version")
    parser.add_argument("--api", default="auto", choices=("auto", "dx12", "vulkan", "metal", "software"))
    parser.add_argument("--adapter", help="require the selected hardware adapter on every launch")
    parser.add_argument("--intel-dx12", action="store_true",
                        help="require Intel DX12 and check that only a startup load submits initial uploads")
    parser.add_argument("--require-menu-hold", action="store_true",
                        help="require the continuous pause marker in builds with menu-hold.patch")
    parser.add_argument("--trace", action="store_true",
                        help="record frame, audio push, present and slow GPU readback times for windowed sessions")
    parser.add_argument("--require-capture-timing", action="store_true",
                        help="include --trace and require timing for each PPM, including overwritten captures")
    args = parser.parse_args(argv)
    if args.require_capture_timing:
        args.trace = True
    if args.intel_dx12:
        if args.api not in ("auto", "dx12") or args.adapter is not None:
            parser.error("--intel-dx12 selects its own adapter and needs DX12")
        args.api = "dx12"
        args.adapter = "Intel"
    if args.adapter is not None and (not args.adapter.strip() or args.api in ("auto", "software")):
        parser.error("--adapter needs a non-empty name and a native graphics API")
    if args.api == "metal" and (sys.platform != "darwin" or not args.adapter):
        parser.error("Use --api metal with --adapter on macOS")
    root = Path(tempfile.mkdtemp(prefix="quick-pair-", dir=args.work.resolve()))
    print(root, flush=True)
    data = root / "player"
    data.mkdir()
    keys = data / "keys.ini"
    keys.write_text("cross = P, Space\n")
    protected = {keys: fingerprint(keys)}
    compiler = shutil.which(os.environ.get("CXX", "clang++"))
    if not compiler:
        parser.error("Add the runner's Clang++ to PATH")
    editions = {USA: (args.usa_slot, args.usa_disc, args.usa_card, 300),
                EUROPE: (args.pal_slot, args.pal_disc, args.pal_card, 360)}

    def states(program):
        if args.release:
            return data / program if program == EUROPE else data
        return quick_directory(data, program)

    for program, (slot, _, card, _) in editions.items():
        if not valid(slot) or program_in(slot / "game") != program:
            parser.error(f"Expected a verified {program} slot")
        temp = root / program
        shutil.copytree(slot / "vu", temp / "vu", ignore=shutil.ignore_patterns("work-*"))
        quick = states(program)
        quick.mkdir(exist_ok=True)
        name = "TouristTrophy-PAL.ps2" if program == EUROPE else "TouristTrophy.ps2"
        shutil.copyfile(card, data / name)
        protected[data / name] = fingerprint(card)

    audio_errors = []

    def run(program, action):
        slot, disc, _, start = editions[program]
        temp = root / program
        quick = states(program)
        card = data / ("TouristTrophy-PAL.ps2" if program == EUROPE else "TouristTrophy.ps2")
        out = temp / action
        out.mkdir()
        shutil.copyfile(slot / "game" / program, out / program)
        env = environment(temp, compiler, "auto" if args.api == "metal" else args.api)
        if args.intel_dx12:
            env["PS2_GPU_LOW_POWER"] = "1"
        env.update(PS2_SCALE="1", PS2_PREWARM_STANDARD="0", PS2_NO_LOG_COPY="1",
                   PS2_KEYS=str(keys), PS2_DUMP_AUDIO="chip.wav", PS2_NO_BEEP="1", PS2_VU_LIVE_JOBS="1")
        if action != "load":
            env.update(PS2_AUDIO_DUMP="mixed.wav", PS2_AUDIO_HEARD="heard.wav", PS2_AUDIO_PUSHLOG="pushes.txt")
            if args.trace:
                env.update(PS2_FRAME_LOG="frames.txt", PS2_PRESENT_TRACE="presents.txt")
        if args.trace and (args.api != "software" or args.require_capture_timing):
            env["PS2_READBACK_LOG"] = "1"
        if action == "rollback":
            # Damage a private copy after the EE and graphics sections. The
            # header and end tag still pass the quick file preflight.
            original, = (quick / "states").glob("quick_*.state")
            quick = out / "damaged"
            (quick / "states").mkdir(parents=True)
            damaged = quick / "states" / original.name
            content = bytearray(original.read_bytes())
            at = content.rindex(b"iop\0\0\0\0\0")
            content[at] ^= 1
            damaged.write_bytes(content)
            protected[damaged] = fingerprint(damaged)
        cmd = [slot.resolve() / "build" / RUNNER, program, "--disc", disc.resolve(), video_mode(program),
               "--memcard", card, "--game-dir", data, "--quick-dir", quick, "--no-record",
               "--frames", "600", "--misses", "misses.txt"]
        if action != "threaded":
            cmd.extend(["--frame-every", "60", "--frames-dir", "."])
        if action == "load":
            cmd.extend(["--load-state", "newest"])
        elif action in ("threaded", "rollback"):
            # Capturing images disables the render thread. Inject the request
            # directly at vblank here to avoid asynchronous controller polling.
            cmd.append("--window")
            env["PS2_TEST_KEYS"] = "480:load"
        else:
            cmd.append("--window")
            pad = out / "pad.txt"
            at = start if action == "save" else 480
            buttons = ("guide", "dpdown", "a") if action == "save" else ("guide", "dpdown", "dpdown", "a")
            pad.write_text("1 plug 0\n" + "".join(f"{at+18*i} button 0 {key} 6\n"
                                                  for i, key in enumerate(buttons)))
            env["PS2_PAD_SCRIPT"] = str(pad)
        if before_launch is not None:
            before_launch(program, action)
        with (out / "boot.log").open("wb") as stream:
            subprocess.run(cmd, env=env, cwd=out, check=True, stdin=subprocess.DEVNULL,
                            stdout=stream, stderr=subprocess.STDOUT, timeout=args.timeout)
        verify(out, 600, captures=action != "threaded")
        log = (out / "boot.log").read_text(errors="replace")
        captures = None
        if args.trace:
            # A capture follows the vblank marker. Its cost can show up in
            # the next frame, and the same frame can occur twice on rewind.
            for line in log.splitlines():
                if line.startswith(("[readback]", "[capture]")):
                    print(program, action, line, flush=True)
            if args.require_capture_timing or "[capture]" in log:
                frames = [] if action == "threaded" else refresh_sequence(action, start)
                captures = check_capture_times(log, [n for n in frames if n % 60 == 0])
        if args.adapter:
            check_adapter(log, args.api, args.adapter)
        if args.intel_dx12:
            uploads = log.count("Submitted initial Intel DX12 state uploads before play")
            if uploads != int(action == "load"):
                raise RuntimeError(f"Unexpected startup submissions during {action}: {out}")
        check_compiler(log, temp / "vu", False, PROGRAMS)
        state, = (states(program) / "states").glob("quick_*.state")
        snapshot = state.with_suffix(".state.ps2")
        frame = int(re.search(r"_f(\d+)\.state$", state.name)[1])
        check_cycles(log, program, "card", 600, release=args.release)
        if (frame != start or checkpoint_version(state) != (12 if args.release else 13) or
                fingerprint(snapshot) != protected[card]):
            raise RuntimeError(f"Incorrect quick state, card or game progress: {out}")
        check_session(log, program, action, card, state, start, trace=args.trace, release=args.release)
        if action == "save":
            if "the quick menu closes (Quick save)" not in log:
                raise RuntimeError(f"Missing quick menu save: {out}")
            protected.update({state: fingerprint(state), snapshot: fingerprint(snapshot)})
        else:
            before = temp / "save"
            if state not in protected:
                raise RuntimeError(f"Wrong regional state: {out}")
            if action == "rewind" and ("the quick menu closes (Quick load)" not in log or
                                       "at frame 480; the game waits" not in log):
                raise RuntimeError(f"Expected a quick menu rewind from frame 480: {out}")
            if action != "threaded":
                for n in range(start + 60 if action == "load" else 60, 601, 60):
                    image = f"frame_{n:05d}.ppm"
                    if fingerprint(out / image) != fingerprint(before / image):
                        raise RuntimeError(f"Different picture after quick load: {out / image}")

        offsets = verify_chip(out, action, start, program == EUROPE, release=args.release)
        if action != "load":
            with wave.open(str(out / "chip.wav")) as audio:
                if args.trace:
                    check_trace(out, log, action, start, audio.getnframes(), captures=captures, offsets=offsets)
                try:
                    check_audio(log, action, audio.getnframes())
                except RuntimeError as err:
                    audio_errors.append(f"{program} {action}: {err}")
            try:
                check_taps(out, log, require_handoff=args.require_menu_hold and action in ("save", "rewind"))
            except RuntimeError as err:
                audio_errors.append(f"{program} {action}: {err}")
        for path, digest in protected.items():
            if fingerprint(path) != digest:
                raise RuntimeError(f"Changed protected file: {path}")
        print(f"{program} {out.name} at {frame}, {len(protected)} protected files intact", flush=True)

    for action in ("save", "load", "rewind", "threaded", "rollback"):
        for program in editions:
            run(program, action)
    if audio_errors:
        raise RuntimeError("Quick device checks failed:\n" + "\n".join(audio_errors))


if __name__ == "__main__":
    main()
