"""Run a bounded boot with a fresh capture directory and no player card."""
import argparse
import hashlib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


LIB = {"win32": ".dll", "linux": ".so", "darwin": ".dylib"}[sys.platform]


# The vector programs of a finished setup: both discs hold the same vector code, and the setup compiles every program in it.
# 1.0.2 counted 216. With ps2nr the races of the setup start 86 programs instead of 75; the other 141 are the same number as before.
PROGRAMS = 227


def compiled_batches(log):
    """Return (elapsed time, count) only for complete successful VU reports."""
    return re.findall(r"^\[vu-live \+(\d+(?:\.\d+)?)s\] ([1-9]\d*) new vector programs "
                      r"compiled in \d+(?:\.\d+)? s(?: \(\d+ with jump targets; "
                      r"generate \d+(?:\.\d+)?, compile \d+(?:\.\d+)?, link \d+(?:\.\d+)?\))?, switched in\r?\n",
                      log, re.M | re.ASCII)


def check_load(log, cache, files, programs=None):
    """A fresh process can load its vector cache only once, before compiling."""
    load = re.search(r"^\[vu-live \+\d+(?:\.\d+)?s\] loaded ([1-9]\d*) compiled vector programs "
                     r"from ([1-9]\d*) files in ([^\r\n]+)\r?\n", log, re.M | re.ASCII)
    if (log.count("compiled vector programs from") != int(files > 0) or
            (files and (not load or not load[3].strip() or int(load[2]) != files))):
        raise RuntimeError(f"Unexpected vector cache load report: {cache}")
    if programs is not None and (not load or int(load[1]) != programs):
        raise RuntimeError(f"Expected all {programs} cold programs on reload: {cache}")
    worker = re.search(r"^\[vu-live \+\d+(?:\.\d+)?s\] compiling vector programs [^\r\n]+?, into "
                       r"([^\r\n]+)\r?\n", log, re.M | re.ASCII)
    if log.count("] compiling vector programs ") != int(worker is not None) or (worker and not worker[1].strip()):
        raise RuntimeError(f"Malformed or repeated vector worker report: {cache}")
    if worker and log.find("new vector programs compiled", 0, worker.start()) != -1:
        raise RuntimeError(f"Vector compilation preceded the worker: {cache}")
    if load:
        # vu_live registers the libraries before starting its worker. Compare
        # paths within this process so a moved installation can still be audited.
        if ((worker and worker.start() < load.start()) or
                log.find("new vector programs compiled", 0, load.start()) != -1):
            raise RuntimeError(f"Vector compilation preceded the cache load: {cache}")
        if worker and worker[1] != load[3]:
            raise RuntimeError(f"Different vector load and compilation directories: {cache}")


def check_compiler(log, cache, cold, expected_programs=None, *, expanding_from=None):
    """Compare completed VU builds with the files on disk and the next process's load report."""
    libraries = set(cache.glob(f"????????-*{LIB}"))
    # The runner moves a finished library out of its work folder and then deletes the folder. Windows may keep that for a while, for example because
    # a virus scanner still reads in it; the next start deletes it. Only a folder whose library never arrived is an unfinished batch.
    finished = {p.stem[9:] for p in libraries}
    if not libraries or any(p.name[5:] not in finished for p in cache.glob("work-*")) or any(
            not p.is_file() or not p.stat().st_size or not re.fullmatch(r"[0-9a-fA-F]{8}", p.name[:8])
            for p in libraries):
        raise RuntimeError(f"Incomplete vector cache: {cache}")
    # An early exit could truncate the last report even with a usable library.
    batches = compiled_batches(log)
    previous = set() if cold else libraries
    if expanding_from is not None:
        # A second setup route may add batches. Normal warm play may not.
        if cold or not expanding_from or not expanding_from <= libraries or expected_programs is None:
            raise RuntimeError(f"Lost vector libraries during additional warm-up: {cache}")
        previous = expanding_from
    if len(batches) != len(libraries - previous) or log.count("new vector programs compiled") != len(batches):
        raise RuntimeError(f"Unexpected or incomplete vector compilation reports: {cache}")
    check_load(log, cache, len(previous), expected_programs)
    return sum(int(count) for _, count in batches), float(batches[-1][0]) if batches else None


def check_capture_times(log, expected):
    """Keep repeated captures in guest order, even when a rewind overwrites a PPM."""
    frames = []
    stamps = []
    last = 0
    for line in log.splitlines():
        if not line.startswith("[capture]"):
            continue
        match = re.fullmatch(r"\[capture\] frame (\d+) us since main: begin (\d+) display (\d+) "
                             r"open (\d+) write (\d+) close (\d+)", line, re.ASCII)
        if not match:
            raise RuntimeError(f"Unexpected capture report: {line}")
        frame, *times = map(int, match.groups())
        if times[0] < last or times != sorted(times):
            raise RuntimeError(f"Out-of-order capture times: {line}")
        last = times[-1]
        frames.append(frame)
        stamps.append(times)
    if frames != list(expected):
        raise RuntimeError(f"Unexpected capture sequence: {frames}")
    return stamps


