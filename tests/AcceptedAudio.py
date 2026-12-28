"""Probe only the queue and timestamp actually chosen by render()."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile

from PalTiming import replace
import PushBoundary
import SupplyClock
import ThreadBoundary


def test(work, label, base, expected):
    h, cpp = PushBoundary.paired(*base)
    digest = sha256((h+"\0"+cpp).encode()).hexdigest()
    print(label, "paired digest",digest)
    if expected:
        assert digest == expected
    h = replace(h,"    PipeStats stats() const;","""    PipeStats stats() const;
    std::uint64_t observed_ = 0;
    std::uint64_t observed() const { return observed_; }
    double stamp() const { return request_stamp_; }""")
    cpp = replace(cpp,"    } while (request_head != stretcher_.head());",
                  "    } while (request_head != stretcher_.head());\n    observed_ = request_head;")
    (work/"stretch.hpp").write_text(h)
    (work/"stretch.cpp").write_text(cpp)
    exe = work/("probe.exe" if sys.platform=="win32" else "probe")
    flags = ["-fsanitize=address,undefined","-fno-sanitize-recover=all"] if sys.platform=="linux" else []
    subprocess.run(["clang++","-ffp-contract=off","-std=c++20","-O2","-DNDEBUG","-pthread",*flags,
                    "-I",work,work/"stretch.cpp",Path(__file__).with_suffix(".cpp"),"-o",exe],check=True)
    subprocess.run([exe],check=True,timeout=90)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host = Path(sys.argv[1])
    stock = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    deadline = SupplyClock.candidate(*stock,True)
    assert sha256("\0".join(deadline).encode()).hexdigest()==(
        "3bf21d29d99265398b12657ef3dd8d4aa1e7d53b8125fb8478f69f8d16b2868d")
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        test(work,"stock",stock,ThreadBoundary.hashes["stock"])
        test(work,"deadline",deadline,None)
