"""Probe the unmodified supply decision with read-only test accessors."""
from pathlib import Path
import subprocess
import sys
import tempfile

import CheckSupply
from PalTiming import replace


def accessors(h):
    return replace(h, "    PipeStats stats() const;", """    PipeStats stats() const;
    const Stretcher& reader() const { return stretcher_; }
    std::uint64_t mark() const { return recent_head_.load(std::memory_order_acquire); }
    bool regular() const { return mark() && mark()==reader().head(); }""")


def check(host, candidate, *, partial_reserve=False):
    pair = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    h, cpp = candidate(*pair, startup=True)
    h = accessors(h)
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        (work/"stretch.hpp").write_text(h)
        (work/"stretch.cpp").write_text(cpp)
        exe = work/("state.exe" if sys.platform=="win32" else "state")
        flags = ["-std=c++20","-O3","-DNDEBUG","-ffp-contract=off"]
        if partial_reserve:
            flags.append("-DPARTIAL_RESERVE")
        if sys.platform.startswith("linux"):
            flags.extend(["-fsanitize=address,undefined","-fno-sanitize-recover=all"])
        subprocess.run(["clang++",*flags,"-I",work,work/"stretch.cpp",
                        Path(__file__).with_suffix(".cpp"),"-o",exe],check=True)
        subprocess.run([exe],check=True,timeout=60)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    check(Path(sys.argv[1]),CheckSupply.candidate)
