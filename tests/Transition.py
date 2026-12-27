"""Reconstruct selected WSOLA windows and PCM from deterministic input."""
from pathlib import Path
import subprocess
import sys
import tempfile

from PalTiming import replace, trial


if __name__ == "__main__":
    host = Path(sys.argv[1])
    h, cpp = trial((host/"stretch.hpp").read_text(), (host/"stretch.cpp").read_text(), startup=True)
    h = replace(h, "    bool preview = false;", """    bool preview = false;
    bool copying() const { return preview; }
    std::int64_t search_cursor() const { return cont_; }""")
    h = replace(h, "    PipeStats stats() const;", """    PipeStats stats() const;
    const Stretcher& reader() const { return stretcher_; }""")
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        (work/"stretch.hpp").write_text(h)
        (work/"stretch.cpp").write_text(cpp)
        exe = work / ("transition.exe" if sys.platform == "win32" else "transition")
        flags = ["-std=c++20", "-O3", "-DNDEBUG", "-ffp-contract=off"]
        if sys.platform.startswith("linux"):
            flags.extend(["-fsanitize=address,undefined", "-fno-sanitize-recover=all"])
        subprocess.run(["clang++", *flags, "-I", work, work/"stretch.cpp",
                        Path(__file__).with_suffix(".cpp"), "-o", exe], check=True)
        subprocess.run([exe], check=True, timeout=100)
