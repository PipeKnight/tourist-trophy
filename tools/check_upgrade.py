"""Upgrade an isolated check_install profile using two actual package entry points."""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile
import time

from desktop import fingerprint, valid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("disc", type=Path)
    parser.add_argument("profile", type=Path, help="disposable TT [QA] .../player profile")
    parser.add_argument("--api", default="auto")
    parser.add_argument("--jobs", type=int, default=3)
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
    if not {data / name for name in ("TouristTrophy.ps2", "keys.ini", "mods/keep.txt")} <= protected.keys():
        parser.error("Expected the earlier save, key settings and mod fixture")
    old = initial[0]
    protected[old] = fingerprint(old)
    stage = Path(tempfile.mkdtemp(prefix="upgrade-", dir=data.parent))
    print(stage, flush=True)

    def run(program, name, prepare=False):
        before = set((data / "logs").glob("*.log"))
        start = time.monotonic()
        command = [program.resolve(strict=True), "--disc", args.disc.resolve(strict=True),
                   "--data-dir", data, "--setup-dir", setup, "--api", args.api, "--jobs", str(args.jobs)]
        if prepare:
            command.append("--prepare")
        else:
            command.extend(["--direct", "--frames", "600", "--size", "1280x720"])
        with (stage / f"{name}.log").open("wb") as stream:
            result = subprocess.run(command, cwd=stage, stdout=stream, stderr=subprocess.STDOUT)
        for path, digest in protected.items():
            if fingerprint(path) != digest:
                raise RuntimeError(f"{name} changed {path}")
        result.check_returncode()
        added = set((data / "logs").glob("*.log")) - before
        if prepare:
            if added:
                raise RuntimeError("Unexpected player session during setup")
        else:
            log, = added
            text = log.read_text(errors="replace")
            if not (re.search(r"loaded [1-9]\d* compiled vector programs", text) and
                    re.search(r"\[mc\] card use so far: [1-9]\d* page reads, 0 page writes, 0 block erases", text) and
                    "[ee] stopped after 600 frames, 2949134438 cycles: frame limit reached" in text):
                raise RuntimeError(f"Unexpected execution on the reference gold card: {log}")
        print(f"{name}: {time.monotonic()-start:.1f}s, {len(protected)} hashes intact", flush=True)

    run(args.previous, "before")
    run(args.candidate, "prepare", prepare=True)
    new, = set(setup.glob("*/ready.json")) - {old}
    if not valid(new.parent) or not valid(old.parent):
        raise RuntimeError("The updated and rollback installations must both be usable")
    protected[new] = fingerprint(new)
    run(args.candidate, "after")
    run(args.previous, "rollback")
    run(args.candidate, "forward")
    print(f"Upgrade and rollback passed: {old.parent.name} -> {new.parent.name}")


if __name__ == "__main__":
    main()
