"""Build and run the patched desktop host without a disc, including a tiny EE program."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

import backend
import desktop
from build import EXE, run
from probe import check_capture_times, check_compiler, verify


def fixture_disc(payload=b"Synthetic volume"):
    """Minimal ISO root and data extent for the launcher's TT.VOL comparison."""
    block = 2048
    blocks = 19 + (len(payload) + block - 1) // block
    image = bytearray(blocks * block)

    def record(name, sector, size, flags):
        length = (34 + len(name)) & ~1
        entry = bytearray(length)
        entry[0] = length
        for offset, value in ((2, sector), (10, size)):
            struct.pack_into("<I", entry, offset, value)
            struct.pack_into(">I", entry, offset + 4, value)
        entry[25] = flags
        entry[28:32] = b"\1\0\0\1"
        entry[32] = len(name)
        entry[33:33 + len(name)] = name
        return entry

    root = record(b"\0", 18, block, 2)
    directory = root + record(b"\1", 18, block, 2) + record(b"TT.VOL;1", 19, len(payload), 0)
    image[16 * block:16 * block + 7] = b"\1CD001\1"
    image[16 * block + 156:16 * block + 190] = root
    image[17 * block:17 * block + 7] = b"\xffCD001\1"
    image[18 * block:18 * block + len(directory)] = directory
    image[19 * block:19 * block + len(payload)] = payload
    return bytes(image)


def fixture(height=448):
    # Store 0x5aa5, send five quadwords to the VIF1 FIFO, then wait for vblank.
    words = [0x3C080010, 0x34095AA5, 0xAD091000, 0x3C0B1000]
    for offset in range(0x100, 0x150, 16):
        words.extend((0x790A0000 | offset, 0x7D6A5000))  # LQ t2,offset(t0); SQ t2,0x5000(t3)
    # MPG, BAL vi1 to pair 4, return via JR vi1 to an E-bit NOP, MSCAL.
    # The first run must compile the return address as well as the caller.
    nop = (0x8000033C, 0x000002FF)
    vif = (0, 0, 0, 0x4A070000, 0x42010003, nop[1], *nop, nop[0], 0x400002FF,
           *nop, 0x1002002A, nop[1], 0x48000800, nop[1], *nop, 0x14000000, 0)
    # Display circuit 1, interlaced frame mode. Keep the EE instructions
    # identical for both standards; the ELF carries the display dimensions.
    words.append(0x3C0C1200)  # LUI t4,0x1200
    data = struct.pack("<20I", *vif)
    for reg, value in ((0, 1), (0x20, 3), (0x70, 10 << 9), (0x80, (639 << 32) | ((height - 1) << 44))):
        words.extend((0xDD0A0000 | (0x100 + len(data)), 0xFD8A0000 | reg))  # LD t2 / SD t2
        data += struct.pack("<Q", value)
    # GIF packed A+D: FRAME, ZBUF (no writes), SCISSOR, PRIM (sprite).
    # Two adjacent, differently coloured sprites cover all 640 columns.
    writes = [(10 << 16, 0x4C), (1 << 32, 0x4E), ((639 << 16) | (255 << 48), 0x40), (6, 0)]
    for left, right, rgb in ((0, 224, 0xC08020), (224, 640, 0x1030E0)):
        writes.extend(((0x80000000 | rgb, 1), (left << 4, 5), ((right << 4) | (256 << 20), 5)))
    for value, reg in [((1 << 60) | 0x8000 | len(writes), 0xE), *writes]:
        words.extend((0x790A0000 | (0x100 + len(data)), 0x7D6A6000))  # LQ / SQ to GIF FIFO
        data += struct.pack("<QQ", value, reg)
    words.extend((0, 0x1000FFFF, 0))
    code = struct.pack(f"<{len(words)}I", *words).ljust(0x100, b"\0") + data
    entry = 0x100000
    header = struct.pack("<16sHHIIIIIHHHHHH", b"\x7fELF\x01\x01\x01", 2, 8, 1, entry,
                         52, 0, 0, 52, 32, 1, 0, 0, 0)
    segment = struct.pack("<8I", 1, 0x100, entry, entry, len(code), len(code), 5, 0x100)
    return (header + segment).ljust(0x100, b"\0") + code


