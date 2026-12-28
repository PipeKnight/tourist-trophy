"""Use the published QA mixer without any change to the low-level stretcher."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile

import AcceptedAudio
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


def accounting(h, cpp):
    h,cpp = report(h,cpp)
    cpp = replace(cpp,"    stats_.consumed = std::min(stretcher_.position(),",
                  "    if (made) stats_.consumed = std::min(stretcher_.position(),")
    # Remove the four leading spaces left by deleting a nested statement.
    cpp = replace(cpp,"            stretcher_.flush();","        stretcher_.flush();")
    return h,cpp


def at_step(h,cpp):
    h,cpp = accounting(h,cpp)
    h = replace(h, "    bool stretching() const { return stretching_; }",
                """    bool stretching() const { return stretching_; }
    double consumed_position() const { return stretching_ ? stepped_ : double(read_); }""")
    h = replace(h,"    double nom_ = 0.0;", """    double stepped_ = 0.0;        // input available to the last completed overlap
    double nom_ = 0.0;""")
    cpp = replace(cpp,"            nom_ = static_cast<double>(read_);",
                  "            stepped_ = nom_ = static_cast<double>(read_);")
    cpp = replace(cpp,"    nom_ += kHop * tempo;","""    nom_ += kHop * tempo;
    // Audio published after this search belongs to a later step.
    stepped_ = std::min(nom_, double(head));""")
    cpp = replace(cpp,"std::min(stretcher_.position(), double(stretcher_.head()))",
                  "stretcher_.consumed_position()")
    return h,cpp


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host = Path(sys.argv[1])
    original = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    pair = paired(*original)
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
        exe = work/("depth.exe" if sys.platform=="win32" else "depth")
        flags = ["-fsanitize=address,undefined","-fno-sanitize-recover=all"] if sys.platform=="linux" else []
        def build(*options):
            subprocess.run(["clang++","-ffp-contract=off","-std=c++20","-O2","-DNDEBUG","-pthread",
                            *flags,*options,"-I",work,work/"baseline.cpp",work/"stretch.cpp",
                            Path(__file__).with_suffix(".cpp"),"-o",exe],check=True)
        build("-DDEPTH_CONTROL")
        failed = subprocess.run([exe],stderr=subprocess.PIPE,text=True,timeout=30)
        print("Control",failed.returncode,failed.stderr)
        assert failed.returncode==42 and "silent refill charged" in failed.stderr
        control = accounting(*pair)
        assert sha256("\0".join(control).encode()).hexdigest()=="81a9e899c3b7477a12a79015f8a9778f9325f4d15a17b71a6924874a437a7725"
        for s,source in zip(("hpp","cpp"),control,strict=True):
            (work/("stretch."+s)).write_text(source)
        build("-DOVERLAY_CONTROL")
        failed = subprocess.run([exe],stderr=subprocess.PIPE,text=True,timeout=30)
        print("Overlay control",failed.returncode,failed.stderr)
        assert failed.returncode==43 and "overlay refill charged" in failed.stderr
        revised = at_step(*pair)
        assert revised==paired(*at_step(*original))
        digest = sha256("\0".join(revised).encode()).hexdigest()
        print("Final accounting",digest)
        for s,source in zip(("hpp","cpp"),revised,strict=True):
            (work/("stretch."+s)).write_text(source)
        build()
        subprocess.run([exe],check=True,timeout=180)
        AcceptedAudio.test(work,"accounting",at_step(*original),digest)
