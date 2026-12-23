"""Upgrade an isolated check_install profile using two actual package entry points."""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile
import time

from desktop import EUROPE, fingerprint, program_in, valid
from check_install import verify_session


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("disc", type=Path)
    parser.add_argument("profile", type=Path, help="disposable TT [QA] .../player profile")
    parser.add_argument("--api", default="auto")
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--reuse", action="store_true",
                        help="require a packaging-only update to reuse the existing installation")
    args = parser.parse_args()
    data = args.profile.resolve(strict=True)
    if data.name != "player" or not data.parent.name.startswith("TT [QA] "):
        parser.error("Use a disposable test installation")
    setup = data / "cache/setup"
    initial = list(setup.glob("*/ready.json"))
    if len(initial) != 1 or not valid(initial[0].parent):
        parser.error("Expected one verified earlier installation")
    files = [p for p in data.iterdir() if p.name not in ("cache", "logs") and not p.name.endswith(".lock")]
    protected = {p: fingerprint(p) for item in files for p in
                 ([item] if item.is_file() else item.rglob("*")) if p.is_file()}
    program = program_in(initial[0].parent / "game")
    card = "TouristTrophy-PAL.ps2" if program == EUROPE else "TouristTrophy.ps2"
    if not {data / name for name in (card, "keys.ini", "mods/keep.txt")} <= protected.keys():
        parser.error("Expected the earlier save, key settings and mod fixture")
    old = initial[0]
    protected[old] = fingerprint(old)
    stage = Path(tempfile.mkdtemp(prefix="upgrade-", dir=data.parent))
    sessions = []
    print(stage, flush=True)

    def run(program, name, expected=None):
        before = set((data / "logs").glob("*.log"))
        start = time.monotonic()
        command = [program.resolve(strict=True), "--disc", args.disc.resolve(strict=True),
                   "--data-dir", data, "--setup-dir", setup, "--api", args.api, "--jobs", str(args.jobs)]
        if expected is None:
            command.append("--prepare")
        else:
            command.extend(["--direct", "--frames", "600", "--size", "1280x720"])
        with (stage / f"{name}.log").open("wb") as stream:
            result = subprocess.run(command, cwd=stage, stdout=stream, stderr=subprocess.STDOUT)
        for path, digest in protected.items():
            if fingerprint(path) != digest:
                raise RuntimeError(f"{name} changed {path}")
        result.check_returncode()
        if args.reuse and b"Reusing verified EE build and warmed VU cache" not in (stage / f"{name}.log").read_bytes():
            raise RuntimeError(f"{name} did not reuse the prepared cache")
        added = set((data / "logs").glob("*.log")) - before
        if expected is None:
            if added:
                raise RuntimeError("Unexpected player session during setup")
        else:
            log, = added
            loaded = re.search(r"loaded \d+ compiled vector programs from \d+ files in (.+)",
                               log.read_text(encoding="utf-8", errors="replace"))
            if not loaded or Path(loaded[1]) != expected.parent / "vu":
                raise RuntimeError(f"{name} did not load the expected vector cache")
            sessions.append(log)
        print(f"{name}: {time.monotonic()-start:.1f}s, {len(protected)} hashes intact", flush=True)

    run(args.previous, "before", old)
    run(args.candidate, "prepare")
    if args.reuse:
        new = old
    else:
        new, = set(setup.glob("*/ready.json")) - {old}
    if not valid(new.parent) or not valid(old.parent):
        raise RuntimeError("The updated and rollback installations must both be usable")
    protected[new] = fingerprint(new)
    run(args.candidate, "after", new)
    run(args.previous, "rollback", old)
    run(args.candidate, "forward", new)
    if set(setup.glob("*/ready.json")) != {old, new} or not all(valid(s.parent) for s in {old, new}):
        raise RuntimeError("Unexpected or invalid setup slots after rollback and forward")
    # Always exercise rollback and forward even if e.g. an audio sink stalled.
    for log in sessions:
        verify_session(log, program)
    print(f"Upgrade and rollback passed: {old.parent.name} -> {new.parent.name}")


if __name__ == "__main__":
    main()
