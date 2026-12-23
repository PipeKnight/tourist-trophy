"""Build and run the patched desktop host without a disc, including a tiny EE program."""
import argparse
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

import backend
import desktop
from build import EXE, run
from probe import check_compiler, verify


def fixture():
    # Store 0x5aa5, send five quadwords to the VIF1 FIFO, then wait for vblank.
    words = [0x3C080010, 0x34095AA5, 0xAD091000, 0x3C0B1000]
    for offset in range(0x100, 0x150, 16):
        words.extend((0x790A0000 | offset, 0x7D6A5000))  # LQ t2,offset(t0); SQ t2,0x5000(t3)
    words.extend((0x1000FFFF, 0))
    # MPG, BAL vi1 to pair 4, return via JR vi1 to an E-bit NOP, MSCAL.
    # The first run must compile the return address as well as the caller.
    nop = (0x8000033C, 0x000002FF)
    vif = (0, 0, 0, 0x4A070000, 0x42010003, nop[1], *nop, nop[0], 0x400002FF,
           *nop, 0x1002002A, nop[1], 0x48000800, nop[1], *nop, 0x14000000, 0)
    code = struct.pack("<16I", *words).ljust(0x100, b"\0") + struct.pack("<20I", *vif)
    entry = 0x100000
    header = struct.pack("<16sHHIIIIIHHHHHH", b"\x7fELF\x01\x01\x01", 2, 8, 1, entry,
                         52, 0, 0, 52, 32, 1, 0, 0, 0)
    segment = struct.pack("<8I", 1, 0x100, entry, entry, len(code), len(code), 5, 0x100)
    return (header + segment).ljust(0x100, b"\0") + code


