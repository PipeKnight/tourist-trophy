"""Cold install, warm start and damaged-cache repair in a new disposable profile."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import zipfile

from desktop import LIB, RUNNER, fingerprint, valid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path, help="portable EXE or AppImage")
    parser.add_argument("archive", type=Path, help="Easy Setup ZIP or extracted AppRun")
    parser.add_argument("disc", type=Path)
    parser.add_argument("card", type=Path, help="known good card to copy")
    parser.add_argument("work", type=Path)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--api", default="auto")
    args = parser.parse_args()
    root = Path(tempfile.mkdtemp(prefix="TT [QA] ", dir=args.work.resolve()))
    print(root, flush=True)
    data = root / "player"
    data.mkdir()
    portable = args.program.resolve(strict=True)
    if args.archive.suffix == ".zip":
        with zipfile.ZipFile(args.archive) as z:
            if sorted(z.namelist()) != sorted((portable.name, "recomplauncher.json")):
                raise RuntimeError("Unexpected ZIP contents")
            z.extractall(root)
        installed = root / portable.name
        if fingerprint(installed) != fingerprint(portable):
            raise RuntimeError("Installed EXE differs from portable download")
    else:
        installed = args.archive.resolve(strict=True)
    card = data / "TouristTrophy.ps2"
    shutil.copyfile(args.card, card)
    keys, mod = data / "keys.ini", data / "mods/keep.txt"
    keys.write_text("cross = P, Space\nlook = soft\n")
    mod.parent.mkdir()
    mod.write_text("unrelated player data\n")
    expected = {p: fingerprint(p) for p in (keys, mod, card, args.card)}
    setup = data / "cache/setup"

    def invoke(exe, name, *options, failure=None):
        log = root / f"{name}.log"
        start = time.monotonic()
        with log.open("wb") as stream:
            result = subprocess.run([exe, "--disc", args.disc.resolve(), "--data-dir", data,
                                     "--setup-dir", setup, "--jobs", str(args.jobs), "--api", args.api,
                                     *options], cwd=root, stdout=stream, stderr=subprocess.STDOUT)
        text = log.read_text(errors="replace")
        if bool(result.returncode) != bool(failure) or (failure and failure not in text):
            raise RuntimeError(f"{name} exited {result.returncode}: {text[-1200:]}")
        for path, digest in expected.items():
            if fingerprint(path) != digest:
                raise RuntimeError(f"{name} changed {path}")
        print(f"{name}: {time.monotonic() - start:.1f}s; card, bindings and mod intact", flush=True)
        return text

    invoke(installed, "cold", "--prepare")
    receipts = list(setup.glob("*/ready.json"))
    if len(receipts) != 1 or not valid(receipts[0].parent):
        raise RuntimeError("Expected one verified installation")
    receipt = receipts[0]
    slot = receipt.parent
    before = receipt.stat().st_mtime_ns
    for exe, name, options in [(portable, "warm", ("--prepare",)),
                               (installed, "direct", ("--direct", "--frames", "600", "--controls",
                                                      "racing-triggers", "--size", "1280x720"))]:
        if "Reusing verified EE build" not in invoke(exe, name, *options) or receipt.stat().st_mtime_ns != before:
            raise RuntimeError(f"{name} did not reuse the prepared installation")
    # Simulate three independent losses together. The case is confined to
    # the freshly created QA folder; never accept an existing profile here.
    libs = sorted(p for p in (slot / "vu").glob(f"*{LIB}") if "vu/" + p.name in json.loads(receipt.read_text()))
    libs[0].rename(root / "removed-vu")
    unit = next((slot / "game/generated").glob("unit_*.cpp"))
    with unit.open("r+b") as f:
        f.write(b"bad")
    (slot / "build" / RUNNER).rename(root / "removed-runner")
    invoke(portable, "refuse", "--direct", "--frames", "60", failure="run --prepare to repair")
    if receipt.exists():
        raise RuntimeError("A failed direct launch retained a ready marker")
    invoke(portable, "repair", "--prepare")
    if not valid(slot):
        raise RuntimeError("Repair did not restore the manifest")
    invoke(portable, "relaunch", "--direct", "--frames", "600", "--controls", "classic")
    for log in sorted((data / "logs").glob("*.log")):
        lines = log.read_text(errors="replace")
        if "[mc] card in slot 1" not in lines or "0 page writes, 0 block erases" not in lines:
            raise RuntimeError(f"Expected read-only card use: {log}")


if __name__ == "__main__":
    main()