def check_frame_halt(log, *, replay=False):
    """A later frame limit can replace the original halt in the final report."""
    allowed = {"[ee] halted: frame limit reached"}
    if replay:
        # A successful Laguna recording ends before the frame-limit check
        # on the very same vblank. The caller also checks all 36 hashes.
        allowed.add("[ee] halted: the replay is over")
    if isinstance(log, bytes):
        # Voice traces can be large. Decode only the runner's halt lines.
        halts = (line.decode("ascii", errors="replace") for line in re.findall(rb"^\[ee\] halted:.*$", log, re.M))
    else:
        halts = re.findall(r"^\[ee\] halted:.*$", log, re.M)
    for line in halts:
        if line.rstrip("\r") not in allowed:
            raise RuntimeError(f"Unexpected EE halt before the frame limit: {line}")


def verify(folder, frames, reference=None, *, captures=True, replay=False):
    log = (folder / "boot.log").read_bytes()
    # The donor returns zero even when dispatch stopped on a missing entry.
    check_frame_halt(log, replay=replay)
    if replay:
        reports = re.findall(rb"^\[replay\] same to the end: ([^\r\n]*)\r?$", log, re.M)
        if reports != [f"frames 4050 to {frames}, 36 checkpoints all equal".encode()]:
            raise RuntimeError("Laguna recording did not match all 36 guest checkpoints")
    stops = re.findall(rb"^\[ee\] stopped after[^\r\n]*", log, re.M)
    stop = re.fullmatch(rb"\[ee\] stopped after (\d+) frames, (\d+) cycles: frame limit reached",
                        stops[0]) if len(stops) == 1 else None
    if not stop or int(stop[1]) != frames:
        raise RuntimeError(f"Unexpected halt; inspect {folder / 'boot.log'}")
    if (folder / "misses.txt").exists() or b"cannot open disc image" in log:
        raise RuntimeError("Missing EE code or unreadable image")
    if b"did not finish compiling" in log or b"building failed twice" in log:
        raise RuntimeError("Incomplete background compilation")
    if not captures:
        print(f"{frames} frames, {int(stop[2])} cycles, no dispatch misses")
        return
    hashes = []
    visible = False
    for path in sorted(folder.glob("frame_*.ppm")):
        data = path.read_bytes()
        header = re.match(rb"P6\n(\d+) (\d+)\n255\n", data)
        if not header or len(data) - header.end() != 3 * int(header[1]) * int(header[2]):
            raise RuntimeError(f"Invalid frame: {path.name}")
        pixels = data[header.end():]
        if pixels and pixels != pixels[:3] * (len(pixels) // 3):
            visible = True
        hashes.append(f"{hashlib.sha256(data).hexdigest()}  {path.name}\n")
    if not visible:
        raise RuntimeError("No non-uniform frame captured")
    (folder / "SHA256SUMS").write_text("".join(hashes), encoding="ascii", newline="\n")
    if reference:
        expected = reference.read_text(encoding="ascii").splitlines()
        observed = [line.rstrip() for line in hashes]
        if sorted(expected) != sorted(observed):
            differences = sorted(set(expected) ^ set(observed))
            detail = differences[0] if differences else "duplicate checksum"
            raise RuntimeError(f"Frame list mismatch: {detail}")
        print(f"All {len(hashes)} captures match {reference.name}")
    print(f"{frames} frames, {int(stop[2])} cycles, {len(hashes)} captures, no dispatch misses")


def main():
    from translate import program_in, video_mode

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runner", type=Path)
    parser.add_argument("disc", type=Path)
    parser.add_argument("game", type=Path)
    parser.add_argument("--frames", type=int, default=600)
    parser.add_argument("--every", type=int, default=60)
    parser.add_argument("--press", action="append", default=[], metavar="FRAME:BUTTON:DURATION")
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--reference", type=Path, help="compare every captured PPM with a SHA-256 list")
    args = parser.parse_args()
    if not 0 < args.every <= args.frames or args.timeout <= 0:
        parser.error("Use positive limits and capture at least once")
    disc = args.disc.resolve(strict=True)
    game = args.game.resolve(strict=True)
    runner = args.runner.resolve(strict=True)
    disc_tool = runner.parent.parent / ("tt-disc.exe" if os.name == "nt" else "tt-disc")
    # Validate the selected disc and existing program together on warm runs too.
    subprocess.run([disc_tool, disc, game], check=True)
    folder = Path(tempfile.mkdtemp(prefix="probe-", dir=game))
    print(f"Probe: {folder}", flush=True)
    # A relative filename keeps the Windows drive letter out of guest argv[0].
    program = program_in(game)
    command = [runner, program, "--disc", disc,
               video_mode(program), "--frames", str(args.frames), "--frame-every", str(args.every),
               "--frames-dir", folder.name, "--misses", folder / "misses.txt"]
    for press in args.press:
        command.extend(["--press", press])
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GT4_", "PS2_"))}
    env.update(PS2_VU_INTERPRET="1", PS2_VU_COUNT="1")
    with (folder / "boot.log").open("wb") as log:
        subprocess.run(command, cwd=game, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                       check=True, timeout=args.timeout)
    verify(folder, args.frames, args.reference)


if __name__ == "__main__":
    main()
