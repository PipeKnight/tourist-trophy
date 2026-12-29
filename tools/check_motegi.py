"""Check a USA or European --route save-replay run against the two-lap Motegi finish."""
import argparse
import csv
import datetime
import hashlib
import math
from pathlib import Path
import re
import struct
import wave

from check_timing import interruptions, presentation_fault
from probe import check_frame_halt, verify
from routes import PAL_SAVE_REPLAY, PLAY_REPLAY, SAVE_REPLAY, presentation_ns, timing, verify_replay, verify_route_card
from translate import EUROPE, program_in, video_mode


def check_directory_page(saved, page):
    """Validate the variable fields before excluding them from the card digest."""
    p = page * 528
    for offset in (8, 24):
        second, minute, hour, day, month, year = struct.unpack_from("<x5BH", saved, p + offset)
        try:
            datetime.datetime(year, month, day, hour, minute, second)
        except ValueError as error:
            raise RuntimeError(f"Invalid directory timestamp on page {page}") from error
    # PS2 card format documented in ps2-native-recomp's scripts/mcformat.py.
    # Each set bit toggles one of each complementary pair of parity bits.
    column, low, high = 0x77, 0x7f, 0x7f
    for row, byte in enumerate(saved[p:p+128]):
        if byte.bit_count() & 1:
            low ^= row ^ 0x7f
            high ^= row
        while byte:
            bit = byte.bit_length() - 1
            column ^= (bit << 4) | (bit ^ 7)
            byte ^= 1 << bit
    if saved[p+512:p+515] != bytes((column, low, high)):
        raise RuntimeError(f"Incorrect directory ECC on page {page}")


def check_card(folder, log):
    pal = program_in(folder) == EUROPE
    initial = ("fbe97339a7c2418c7e4dc6cca63baed9e104db155b62bb1491bdff4b33161c39" if pal else
               "0cc3818fa65ee86e7e96691fbb1560c116deccac9151b4828d42f14d2e75a571")
    saved = bytearray((folder / "qa.ps2").read_bytes())
    backups = (folder / "qa.backups").glob("*.ps2")
    if len(saved) != 528 * 16384 or not any(hashlib.sha256(p.read_bytes()).hexdigest() == initial for p in backups):
        raise RuntimeError("Missing saved card or pre-race backup of the regional reference card")
    # The fixture always allocates the same clusters. Only creation/modification
    # dates on these directory pages and the corresponding ECC triplet can vary.
    for page in (82, 85, 3036, 3038, 3039, 3056, 3057, 16370, 16373):
        check_directory_page(saved, page)
        p = page * 528
        saved[p+8:p+16] = saved[p+24:p+32] = bytes(8)
        saved[p+512:p+515] = bytes(3)
    # The game makes icon0.ico from a rendered frame. Intel DX12 changes
    # 224 texels by one RGB555 level, changing its compressed length.
    expected = "4195c5abe8482d1ca8d75ae42113547f6fb877d8233d8e597275e675f7c89102"
    if pal:
        expected = "eb696a0244beb40c5cf9107172c204a32f01a7f164e0f9a4a4c3d8c52bbad78f"
    elif re.search(r"^\[gpu\] Intel.*UHD Graphics 770 .* on Direct3D 12$", log, re.M):
        expected = "ceefe39bdfe89db2e1f43adc4148ebfaebebc5cd6c284c91cf331ec904715b3d"
    if hashlib.sha256(saved).hexdigest() != expected:
        raise RuntimeError("Saved card differs from the verified Motegi replay")


def check_scene(folder, first, last, expected):
    scene = hashlib.sha256()
    for frame in range(first, last + 1, 120):
        scene.update(hashlib.sha256((folder / f"frame_{frame:05d}.ppm").read_bytes()).digest())
    if scene.hexdigest() != expected:
        raise RuntimeError(f"Pictures {first}–{last} differ from the native reference")


