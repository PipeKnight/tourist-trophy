"""Verify the paired pause with synthetic data on both disposable mixers."""
from pathlib import Path
import subprocess
import sys
import tempfile

from PalTiming import trial


def verify(host, candidate):
    header = (host / "stretch.hpp").read_text()
    source = (host / "stretch.cpp").read_text()
    if candidate:
        header, source = trial(header, source, startup=True)
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        (folder / "stretch.hpp").write_text(header)
        (folder / "stretch.cpp").write_text(source)
        exe = folder / ("pair.exe" if sys.platform == "win32" else "pair")
        subprocess.run(["clang++", "-std=c++20", "-O3", "-ffp-contract=off", "-DNDEBUG",
                        "-I", folder, folder / "stretch.cpp", Path(__file__).with_suffix(".cpp"),
                        "-o", exe], check=True)
        out = subprocess.run([exe], text=True, stdout=subprocess.PIPE, timeout=60)
        if out.returncode:
            print(out.stdout.splitlines()[-6:])
            out.check_returncode()
    lines = out.stdout.splitlines()
    assert len(lines) == 71 and len({tuple(row.split()[1:5]) for row in lines[:-1]}) == 70
    print(*lines[:5], lines[-1], sep="\n")
    return lines


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    host = Path(sys.argv[1])
    assert verify(host, False) == verify(host, True)
    print("Both paired-pause tables agree.")
