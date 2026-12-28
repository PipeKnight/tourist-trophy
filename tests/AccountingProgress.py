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


def check_depth(work, baseline, pair, trial):
    """Run the exact packaged sources against the previous test and every refill."""
    commit = "3851fd533b3775fcbad083d37fde821f7264b434"
    previous = "9a3fffbbd1013ace149d1a70e279e73d439d9ac2"
    def read(rev, name):
        return subprocess.check_output(["git","show",rev+":"+name])
    assert read(commit,"patches/order.txt")==read(previous,"patches/order.txt")+b"audio-progress.patch\n"
    patch = read(commit,"patches/audio-progress.patch")
    assert sha256(patch).hexdigest()=="5cb26ad1918f388561613cbf0550607274b9aba5145c79525832c8928fbb0bd7"
    host = work/"host"
    host.mkdir()
    files = [host/f"stretch.{s}" for s in ("hpp","cpp")]
    # Keep the original nominal queue and reset behavior for the negative controls.
    for path,text,old in zip(files,pair,baseline,strict=True):
        path.write_bytes(text.encode())
        (host/path.name.replace("stretch","baseline")).write_text(
            old.replace("ps2sound","baseline").replace('"stretch.hpp"','"baseline.hpp"'))
    exe = work/"check"
    resume = work/"Test-AudioResume.cpp"
    resume.write_bytes(read(commit,"tests/Test-AudioResume.cpp"))
    flags = ["clang++","-ffp-contract=off","-std=c++20","-O2","-DNDEBUG","-pthread",
             "-fsanitize=address,undefined","-fno-sanitize-recover=all","-I",host,files[1],"-o",exe]
    subprocess.run([*flags,resume],check=True)
    control = subprocess.run([exe],timeout=30)
    assert control.returncode==4
    print("Predecessor rejected: incorrect depth after refill")
    subprocess.run(["git","apply","--no-index"],cwd=work,input=patch,check=True)
    assert tuple(p.read_bytes().decode() for p in files)==trial
    subprocess.run([*flags,resume],check=True)
    subprocess.run([exe],check=True,timeout=30)
    subprocess.run([*flags,"-DCUMULATIVE_USAGE",host/"baseline.cpp",Path(__file__).with_name("DeviceDepth.cpp")],
                   check=True)
    subprocess.run([exe],check=True,timeout=180)
    subprocess.run(["git","apply","--reverse","--no-index"],cwd=work,input=patch,check=True)
    assert tuple(p.read_bytes().decode() for p in files)==pair
    print("Exact accounting progress patch and reversal",commit)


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
        if "--check-depth" in sys.argv[2:]:
            return check_depth(work, DeviceDepth.paired(*original), pair, trial)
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
