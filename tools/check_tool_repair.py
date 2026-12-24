"""Offline Windows bootstrap regression using a local disc and pinned ZIPs."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from check_tool_pins import verify


def check(exe, disc, folders, work):
    archives = verify(exe, folders)
    with tempfile.TemporaryDirectory(dir=work, prefix="repair-") as tmp:
        root = Path(tmp).resolve()
        data = root / "player [QA]"
        tools = data / "cache/portable"
        manual = data / "cache/downloads"
        manual.mkdir(parents=True)
        for path in archives:
            shutil.copyfile(path, manual / path.name)
        card = data / "TouristTrophy.ps2"
        card.write_bytes(b"test save")

        def run(mode, bad=None, downloads=0):
            start = time.monotonic()
            p = subprocess.run([exe, "--disc", disc, "--data-dir", data, mode, "--jobs", "0"],
                               env=dict(os.environ, TEMP=str(root), TMP=str(root)),
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
            # Stop at the first Python argument check, before any game build.
            reached = b"Expected positive jobs" in p.stdout
            if bad:
                ok = (p.returncode == 1 and not reached and
                      ("damaged " + bad).encode() in p.stdout and b"--prepare" in p.stdout)
            else:
                ok = (p.returncode == 2 and reached and p.stdout.count(b"checksum ok") == downloads)
            if not ok or card.read_bytes() != b"test save":
                raise RuntimeError(f"{mode} / {bad} / {p.returncode} {p.stdout!r}")
            print(mode, bad or "verified", downloads, round(time.monotonic() - start, 2), flush=True)

        run("--prepare", downloads=4)
        run("--direct")
        # Leave all original .installed markers intact.
        for name, file in [("python", "python.exe"), ("ninja", "ninja.exe"),
                           ("cmake", "bin/cmake.exe"), ("llvm-mingw", "bin/clang++.exe")]:
            path = tools / name / file
            with path.open("r+b") as f:
                first = f.read(1)
                f.seek(0)
                f.write(bytes([first[0] ^ 1]))
            run("--direct", name)
            with path.open("r+b") as f:
                f.write(first)
        (tools / "python/python313.zip").unlink()
        (tools / "ninja/extra.dll").write_bytes(b"unexpected")
        run("--direct", "ninja")
        run("--prepare", downloads=2)
        run("--prepare")
        run("--direct")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("launcher", type=Path)
    parser.add_argument("disc", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("folders", type=Path, nargs="+")
    args = parser.parse_args()
    check(args.launcher.resolve(), args.disc.resolve(), args.folders, args.work.resolve())
