"""Use the published QA mixer without any change to the low-level stretcher."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile

from PalTiming import replace
from PushBoundary import paired
from ThreadBoundary import hashes


def report(h, cpp):
    h = replace(h, "double queued_ms() const { return (static_cast<double>(stretcher_.head()) - position_.load(std::memory_order_relaxed)) / (kRate / 1000.0); }",
                """double queued_ms() const {
        const double depth = static_cast<double>(stretcher_.head()) - position_.load(std::memory_order_relaxed);
        return depth > 0.0 ? depth / (kRate / 1000.0) : 0.0;
    }""")
    for old,new in (("    const double before = stretcher_.position();\n",""),
                    ("stats_.discarded += stretcher_.position() - before;",
                     "stats_.discarded = stretcher_.position() - stats_.consumed;")):
        assert cpp.count(old)==2
        cpp = cpp.replace(old,new)
    cpp = replace(cpp,"stats_.consumed = stretcher_.position() - stats_.discarded;",
                  "stats_.consumed = std::min(stretcher_.position(), double(stretcher_.head())) - stats_.discarded;")
    return h,cpp


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host = Path(sys.argv[1])
    pair = paired(*[(host/("stretch."+s)).read_text() for s in ("hpp","cpp")])
    assert sha256("\0".join(pair).encode()).hexdigest()==hashes["stock"]
    trial = report(*pair)
    digest = sha256("\0".join(trial).encode()).hexdigest()
    print("Device report",digest)
    assert digest=="e05cb046ef4593143da69ef75c4f09dfd4cba357cc7beaf85f62c61a686ee00e"
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        for s,source,test in zip(("hpp","cpp"),pair,trial,strict=True):
            (work/("baseline."+s)).write_text(source.replace("ps2sound","baseline").replace(
                '"stretch.hpp"','"baseline.hpp"'))
            (work/("stretch."+s)).write_text(test)
        exe = work/"depth"
        subprocess.run(["clang++","-ffp-contract=off","-std=c++20","-O2","-DNDEBUG","-pthread",
                        "-fsanitize=address,undefined","-fno-sanitize-recover=all","-I",work,
                        work/"baseline.cpp",work/"stretch.cpp",Path(__file__).with_suffix(".cpp"),
                        "-o",exe],check=True)
        subprocess.run([exe],check=True,timeout=150)
