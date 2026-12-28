"""Compare cumulative usage with the nominal WSOLA cursor across callback sizes."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile

import DeviceDepth
import AcceptedAudio
import PublicationControl
import ThreadBoundary
from PalTiming import replace


def progress(h, cpp):
    # Keep the nominal cursor for drop control and pacing, even if the next
    # plain copy resumes earlier. Only report new input once it passes the
    # greatest position already charged to the output.
    h = replace(h, "    PipeStats stats_;", """    PipeStats stats_;
    std::atomic<double> accounted_{0.0};""")
    h = replace(h, "const double depth = static_cast<double>(stretcher_.head()) - position_.load",
                "const double depth = static_cast<double>(stretcher_.head()) - accounted_.load")
    h = replace(h, "bool full() const { return queued_ms() > pace_limit_ms_; }",
                """bool full() const {
        return (double(stretcher_.head()) - position_.load(std::memory_order_relaxed)) / (kRate / 1000.0) > pace_limit_ms_;
    }""")
    cpp = replace(cpp, "    if (made) stats_.consumed = stretcher_.consumed_position() - stats_.discarded;",
                  """    if (made) {
        const double next = std::max(accounted_.load(std::memory_order_relaxed), stretcher_.consumed_position());
        accounted_.store(next, std::memory_order_relaxed);
        stats_.consumed = std::max(stats_.consumed, next - stats_.discarded);
    }""")
    line = "stats_.discarded = stretcher_.position() - stats_.consumed;"
    assert cpp.count(line) == 2
    cpp = "".join(s.replace(line, "accounted_.store(stretcher_.position(), std::memory_order_relaxed);\n"
                           + s[:len(s)-len(s.lstrip())] + line) for s in cpp.splitlines(keepends=True))
    return h, cpp


def main(host, full):
    original = [(host/f"stretch.{s}").read_text() for s in ("hpp","cpp")]
    pair = DeviceDepth.at_step(*DeviceDepth.paired(*original))
    assert sha256("\0".join(pair).encode()).hexdigest()=="80245eadf918947337a304cd8fd73760b1634bf45881c8daf6c3625f99ddbfb0"
    trial = progress(*pair)
    digest = sha256("\0".join(trial).encode()).hexdigest()
    print("Cumulative usage",digest)
    assert digest=="e5e8589b40a8f8294b131a08c73de0f060839151fda4b69c164b0efd29561a62"
    unpaired = progress(*DeviceDepth.at_step(*original))
    assert DeviceDepth.paired(*unpaired)==trial
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        for label,(h,cpp) in (("baseline",pair),("stretch",trial)):
            h = replace(h,"    PipeStats stats() const;", """    PipeStats stats() const;
    bool searching() const { return stretcher_.stretching(); }
    double charge() const { return stretcher_.consumed_position(); }""")
            for ext, text in (("hpp",h),("cpp",cpp)):
                if label=="baseline":
                    text = text.replace("ps2sound","baseline").replace('"stretch.hpp"','"baseline.hpp"')
                (work/f"{label}.{ext}").write_text(text)
        exe = work/("check.exe" if sys.platform=="win32" else "check")
        flags = ["-fsanitize=address,undefined","-fno-sanitize-recover=all"] if sys.platform=="linux" else []
        subprocess.run(["clang++","-ffp-contract=off","-std=c++20","-O2","-DNDEBUG","-pthread",
                        *flags,"-I",work,
                        work/"baseline.cpp",work/"stretch.cpp",Path(__file__).with_suffix(".cpp"),
                        "-o",exe],check=True)
        subprocess.run([exe],check=True,timeout=90)
        if full:
            AcceptedAudio.test(work,"progress",unpaired,digest)
            ThreadBoundary.hashes["progress"] = digest
            ThreadBoundary.stage(work)
            ThreadBoundary.build(work,"progress",unpaired,5)
            PublicationControl.playback(pair,trial)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    main(Path(sys.argv[1]), "--full" in sys.argv[2:])
