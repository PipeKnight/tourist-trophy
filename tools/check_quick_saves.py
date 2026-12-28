"""Test both v1.00 editions' quick saves via the menu and a fresh --load-state newest."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import wave

from check_timing import check_adapter, checkpoint_version
from desktop import EUROPE, RUNNER, USA, environment, fingerprint, program_in, quick_directory, valid, video_mode
from field_audio import field_offsets, quick_pcm, verify_quick
from probe import check_compiler, verify
from routes import matches_device


def pcm(folder, name="chip"):
    with wave.open(str(folder / f"{name}.wav")) as audio:
        if (audio.getframerate(), audio.getnchannels(), audio.getsampwidth()) != (48000, 2, 2):
            raise RuntimeError(f"Unexpected audio format: {folder}/{name}.wav")
        data = audio.readframes(audio.getnframes())
        if len(data) != 4 * audio.getnframes():
            raise RuntimeError(f"Truncated audio: {folder}/{name}.wav")
        return data


def verify_chip(folder, action, start, pal):
    """Measure batch positions once on the continuous run, before comparing each load."""
    before = folder.parent / "save"
    reference = pcm(before)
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
    device = re.search(r"the device got ([\d.]+) s of sound .*?the queue ran dry (\d+) times "
                       r"\(about ([\d.]+) s .*?\), (\d+) samples dropped", log)
    playback = re.search(r"stretching: ([\d.]+) s of game sound played as ([\d.]+) s", log)
    priming = re.findall(r"([\d.]+) s of device callbacks priming after quick load", log)
    discard = re.findall(r"discarded ([\d.]+) s of queued audio on reset", log)
    rewound = action in ("rewind", "threaded")
    if (not device or not playback or abs(float(device[1]) - frames / 48000) > 0.006 or
            int(device[2]) or float(device[3]) or int(device[4]) or "device stopped consuming" in log or
            len(priming) > int(rewound) or len(discard) > int(rewound)):
        raise RuntimeError(f"Unexpected audio interruption during {action}")
    if priming and float(priming[0]) > 0.15:
        raise RuntimeError(f"Audio priming after {action}: {priming[0]} s exceeds 0.150 s")
    old = float(discard[0]) if discard else 0
    if old > 0.25:
        raise RuntimeError(f"Old audio queued at {action}: {old:.3f} s exceeds 0.250 s")
    available = frames / 48000 - old
    if not available - 0.25 <= float(playback[1]) <= available + 0.006 or float(playback[2]) < available - 0.25:
        raise RuntimeError(f"Incomplete device playback during {action}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for region in ("usa", "pal"):
        for item in ("slot", "disc", "card"):
            parser.add_argument(f"{region}_{item}", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--api", default="auto", choices=("auto", "dx12", "vulkan", "metal", "software"))
    parser.add_argument("--adapter", help="require the selected hardware adapter on every launch")
    parser.add_argument("--intel-dx12", action="store_true",
                        help="require Intel DX12 and check that only a startup load submits initial uploads")
    parser.add_argument("--require-menu-hold", action="store_true",
                        help="require the continuous pause marker in builds with menu-hold.patch")
    args = parser.parse_args()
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
    editions = {USA: (args.usa_slot, args.usa_disc, args.usa_card, 300, 2949134438),
                EUROPE: (args.pal_slot, args.pal_disc, args.pal_card, 360, 3538960588)}
    for program, (slot, _, card, _, _) in editions.items():
        if not valid(slot) or program_in(slot / "game") != program:
            parser.error(f"Expected a verified {program} slot")
        temp = root / program
        shutil.copytree(slot / "vu", temp / "vu", ignore=shutil.ignore_patterns("work-*"))
        quick = quick_directory(data, program)
        quick.mkdir(exist_ok=True)
        name = "TouristTrophy-PAL.ps2" if program == EUROPE else "TouristTrophy.ps2"
        shutil.copyfile(card, data / name)
        protected[data / name] = fingerprint(card)

    def run(program, action):
        slot, disc, _, start, cycles = editions[program]
        temp = root / program
        quick = quick_directory(data, program)
        card = data / ("TouristTrophy-PAL.ps2" if program == EUROPE else "TouristTrophy.ps2")
        out = temp / action
        out.mkdir()
        shutil.copyfile(slot / "game" / program, out / program)
        env = environment(temp, compiler, "auto" if args.api == "metal" else args.api)
        if args.intel_dx12:
            env["PS2_GPU_LOW_POWER"] = "1"
        env.update(PS2_SCALE="1", PS2_PREWARM_STANDARD="0", PS2_NO_LOG_COPY="1",
                   PS2_KEYS=str(keys), PS2_DUMP_AUDIO="chip.wav", PS2_NO_BEEP="1")
        if action != "load":
            env.update(PS2_AUDIO_DUMP="mixed.wav", PS2_AUDIO_HEARD="heard.wav", PS2_AUDIO_PUSHLOG="pushes.txt")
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
        with (out / "boot.log").open("wb") as stream:
            subprocess.run(cmd, env=env, cwd=out, check=True, stdout=stream, stderr=subprocess.STDOUT, timeout=300)
        verify(out, 600, captures=action != "threaded")
        log = (out / "boot.log").read_text(errors="replace")
        if args.adapter:
            check_adapter(log, args.api, args.adapter)
        if args.intel_dx12:
            uploads = log.count("Submitted initial Intel DX12 state uploads before play")
            if uploads != int(action == "load"):
                raise RuntimeError(f"Unexpected startup submissions during {action}: {out}")
        check_compiler(log, temp / "vu", False, 76 if program == EUROPE else 75)
        state, = (quick_directory(data, program) / "states").glob("quick_*.state")
        snapshot = state.with_suffix(".state.ps2")
        frame = int(re.search(r"_f(\d+)\.state$", state.name)[1])
        if (frame != start or checkpoint_version(state) != 13 or fingerprint(snapshot) != protected[card] or
                f"[ee] stopped after 600 frames, {cycles} cycles:" not in log):
            raise RuntimeError(f"Incorrect quick state, card or game progress: {out}")
        if action == "save":
            if f"[state] quick save {state}" not in log or "the quick menu closes (Quick save)" not in log:
                raise RuntimeError(f"Missing quick menu save: {out}")
            protected.update({state: fingerprint(state), snapshot: fingerprint(snapshot)})
        else:
            before = temp / "save"
            marker = (f"[state] loaded frame {frame}" if action == "load" else
                      f"[state] quick load {state} (frame {frame})")
            if action == "rollback":
                if ("[state] quick load failed: state section mismatch at iop" not in log or
                        "[state] quick load " + str(damaged) in log or "could not be undone" in log):
                    raise RuntimeError(f"Expected recovery after a partial load: {out}")
            elif state not in protected or log.count(marker) != 1:
                raise RuntimeError(f"Wrong regional state: {out}")
            if action == "rewind" and ("the quick menu closes (Quick load)" not in log or
                                       "at frame 480; the game waits" not in log):
                raise RuntimeError(f"Expected a quick menu rewind from frame 480: {out}")
            if action != "threaded":
                for n in range(start + 60 if action == "load" else 60, 601, 60):
                    image = f"frame_{n:05d}.ppm"
                    if fingerprint(out / image) != fingerprint(before / image):
                        raise RuntimeError(f"Different picture after quick load: {out / image}")

        verify_chip(out, action, start, program == EUROPE)
        if action != "load":
            with wave.open(str(out / "chip.wav")) as audio:
                check_audio(log, action, audio.getnframes())
            check_taps(out, log, require_handoff=args.require_menu_hold and action in ("save", "rewind"))
        for path, digest in protected.items():
            if fingerprint(path) != digest:
                raise RuntimeError(f"Changed protected file: {path}")
        print(f"{program} {out.name} at {frame}, {len(protected)} protected files intact", flush=True)

    for action in ("save", "load", "rewind", "threaded", "rollback"):
        for program in editions:
            run(program, action)


if __name__ == "__main__":
    main()