# The fixture spins in a two-instruction loop. At 60000/1001 Hz each fifth
# field takes one extra loop iteration before the next interrupt.
def ntsc_cycles(fields):
    return 4920116 * fields + 2 * (fields // 5)


PAL_FIELD = 5898242
SYNTHETIC = 4  # vector programs after the setup: the fixture starts two, and the setup finds two more in its code


def check_picture(runner, stage, program, env, mode, height, auto=False):
    out = stage / f"picture-{mode[2:]}-{'auto' if auto else 'cpu'}"
    out.mkdir()
    settings = dict(env, PS2_SCALE="1", PS2_PREWARM_STANDARD="0")
    # Check opt-in logging and its absence on both rendering paths.
    trace = auto == (mode == "--pal")
    if trace:
        settings["PS2_READBACK_LOG"] = "1"
    if auto:
        settings.pop("PS2_GS")
        settings["PS2_GS_WAIT_MIP"] = "1"  # two pictures end sooner than the last drawing program compiles on a busy computer
        if mode == "--ntsc":  # a hosted runner may have only a software driver; PAL keeps the players' rule and may fall back
            settings["PS2_GPU_SOFTWARE_ADAPTER"] = "1"
    result = subprocess.run([runner, program.name, mode, "--frames", "2", "--no-record",
                             "--frame-every", "2", "--frames-dir", out, "--misses", out / "misses.txt"],
                            cwd=stage, env=settings, timeout=300, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    log = result.stdout.decode(errors="replace")
    captures = check_capture_times(log, [2] if trace else [])
    frame = out / "frame_00002.ppm"
    row = bytes.fromhex("2080c0") * 224 + bytes.fromhex("e03010") * 416
    expected = f"P6\n640 {height}\n255\n".encode() + row * height
    cycles = ntsc_cycles(2) if mode == "--ntsc" else 2 * PAL_FIELD
    if (result.returncode or (out / "misses.txt").exists() or "[gs] 2 primitives drawn," not in log or
            f"[ee] stopped after 2 frames, {cycles} cycles: frame limit reached" not in log or
            not frame.is_file() or frame.read_bytes() != expected):
        raise RuntimeError(f"Incorrect translated GIF picture in {out}: {log[-3500:]}")
    adapter = next((line for line in log.splitlines() if line.startswith("[gpu] ") and
                    line.endswith((" on Metal", " on Vulkan", " on Direct3D 12"))), None)
    if "[gs] WebGPU unavailable" in log:
        adapter = None
    elif auto and not adapter:
        raise RuntimeError(f"Missing adapter or explicit CPU fallback: {log[-3500:]}")
    print(f"{mode}: exact 640x{height} GIF sprites: {adapter or ('CPU fallback' if auto else 'CPU GS')}")
    path = "Auto" if auto else "CPU"
    if trace:
        begin, display, opened, written, closed = captures[0]
        print(f"{mode} {path}: frame 2 capture in us: display {display-begin}, "
              f"open {opened-display}, write {written-opened}, close {closed-written}")
    else:
        print(f"{mode} {path}: capture logging off")


def check_window_cache(runner, stage, program, env):
    compiler = shutil.which(os.environ.get("CXX", "clang++"))
    if not compiler:
        raise RuntimeError("Missing VU compiler")
    cache = stage / "window-vu"
    window = dict(env, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", SDL_RENDER_DRIVER="software",
                  PS2_SDL_RENDERER="1", PS2_IOP_LIVE="0",
                  PS2_FRAME_LOG="frames.txt", PS2_VU_CXX=compiler, PS2_VU_LIVE=str(cache),
                  PS2_VU_LIVE_DRAIN="1", PS2_VU_LIVE_DELAY_MS="300")
    for cold in (True, False):
        # Match the launcher: a child compiler inheriting the output handle
        # must not extend the wait for the runner. Retain the last log on CI.
        trace = stage.parent / ("window-cold.log" if cold else "window-repeat.log")
        try:
            with trace.open("wb") as stream:
                result = subprocess.run([runner, program.name, "--window", "--ntsc", "--frames", "2",
                                         "--no-record", "--game-dir", stage, "--quick-dir", stage],
                                        cwd=stage, env=window, timeout=180, stdout=stream,
                                        stderr=subprocess.STDOUT)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"Window timeout (cold={cold}): {trace.read_text(errors='replace')[-4000:]}") from exc
        log = trace.read_text(errors="replace")
        built, _ = check_compiler(log, cache, cold, None if cold else 2)
        if (result.returncode or "[peek] 00101000: 00005AA5" not in log or
                "[ee] stopped after 2 frames" not in log or "[window] presenting through SDL" not in log or
                f"[vu1] {int(cold)} interpreted calls at exit" not in log or built != (2 if cold else 0)):
            raise RuntimeError(f"Window VU cache regression (cold={cold}): {log[-4000:]}")
    print("Threaded SDL: VU caller and JR target reused without interpretation")


def check_quick_load(runner, stage, program, env, *, sound_record):
    """Prove that a rewind repeats four refreshes and a failed load repeats none."""
    for mode, cycles in (("--ntsc", ntsc_cycles(10)), ("--pal", 10 * PAL_FIELD)):
        quick = stage / mode[2:]
        quick.mkdir()
        cases = [("save", None), ("iop", "state section mismatch at iop")]
        if sound_record:
            cases[1:1] = [("legacy", None), ("flag", "invalid SPU2 block flag")]
        for case, reason in cases:
            if case != "save":
                with state.open("wb") as stream:
                    stream.write(original[:-576] if case == "legacy" else original)
                    if reason:
                        stream.seek(-568 if case == "flag" else original.rindex(b"iop\0\0\0\0\0"),
                                    os.SEEK_END if case == "flag" else os.SEEK_SET)
                        stream.write(b"X")
            window = dict(env, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", SDL_RENDER_DRIVER="software",
                          PS2_SDL_RENDERER="1", PS2_IOP_LIVE="0",
                          PS2_TEST_KEYS="3:save,7:load" if case == "save" else "7:load")
            result = subprocess.run([runner, program.name, "--window", mode, "--frames", "10",
                                     "--no-record", "--game-dir", quick, "--quick-dir", quick],
                                    cwd=stage, env=window, timeout=60, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT)
            log = result.stdout.decode(errors="replace")
            marker = f"[state] quick load failed: {reason}" if reason else "[state] quick load "
            if (result.returncode or marker not in log or (not reason and "(frame 3)" not in log) or
                    "[peek] 00101000: 00005AA5" not in log or
                    f"[ee] stopped after 10 frames, {cycles} cycles:" not in log or
                    f"in {10 if reason else 14} refreshes" not in log):
                raise RuntimeError(f"Quick load regression ({mode}, {case}): {log[-4000:]}")
            if case == "save":
                state, = (quick / "states").glob("quick_*.state")
                original = state.read_bytes()
                end = b"end" + bytes(5)
                if original[:12] != b"PS2STATE" + struct.pack("<I", 13) or original[-8:] != end:
                    raise RuntimeError("Unexpected quick save version or end")
                if (original[-584:-568] == end + b"ttspu01\0") != sound_record:
                    raise RuntimeError("Expected the optional v13 sound record after the original end tag")
    print("Threaded SDL: NTSC and PAL quick load and partial-state rollback passed")
    print("Both regions loaded legacy v13 and rejected a damaged SPU2 flag with rollback" if sound_record else
          "The engine keeps no sound flags in a quick save, see patches/NOT-IN-ORDER.md")


def check_resume_input(runner, stage, program, env):
    """Without a recorder, an unchanged host pad must still replace saved input."""
    def sample(name, frame, *args, rewind=False):
        state = stage / f"{name}.state"
        settings = dict(env, PS2_TEST_KEYS="3:save,7:load") if rewind else env
        result = subprocess.run([runner, program.name, "--ntsc", "--no-record", "--frames", str(frame + 1),
                                 "--quick-dir", stage, "--save-state", f"{frame}:{state.name}", *args],
                                cwd=stage, env=settings,
                                timeout=60, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        marker = b"[state] quick load " if rewind else b"[state] loaded frame 3"
        if result.returncode or (frame > 3 and marker not in result.stdout) or (
                rewind and (b"(frame 3)" not in result.stdout or b"in 14 refreshes" not in result.stdout)):
            raise RuntimeError(f"Pad restore {name}: {result.stdout[-1500:]!r}")
        data = state.read_bytes()
        # v12 SIO2: tag, 26 32-bit registers, then the input and output byte queues.
        pos = data.rindex(b"sio2\0\0\0\0") + 8 + 26 * 4
        for _ in range(2):
            pos += 4 + struct.unpack_from("<I", data, pos)[0]
        return struct.unpack_from("<BxH4B", data, pos)

    load = ("--load-state", "held.state")
    neutral = (1, 0, 128, 128, 128, 128)
    if (sample("held", 3, "--press", "1:cross+lleft:9") != (1, 0x4000, 128, 128, 0, 128) or
            sample("released", 5, *load) != neutral or
            sample("rewound", 9, "--press", "1:cross+lleft:3", rewind=True) != neutral or
            sample("changed", 5, *load, "--press", "4:square+lright:5") != (1, 0x8000, 128, 128, 255, 128)):
        raise RuntimeError("SIO2 did not follow live buttons and steering after load")
    print("SIO2: released throttle, centered steering and new brake input after load")


def check_reconnect(runner, stage, program, env):
    """Unplug a virtual pad twice, reusing its number before each old hold expires."""
    for profile, control, pressure in (("classic", "button 0 a", 0),
                                       ("racing-triggers", "axis 0 righttrigger 32767", 255)):
        out = stage / profile
        out.mkdir()
        script = out / "pad.txt"
        commands = ["1 plug 0", "2 plug 1", "6 button 1 a 60"]
        expected = []
        for frame in (8, 44):
            commands.extend([f"{frame} {control} 16", f"{frame+4} unplug 0", f"{frame+8} plug 0",
                             f"{frame+10} {control} 18"])
            expected.extend([(frame, "4000", pressure), (frame+4, "0000", 0),
                             (frame+10, "4000", pressure), (frame+28, "0000", 0)])
        script.write_text("\n".join(commands) + "\n", encoding="ascii")
        window = dict(env, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", SDL_RENDER_DRIVER="software",
                      PS2_SDL_RENDERER="1", PS2_PAD_SCRIPT=str(script), PS2_PAD_LOG="1", PS2_NO_BEEP="1",
                      PS2_PAD_PROFILE=profile, PS2_ONE_THREAD="1")
        result = subprocess.run([runner, program.name, "--window", "--ntsc", "--frames", "84",
                                 "--no-record", "--game-dir", out, "--quick-dir", out],
                                cwd=stage, env=window, timeout=40, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, errors="replace")
        log = result.stdout
        plugs = re.findall(r"^\[pad\] ps2run virtual controller 0 (.*?) port 1$", log, re.M)
        events = re.findall(r"^\[pad\] frame (\d+) port ([12]) buttons (\w+) .*, lt 0 rt (\d+)$", log, re.M)
        # Port two must still release on schedule. Clearing all pending
        # holds on either disconnect would leave its Cross button down.
        def changes(port):
            return [(int(t), buttons, int(rt)) for t, p, buttons, rt in events if p == port and int(t) >= 6]
        if (result.returncode or f"84 frames, {ntsc_cycles(84)} cycles: frame limit reached" not in log or
                plugs != ["(virtual) in", "unplugged from"] * 2 + ["(virtual) in"] or
                changes("1") != expected or changes("2") != [(6, "4000", pressure), (66, "0000", 0)]):
            raise RuntimeError(f"SDL reconnect failed for {profile}: {events}\n{log[-4000:]}")
        print(f"SDL {profile}: two reconnects, eight transitions and independent port two release")


def check_menu_audio(runner, stage, program, env):
    """Keep the device held from the virtual Guide menu through the state request."""
    for action, downs in (("save", 1), ("load", 2)):
        quick = stage / f"menu-{action}"
        quick.mkdir()
        script = quick / "pad.txt"
        script.write_text("1 plug 0\n" + "".join(
            f"{12 + 18*i} button 0 {key} 6\n"
            for i, key in enumerate(["guide"] + ["dpdown"] * downs + ["a"])))
        window = dict(env, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", SDL_RENDER_DRIVER="software",
                      PS2_SDL_RENDERER="1", PS2_PAD_SCRIPT=str(script), PS2_NO_BEEP="1")
        # A capture on the menu frame forces the single-threaded window path.
        result = subprocess.run([runner, program.name, "--window", "--ntsc", "--frames", "24",
                                 "--frame-every", "12", "--frames-dir", quick,
                                 "--no-record", "--game-dir", quick, "--quick-dir", quick],
                                cwd=stage, env=window, timeout=30, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        log = result.stdout.decode(errors="replace")
        if (result.returncode or f"the quick menu closes (Quick {action})" not in log or
                log.count("[audio] menu to quick key: ") != 1 or
                log.count("the game stood still for ") != 1 or
                f"[ee] stopped after 24 frames, {ntsc_cycles(24)} cycles:" not in log or
                len(list((quick / "states").glob("quick_*.state"))) != int(action == "save")):
            raise RuntimeError(f"Menu {action} regression: {log[-4000:]}")
    print("SDL: menu audio held through save and missing-state load")


def profile_arguments(profile, target, disc, data):
    """Validate both actions before running either, even on a cold install."""
    if profile["start"].get("opens") != "game":
        raise RuntimeError("The installed profile does not declare direct play")
    values = {"{input:game}": str(disc), "{data}": str(data), "{data}/cache/setup": f"{data}/cache/setup"}
    commands = []
    for action, flag in (("prepare", "--prepare"), ("start", "--direct")):
        spec = profile[action]
        if not isinstance(spec["program"], list) or spec["program"].count(target) != 1 or spec["args"] != [
                flag, "--disc", "{input:game}", "--data-dir", "{data}", "--setup-dir", "{data}/cache/setup"]:
            raise RuntimeError(f"Unexpected {action} command for {target}: {spec}")
        commands.append([values.get(s, s) for s in spec["args"]])
    return commands


def launcher_arguments(entry, disc, data):
    """Resolve the installed archive's profile as the launcher would after extraction."""
    bundle = entry.parents[2] if sys.platform == "darwin" else entry.parent
    directory = bundle.parent if sys.platform == "darwin" else bundle
    profile = json.loads((directory / "recomplauncher.json").read_bytes())
    target = bundle.name if sys.platform == "darwin" else "TouristTrophy-Linux-x64.AppImage"
    return profile_arguments(profile, target, disc, data)


def check_entries(stage, disc, jobs, entries):
    """Prepare via the image's launcher, then reuse the result via the archive's launcher."""
    data = stage / "player [test]"
    setup = data / "cache/setup"
    # Replace only the reader in this throwaway test. Never include a
    # retail disc, or this fixture reader, in a package.
    reader = stage / "fixture reader"
    pal_disc = stage / "Europe [test].iso"
    shutil.copyfile(disc, pal_disc)
    (stage / desktop.USA).write_bytes(fixture())
    (stage / desktop.EUROPE).write_bytes(fixture(512))
    reader.write_text('#!/bin/sh\nset -eu\n'
                      'case "$(basename "$1")" in\n'
                      f'  "{disc.name}") program={desktop.USA} ;;\n'
                      f'  "{pal_disc.name}") program={desktop.EUROPE} ;;\n'
                      '  *) exit 2 ;;\n'
                      'esac\n'
                      'cp "$(dirname "$0")/$program" "$2/$program"\n'
                      'echo "Synthetic EE fixture; no IOP dependencies" > "$2/dependencies.sha256"\n')
    reader.chmod(0o755)
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", APPIMAGE_EXTRACT_AND_RUN="1")
    args = ["--disc-tool", reader, "--jobs", str(jobs),
            "--api", "software", "--presentation", "sdl", "--no-card"]
    receipts = {}
    launches = {}
    for image, program in ((disc, desktop.USA), (pal_disc, desktop.EUROPE)):
        prepare, start = launcher_arguments(entries[1], image, data)
        if program == desktop.EUROPE:
            missing = subprocess.run([entries[1], *start, *args, "--frames", "10"], cwd=stage, env=env,
                                     timeout=120, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            if (not missing.returncode or "Setup missing or incomplete" not in missing.stdout or
                    {p: p.read_bytes() for p in setup.glob("*/ready.json")} != receipts):
                raise RuntimeError(f"Direct launch accepted an unprepared region: {missing.stdout}")
        output = subprocess.check_output([entries[0], *prepare, *args], cwd=stage, env=env,
                                         timeout=1800, text=True)
        if output.count(desktop.DAMAGED) != 1 or output.count("Checking the game data on the disc image, 100 %") != 1:
            raise RuntimeError(f"Expected a single warning for the synthetic volume: {output[-2000:]}")
        receipt, = set(setup.glob("*/ready.json")) - receipts.keys()
        slot = receipt.parent
        if (data / "logs").exists() or not desktop.valid(slot) or desktop.program_in(slot / "game") != program:
            raise RuntimeError(f"Unexpected preparation for {program}")
        if program == desktop.EUROPE:
            for name, fields in (("warm.log", 5100), ("motegi.log", 6900), ("reload.log", 1)):
                text = (slot / name).read_text(errors="replace")
                if f"{fields} frames, {fields * PAL_FIELD} cycles:" not in text or " --pal " not in text:
                    raise RuntimeError(f"Unexpected PAL setup progress: {name}")
            check_compiler((slot / "reload.log").read_text(errors="replace"), slot / "vu", False, SYNTHETIC)
        receipts[receipt] = receipt.read_bytes()
        launches[program] = (slot, start)

    for program in (desktop.USA, desktop.EUROPE, desktop.USA):
        slot, start = launches[program]
        before = set((data / "logs").glob("*.log"))
        result = subprocess.check_output([entries[1], *start, *args, "--frames", "10"], cwd=stage,
                                         env=env, timeout=120, text=True)
        session, = set((data / "logs").glob("*.log")) - before
        log = session.read_text(errors="replace")
        check_compiler(log, slot / "vu", False, SYNTHETIC)
        cycles = 10 * PAL_FIELD if program == desktop.EUROPE else ntsc_cycles(10)
        quick = program if program == desktop.EUROPE else f'"{data.name}"'
        if ("Reusing verified EE build and warmed VU cache" not in result or
                result.count(desktop.DAMAGED) != 1 or "Checking the game data" in result or
                log.count("[setup] disc contents: differ from the known disc") != 1 or
                f" {program} --disc " not in log or f" --quick-dir {quick} " not in log or
                not desktop.quick_directory(data, program).is_dir() or f' --game-dir "{data.name}" ' not in log or
                f" files in {slot / 'vu'}\n" not in log or
                f"[ee] stopped after 10 frames, {cycles} cycles: frame limit reached" not in log or
                "[window] presenting through SDL" not in log or list(data.rglob("*.ps2")) or
                {p: p.read_bytes() for p in setup.glob("*/ready.json")} != receipts):
            raise RuntimeError(f"Unexpected synthetic direct launch: {result}\n{log[-3500:]}")
    print("Package entry points: synthetic USA/PAL prepare, missing-region rejection and USA/PAL/USA SDL reuse passed")
    source, = setup.glob("src-*")
    return source, launches[desktop.USA][0]


def check_setup(work, stage, jobs, entries):
    """Run the packaged installer from its post-extraction boundary, without a game."""
    disc = stage / "blank [test].iso"
    disc.write_bytes(fixture_disc())
    if entries:
        source, slot = check_entries(stage, disc, jobs, entries)
    else:
        source, slot = work / "src", stage
        backend.prepare(source, work.parent / "downloads")
        compiler = Path(shutil.which(os.environ.get("CXX", "clang++"))).absolute()
        (slot / "game").mkdir()
        (slot / "game" / desktop.PROGRAM).write_bytes(fixture())
        (slot / "game" / desktop.DEPENDENCIES).write_text("Synthetic EE fixture; no IOP dependencies\n")
        desktop.compile_runner(source, backend.ROOT / "gt4", slot, compiler, jobs)
        desktop.warm(slot, disc, compiler, "software", jobs)
        desktop.publish(slot)
    game = slot / "game"
    if (game / "entries.txt").read_bytes():
        raise RuntimeError("The synthetic program should be fully covered without extra seeds")
    reload = (slot / "reload.log").read_text(errors="replace")
    check_compiler(reload, slot / "vu", False, SYNTHETIC)
    if f"4500 frames, {ntsc_cycles(4500)} cycles:" not in (slot / "warm.log").read_text(errors="replace"):
        raise RuntimeError("Unexpected synthetic setup progress")
    if f"6900 frames, {ntsc_cycles(6900)} cycles:" not in (slot / "motegi.log").read_text(errors="replace"):
        raise RuntimeError("Unexpected progress in the second warm-up")
    if not desktop.valid(slot) or list(slot.rglob("*.ps2")):
        raise RuntimeError("Missing receipt or unexpected card after setup")
    (game / "entries.txt").unlink()
    if desktop.valid(slot):
        raise RuntimeError("Missing seed file passed verification")
    print("Packaged setup: two-pass translation, VU reload, receipt and missing-file check passed")
    return source, slot / "build"


def check_linux_display(build, stage, program, env, script):
    """Verify X11 geometry and the no-hardware notice on a software-only Vulkan driver."""
    run("cmake", "--build", build, "-j", "1", "--target", "ps2fullscreentest")
    for mode in ("bare", "managed"):
        subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 1600x1200x24 -nolisten tcp -noreset",
                        "bash", script, (build / "ps2fullscreentest").resolve(),
                        (stage / f"geometry-{mode}.log").resolve(), mode],
                       timeout=60, check=True)
    icd, = Path("/usr/share/vulkan/icd.d").glob("lvp_icd*.json")
    for api in ("auto", "vulkan", "cpu"):
        settings = dict(env, SDL_VIDEODRIVER="dummy", SDL_RENDER_DRIVER="software", SDL_AUDIODRIVER="dummy",
                        PS2_SDL_RENDERER="1", PS2_PREWARM_STANDARD="0", VK_DRIVER_FILES=str(icd),
                        VK_ICD_FILENAMES=str(icd))
        if api != "cpu":
            settings.pop("PS2_GS")
        if api == "vulkan":
            settings["PS2_GPU_BACKEND"] = api
        result = subprocess.run([build / "ps2run", program.name, "--window", "--ntsc", "--no-record",
                                 "--frames", "90", "--game-dir", stage, "--quick-dir", stage],
                                cwd=stage, env=settings, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, errors="replace", timeout=60)
        log = result.stdout
        fallback = api != "cpu"
        if (result.returncode or f"[ee] stopped after 90 frames, {ntsc_cycles(90)} cycles:" not in log or
                "[window] presenting through SDL" not in log or
                ("has only a software adapter" in log) != fallback or
                ("not used (PS2_GPU_SOFTWARE_ADAPTER=1 allows it)" in log) != fallback or
                ("[gs] WebGPU unavailable, using the software renderer" in log) != fallback or
                log.count("[window] the player is told that no graphics card could be used") != int(fallback) or
                log.count("[window] the player is told: F1: menu and quit") != int(not fallback)):
            raise RuntimeError(f"Unexpected {api} software display or notices: {log[-5000:]}")
        print(f"Linux {api}: software display, no-card warning={fallback}, F1 hint={not fallback}")


def check(work, jobs, entries=None, x11=None):
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="no disc [test] ", dir=work) as tmp:
        stage = Path(tmp)
        program = stage / "test.elf"
        program.write_bytes(fixture())
        if backend.BUNDLE.is_file():
            source, build = check_setup(work, stage, jobs, entries)
        else:
            source, build = work / "src", work / "build"
            backend.prepare(source, work.parent / "downloads")
            configure = ["cmake", "-G", "Ninja", "-S", source, "-B", build,
                         "-DCMAKE_BUILD_TYPE=Release", "-DCMAKE_CXX_FLAGS=-ffp-contract=off"]
            run(*configure, "-DPS2_GENERATED=")
            run("cmake", "--build", build, "-j", str(jobs), "--target", "eerecomp")
            run(build / ("eerecomp" + EXE), program, "--out", stage / "generated")
            run(*configure, f"-DPS2_GENERATED={stage / 'generated'}", "-DPS2_REQUIRE_SDL2=ON")
        run("cmake", "--build", build, "-j", str(jobs), "--target",
            "ps2run", "ps2padtest", "ps2wheelpagetest", "ps2savetest", "ps2eipendingtest",
            "ps2pacetest", "ps2pacecopytest", "ps2spu2mixrandomtest", "ps2soundstarttest", "ps2floattest",
            "ps2uploadtest", "ps2formattest", "ps2frameclocktest", "ps2startsdltest")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("GT4_", "PS2_"))}
        env.update(PS2_EE_LIVE="0", PS2_VU_LIVE="0", PS2_VU_LIVE_JOBS=str(min(jobs, 2)),
                   PS2_GS="cpu", PS2_NO_LOG_COPY="1",
                   PS2_PEEK="101000,4", PS2_WHEEL_FFB="trace")
        runner = build / ("ps2run" + EXE)
        with (stage / "boot.log").open("wb") as stream:
            subprocess.run([runner, program.name, "--ntsc", "--frames", "2", "--no-record",
                            "--misses", "misses.txt"], cwd=stage, env=env, timeout=60, check=True,
                           stdout=stream, stderr=subprocess.STDOUT)
        log = (stage / "boot.log").read_bytes()
        if b"[peek] 00101000: 00005AA5" not in log:
            raise RuntimeError(f"EE store not observed: {log[-1500:]!r}")
        verify(stage, 2, captures=False)
        pal = stage / desktop.EUROPE
        pal.write_bytes(fixture(512))
        with (stage / "boot.log").open("wb") as stream:
            subprocess.run([runner, pal.name, desktop.video_mode(pal.name), "--frames", "50",
                            "--no-record", "--misses", "misses.txt"], cwd=stage, env=env,
                           timeout=60, check=True, stdout=stream, stderr=subprocess.STDOUT)
        verify(stage, 50, captures=False)
        log = (stage / "boot.log").read_bytes()
        if b"[peek] 00101000: 00005AA5" not in log or f"50 frames, {50 * PAL_FIELD} cycles:".encode() not in log:
            raise RuntimeError("The PAL fixture did not run at 50 Hz")
        for auto in (False, True):
            check_picture(runner, stage, program, env, "--ntsc", 448, auto)
            check_picture(runner, stage, pal, env, "--pal", 512, auto)
        window_source = (source / "host/window.cpp").read_text(encoding="utf-8")
        if x11:
            check_linux_display(build, stage, program, env, x11)
        check_window_cache(runner, stage, program, env)
        check_quick_load(runner, stage, program, env,
                         sound_record="ttspu01" in (source / "runtime/src/iop/spu2.cpp").read_text(encoding="utf-8"))
        check_resume_input(runner, stage, program, env)
        if "std::erase_if(g_holds, [n]" in window_source:
            check_reconnect(runner, stage, program, env)
        else:
            print("The engine keeps scripted releases of an unplugged virtual pad, see patches/NOT-IN-ORDER.md")
        check_menu_audio(runner, stage, program, env)
        sound_tests = ["Test-AudioResume.cpp"]
        if "pacing_ms" in (source / "host/stretch.hpp").read_text(encoding="utf-8"):
            sound_tests.append("Test-AudioAccounting.cpp")  # needs the corrected queue report, see patches/NOT-IN-ORDER.md
        for name in sound_tests:
            resume = stage / (Path(name).stem + EXE)
            run(os.environ.get("CXX", "clang++"), "-std=c++20", "-O2", "-I", source / "host",
                Path(__file__).resolve().parents[1] / "tests" / name, source / "host/stretch.cpp", "-o", resume)
            subprocess.run([resume], cwd=stage, env=env, check=True, timeout=30)
        for test in ("ps2eipendingtest", "ps2pacetest", "ps2pacecopytest", "ps2soundstarttest", "ps2floattest", "ps2uploadtest", "ps2formattest", "ps2frameclocktest", "ps2startsdltest"):
            subprocess.run([build / (test + EXE)], cwd=stage, env=env, check=True, timeout=30)
        mix = subprocess.check_output([build / ("ps2spu2mixrandomtest" + EXE), "120"],
                                      cwd=stage, env=env, timeout=90, text=True)
        print(mix, end="")
        # The ps2nr mixer has a different reverb filter, routing and timed ENVX reads. Its commit 960eee8 keeps the sign of a loud reverb;
        # with that one line undone the same engine still gives the sum before it, 1205072 not quiet and DCBFFF28DB87C1E7.
        if "1873728 samples (1205118 not quiet), fingerprint A261C4D570719CC8" not in mix:
            raise RuntimeError("Unexpected sound-chip output or guest memory")
        if "SPU2 rewind: sample-exact in memory" not in mix or "SPU2 disk reload: repeatable" not in mix:
            raise RuntimeError("Missing SPU2 save and rewind check")
        for profile in ("classic", "racing-triggers", "wheel"):
            subprocess.run([build / ("ps2padtest" + EXE)], cwd=stage, check=True, timeout=90,
                           env=dict(env, PS2_PAD_PROFILE=profile))
        # wheels and pedals that tremble, stay down or never come back: the page must not wait for ever
        subprocess.run([build / ("ps2wheelpagetest" + EXE)], cwd=stage, env=env, check=True, timeout=60)
        subprocess.run([build / ("ps2savetest" + EXE), stage / "cards"], cwd=stage,
                       env=env, check=True, timeout=180)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--x11", type=Path, help="run the Linux Xvfb and software adapter checks with this script")
    parser.add_argument("--entries", type=Path, nargs=2, metavar=("IMAGE", "UNPACKED"),
                        help="exercise POSIX package launchers with a synthetic disc reader")
    args = parser.parse_args()
    if args.entries and (os.name == "nt" or not backend.BUNDLE.is_file()):
        parser.error("--entries requires a packaged Linux or macOS runtime")
    check(args.work.resolve(), args.jobs, [p.resolve(strict=True) for p in args.entries] if args.entries else None,
          args.x11.resolve(strict=True) if args.x11 else None)