def check_window_cache(runner, stage, program, env):
    compiler = shutil.which(os.environ.get("CXX", "clang++"))
    if not compiler:
        raise RuntimeError("Missing VU compiler")
    cache = stage / "window-vu"
    window = dict(env, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", PS2_SDL_RENDERER="1",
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


def check_quick_load(runner, stage, program, env):
    """Prove that a rewind repeats four refreshes and a failed load repeats none."""
    for mode, cycles in (("--ntsc", 49152020), ("--pal", 58982420)):
        quick = stage / mode[2:]
        quick.mkdir()
        for damaged in (False, True):
            window = dict(env, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", PS2_SDL_RENDERER="1",
                          PS2_TEST_KEYS="7:load" if damaged else "3:save,7:load")
            result = subprocess.run([runner, program.name, "--window", mode, "--frames", "10",
                                     "--no-record", "--game-dir", quick, "--quick-dir", quick],
                                    cwd=stage, env=window, timeout=60, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT)
            log = result.stdout.decode(errors="replace")
            marker = ("[state] quick load failed: state section mismatch at iop" if damaged
                      else "[state] quick load ")
            if (result.returncode or marker not in log or "[peek] 00101000: 00005AA5" not in log or
                    f"[ee] stopped after 10 frames, {cycles} cycles:" not in log or
                    f"in {10 if damaged else 14} refreshes" not in log):
                raise RuntimeError(f"Quick load regression ({mode}, damaged={damaged}): {log[-4000:]}")
            if not damaged:
                state, = (quick / "states").glob("quick_*.state")
                with state.open("r+b") as stream:
                    if stream.read(12) != b"PS2STATE" + struct.pack("<I", 12):
                        raise RuntimeError("Unexpected quick save version")
                    stream.seek(stream.read().rindex(b"iop\0\0\0\0\0") + 12)
                    stream.write(b"X")
    print("Threaded SDL: NTSC and PAL quick load and partial-state rollback passed")


def check_setup(source, slot, jobs):
    """Run the packaged installer from its post-extraction boundary, without a game."""
    compiler = Path(shutil.which(os.environ.get("CXX", "clang++"))).absolute()
    game = slot / "game"
    game.mkdir()
    (game / desktop.PROGRAM).write_bytes(fixture())
    (game / desktop.DEPENDENCIES).write_text("Synthetic EE fixture; no IOP dependencies\n")
    disc = slot / "blank [test].iso"
    disc.write_bytes(bytes(17 * 2048))  # Sector 16 is blank; this program performs no disc reads.
    desktop.compile_runner(source, backend.ROOT / "gt4", slot, compiler, jobs)
    if (game / "entries.txt").read_bytes():
        raise RuntimeError("The synthetic program should be fully covered without extra seeds")
    desktop.warm(slot, disc, compiler, "software")
    reload = (slot / "reload.log").read_text(errors="replace")
    check_compiler(reload, slot / "vu", False, 2)
    if "4500 frames, 22118409000 cycles:" not in (slot / "warm.log").read_text(errors="replace"):
        raise RuntimeError("Unexpected synthetic setup progress")
    if "6900 frames, 33914893800 cycles:" not in (slot / "motegi.log").read_text(errors="replace"):
        raise RuntimeError("Unexpected progress in the second warm-up")
    desktop.publish(slot)
    if not desktop.valid(slot) or list(slot.rglob("*.ps2")):
        raise RuntimeError("Missing receipt or unexpected card after setup")
    (game / "entries.txt").unlink()
    if desktop.valid(slot):
        raise RuntimeError("Missing seed file passed verification")
    print("Packaged setup: two-pass translation, VU reload, receipt and missing-file check passed")


def check(work, jobs):
    source = work / "src"
    backend.prepare(source, work.parent / "downloads")
    with tempfile.TemporaryDirectory(prefix="no disc [test] ", dir=work) as tmp:
        stage = Path(tmp)
        program = stage / "test.elf"
        program.write_bytes(fixture())
        build = (stage if backend.BUNDLE.is_file() else work) / "build"
        make = ["cmake", "--build", build, "-j", str(jobs), "--target"]
        if backend.BUNDLE.is_file():
            check_setup(source, stage, jobs)
        else:
            configure = ["cmake", "-G", "Ninja", "-S", source, "-B", build,
                         "-DCMAKE_BUILD_TYPE=Release", "-DCMAKE_CXX_FLAGS=-ffp-contract=off"]
            run(*configure, "-DPS2_GENERATED=")
            run(*make, "eerecomp")
            run(build / ("eerecomp" + EXE), program, "--out", stage / "generated")
            run(*configure, f"-DPS2_GENERATED={stage / 'generated'}", "-DCMAKE_REQUIRE_FIND_PACKAGE_SDL2=ON")
        run(*make, "ps2run", "ps2padtest", "ps2savetest", "ps2eipendingtest",
            "ps2pacetest", "ps2pacecopytest", "ps2spu2mixrandomtest")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("GT4_", "PS2_"))}
        env.update(PS2_EE_LIVE="0", PS2_VU_LIVE="0", PS2_GS="cpu", PS2_NO_LOG_COPY="1",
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
        pal.write_bytes(fixture())
        with (stage / "boot.log").open("wb") as stream:
            subprocess.run([runner, pal.name, desktop.video_mode(pal.name), "--frames", "50",
                            "--no-record", "--misses", "misses.txt"], cwd=stage, env=env,
                           timeout=60, check=True, stdout=stream, stderr=subprocess.STDOUT)
        verify(stage, 50, captures=False)
        log = (stage / "boot.log").read_bytes()
        if b"[peek] 00101000: 00005AA5" not in log or b"50 frames, 294912100 cycles:" not in log:
            raise RuntimeError("The PAL fixture did not run at 50 Hz")
        check_window_cache(runner, stage, program, env)
        check_quick_load(runner, stage, program, env)
        resume = stage / ("audio-resume" + EXE)
        run(os.environ.get("CXX", "clang++"), "-std=c++20", "-O2", "-I", source / "host",
            Path(__file__).resolve().parents[1] / "tests/Test-AudioResume.cpp",
            source / "host/stretch.cpp", "-o", resume)
        subprocess.run([resume], cwd=stage, env=env, check=True, timeout=30)
        for test in ("ps2eipendingtest", "ps2pacetest", "ps2pacecopytest"):
            subprocess.run([build / (test + EXE)], cwd=stage, env=env, check=True, timeout=30)
        mix = subprocess.check_output([build / ("ps2spu2mixrandomtest" + EXE), "120"],
                                      cwd=stage, env=env, timeout=90, text=True)
        print(mix, end="")
        if "1873728 samples (1852726 not quiet), fingerprint 64EFDF5544AA83C0" not in mix:
            raise RuntimeError("Unexpected sound-chip output or guest memory")
        if "SPU2 rewind: sample-exact" not in mix:
            raise RuntimeError("Missing SPU2 save and rewind check")
        for profile in ("classic", "racing-triggers", "wheel"):
            subprocess.run([build / ("ps2padtest" + EXE)], cwd=stage, check=True, timeout=90,
                           env=dict(env, PS2_PAD_PROFILE=profile))
        subprocess.run([build / ("ps2savetest" + EXE), stage / "cards"], cwd=stage,
                       env=env, check=True, timeout=180)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    check(args.work.resolve(), args.jobs)