def check_boot(log, program, route, frames, cycles, *, captures):
    """A complete race or playback must start at power-on and stop exactly once."""
    check_frame_halt(log)
    starts = re.findall(r"^\[run\] started with: (.*)$", log, re.M)
    args = starts[0].split() if len(starts) == 1 else []
    settings = re.findall(r"^\[env\] PS2_ variables set: (.+)$", log, re.M)
    flags = settings[0].split() if len(settings) == 1 else []
    if (args[1:3] != [program, "--disc"] or args.count("--disc") != 1 or
            [s for s in args if s in ("--ntsc", "--pal")] != [video_mode(program)] or
            args.count("--no-record") != 1 or
            {"--load-state", "--save-state", "--record", "--replay"}.intersection(args) or
            any(s in log for s in ("[state] loaded", "[state] quick ", "[state] saved frame ")) or
            [s for s in flags if s.startswith(("PS2_EE_LIVE=", "PS2_TEST_KEYS=", "PS2_PAD_SCRIPT="))] !=
            ["PS2_EE_LIVE=0"]):
        raise RuntimeError("Expected one static Motegi boot without a state or scripted controller")
    for key, values in (("--frames", [str(frames)]), ("--press", list(route)),
                        ("--frame-every", ["120"] if captures else [])):
        if args.count(key) != len(values) or [v for k, v in zip(args, args[1:]) if k == key] != values:
            raise RuntimeError(f"Unexpected {key} in Motegi boot")
    pictures = frames - (5 if program == EUROPE else 6)
    pace = re.findall(r"^\[pace\] (.*new pictures in .* refreshes.*)$", log, re.M)
    if (re.findall(r"^\[ee\] stopped after (.*)$", log, re.M) !=
            [f"{frames} frames, {cycles} cycles: frame limit reached"] or
            len(pace) != 1 or not pace[0].startswith(f"{pictures} new pictures in {frames} refreshes ") or
            f"gaps of 1 refresh {pictures-1}, 2 0, 3 0, 4 or more 0;" not in pace[0]):
        raise RuntimeError("Unexpected Motegi stop, clock or picture count")


def check_captures(folder, frames, program):
    """Recheck the original capture manifest without replacing it during review."""
    names = [f"frame_{n:05d}.ppm" for n in range(120, frames + 1, 120)]
    if sorted(p.name for p in folder.glob("frame_*.ppm")) != names:
        raise RuntimeError(f"Incomplete or unexpected Motegi pictures: {folder}")
    height = 512 if program == EUROPE else 448
    header = f"P6\n640 {height}\n255\n".encode("ascii")
    manifest = []
    for name in names:
        image = (folder / name).read_bytes()
        if not image.startswith(header) or len(image) != len(header) + 640 * height * 3:
            raise RuntimeError(f"Invalid native Motegi picture: {name}")
        manifest.append(f"{hashlib.sha256(image).hexdigest()}  {name}\n")
    path = folder / "SHA256SUMS"
    if not path.is_file() or path.read_bytes() != "".join(manifest).encode("ascii"):
        raise RuntimeError(f"Missing or different Motegi capture manifest: {path}")


def check_playback(folder, playback):
    """Require a fresh boot with this ride's actual card and the same race on screen."""
    program = program_in(folder)
    if program == EUROPE:
        cycles, reads, samples, result = 30788864651, 433, 5004704, "2:44.888"
        image_hash = "adaf65adcaa0ca1a1dc9afb660c1d2a2d3f3301aa7866523df88e3cb55dd9a97"
        pcm_hash = "79858c295e6efbbbca52f22b7efcd405c43715cc9797e008e4deb45463453fe3"
    else:
        cycles, reads, samples, result = 25657393046, 435, 4169152, "2:42.930"
        image_hash = "6908ee1b0e6d9538067d114f2bf6ac604f85794942b542f91dc6525ba85a3e03"
        pcm_hash = "805fcc5c2dc3a788669464abaa917960ddd3dc0f714dc9f83173fb00628fa67a"
    log = (playback / "boot.log").read_text(errors="replace")
    check_boot(log, program, PLAY_REPLAY, 5220, cycles, captures=True)
    verify(playback, 5220, captures=False)
    check_captures(playback, 5220, program)
    verify_route_card(log, expected=(reads, 0, 0))
    if (program_in(playback) != program or
            (playback / "qa.ps2").read_bytes() != (folder / "qa.ps2").read_bytes()):
        raise RuntimeError("Expected read-only playback from the card saved by this race")
    verify_replay(playback)
    # A different adapter can change the icon in Replay Theater. Compare the
    # actual ride after Play, using the native-scale Vulkan reference.
    check_scene(playback, 3480, 5160, image_hash)
    with wave.open(str(playback / "chip.wav")) as audio:
        if ((audio.getframerate(), audio.getnchannels(), audio.getsampwidth(), audio.getnframes()) !=
                (48000, 2, 2, samples) or hashlib.sha256(audio.readframes(samples)).hexdigest() != pcm_hash):
            raise RuntimeError("Different guest PCM on playback")
    print(f"Read-only Motegi reload matched the {result} ride and guest PCM")


def check(folder, warm=False, playback=None, captures=False):
    log = (folder / "boot.log").read_text(errors="replace")
    program = program_in(folder)
    if program == EUROPE:
        route, frames, cycles, reads = PAL_SAVE_REPLAY, 16650, 98205783550, 733
        hz, first, last, pictures = 50, 4440, 12480, 16645
        image_hash = "21d0cbcdfa8590641177a92ccd2979e68c03ff1e29eb0007250f244088d4ed2f"
        gs_hash = "22671a13baa27fce35a907dc3b227a179152f8d475bdb8d7834dbbadd70e3709"
        pcm_hash = "e1dc919f88eab0ab302fe6fc7e72f4b6977eec75f35cc41b73bcf0ea9496a2ef"
    else:
        route, frames, cycles, reads = SAVE_REPLAY, 18840, 92602467789, 731
        hz, first, last, pictures = 60, 4440, 14160, 18834
        image_hash = "381345250785cf0f7dd9296dca68ec88cc0e2478993339e67f1bd3c6e299ec41"
        gs_hash = "53c2143b5989b5b2147ab5fb80be32d2fd05168afdce0c0e1028d5d173310508"
        pcm_hash = "0af6c9a01907752a8fe4444f462643b2b23bcf810c81f13a09a703695045cdc3"
    check_boot(log, program, route, frames, cycles, captures=captures)
    verify(folder, frames, captures=False)
    if captures:
        check_captures(folder, frames, program)
    verify_route_card(log, saving=True, expected=(reads, 1526, 133))
    check_card(folder, log)
    if playback:
        check_playback(folder, playback)
    gs = re.findall(r"^\[gs\] \d+ primitives drawn, register writes: .+$", log, re.M)
    if len(gs) != 1 or hashlib.sha256(gs[0].encode()).hexdigest() != gs_hash:
        raise RuntimeError("GS work differs from the reference finish")
    if captures:
        # Include FINISH and Results, but not the date-dependent card UI.
        check_scene(folder, first, last + 480, image_hash)
        with wave.open(str(folder / "chip.wav")) as audio:
            if ((audio.getframerate(), audio.getnchannels(), audio.getsampwidth()) != (48000, 2, 2) or
                    hashlib.sha256(audio.readframes(audio.getnframes())).hexdigest() != pcm_hash):
                raise RuntimeError("Different guest PCM in the captured race")
        print("Matched the complete race, guest PCM, saved card and backup; no timing verdict")
        return
    stats = timing(folder)
    if (stats["chip_sha256"] != pcm_hash or
            (stats["intervals"], stats["pictures"]) != (frames - 1, pictures) or
            presentation_fault(stats, pictures)):
        raise RuntimeError("Different audio, pictures or presentation from the reference ride")
    # First and last 120-frame captures with the race timer running.
    with (folder / "frames.txt").open() as stream:
        rows = list(csv.DictReader(stream, delimiter=" ", skipinitialspace=True))
    ride = [r for r in rows if first < int(r["frame"]) <= last]
    if stats["presenter"] == "WebGPU":
        # This route has only leading blank refreshes. SDL, in contrast,
        # can merge pictures so its return index isn't a frame number.
        blank = frames - pictures
        times = presentation_ns(folder, "WebGPU")
        gaps = [((times[i] - times[i-1]) / 1_000_000, i + blank + 1) for i in range(1, len(times))]
        worst, frame = max((ms, frame) for ms, frame in gaps if first < frame <= last)
        print(f"Race WebGPU returns: worst gap {worst:.3f} ms at refresh {frame}, "
              f"{sum(ms > 100 for ms, f in gaps if first < f <= last)} gaps >100 ms")
    wall = sorted(float(r["wall_ms"]) for r in ride)
    tail = wall[-math.ceil(len(wall) / 100):]
    print(f"Race {first}–{last}: {len(wall)/hz:.2f} guest seconds in {sum(wall)/1000:.2f} s, "
          f"{1000*len(wall)/sum(wall):.2f} FPS, 1% low {1000*len(tail)/sum(tail):.2f}, "
          f"worst {wall[-1]:.2f} ms, {sum(x > 100 for x in wall)} stalls >100 ms, "
          f"{sum(int(r['interpreted']) for r in ride)} interpreted VU calls")
    if warm and (stats["interpreted"] or "new vector programs compiled" in log or
                 "compiled vector programs from" not in log):
        raise RuntimeError("Expected full reuse of the Motegi vector cache")
    faults = interruptions(stats)
    if faults:
        raise RuntimeError(f"Playback interrupted during boot, race, replay or save: {', '.join(faults)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--warm", action="store_true", help="require no interpretation or compilation")
    mode.add_argument("--captures", action="store_true",
                      help="untimed 1x --every 120 --capture-audio (US Vulkan, PAL DX12); no timing verdict")
    parser.add_argument("--playback", type=Path, help="1x Vulkan play-replay output with --every 120 --capture-audio")
    args = parser.parse_args()
    check(args.folder, args.warm, args.playback, args.captures)
