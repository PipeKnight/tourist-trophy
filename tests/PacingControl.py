"""Replay the clock thresholds and concurrent requests with the exact 80th patch."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile

import AcceptedAudio
from AccountingProgress import progress
from DeviceDepth import at_step, paired
import PublicationControl
import ThreadBoundary
from WindowFeedback import decisions


commit = "55c9f296016e9aa469567ad216823b7995f6500a"
mixer = "80a4f80ed03c100d2042bfa19ed36c9323e74205f1db06891f143c2a5db2338b"
window = "0df1fa26b37f657741c8d000943034eacfda063cd92949bfd8c793fc9bf3de59"


def check(host):
    original = [(host/f"stretch.{s}").read_text() for s in ("hpp","cpp")]
    old = at_step(*paired(*original))
    control = progress(*old)
    assert sha256("\0".join(control).encode()).hexdigest()=="e5e8589b40a8f8294b131a08c73de0f060839151fda4b69c164b0efd29561a62"
    patch = subprocess.check_output(["git","show",commit+":patches/audio-pacing.patch"])
    assert sha256(patch).hexdigest()=="7a04fc46346ca4391ca72ac8fc540a5bb17a76e374c71096d9f2a115127d3192"
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)/"host"
        work.mkdir()
        paths = [work/f for f in ("stretch.hpp","stretch.cpp","window.cpp")]
        before = (*control,(host/"window.cpp").read_text())

        def apply(pair):
            sources = (*pair,before[2])
            for path,text in zip(paths,sources,strict=True):
                path.write_bytes(text.encode())
            git = ["git","-c","core.autocrlf=false","apply","--no-index"]
            subprocess.run(git,input=patch,cwd=work.parent,check=True)
            result = tuple(p.read_bytes().decode() for p in paths)
            assert sha256(result[2].encode()).hexdigest()==window
            assert decisions(work,True)==decisions(host)
            subprocess.run([*git,"--reverse"],input=patch,cwd=work.parent,check=True)
            assert tuple(p.read_bytes().decode() for p in paths)==sources
            return result[:2]

        trial = apply(control)
        assert sha256("\0".join(trial).encode()).hexdigest()==mixer
        unpaired = apply(progress(*at_step(*original)))
        assert paired(*unpaired)==trial
        print("Exact pacing patch and reversal",mixer,window)
        for label,pair in (("baseline",old),("stretch",trial)):
            for ext,text in zip(("hpp","cpp"),pair,strict=True):
                if label=="baseline":
                    text=text.replace("ps2sound","baseline").replace('"stretch.hpp"','"baseline.hpp"')
                (work/f"{label}.{ext}").write_bytes(text.encode())
        (work/"decisions.hpp").write_text(decisions(host))
        flags = ["-fsanitize=address,undefined","-fno-sanitize-recover=all"] if sys.platform=="linux" else []
        exe = work/("feedback.exe" if sys.platform=="win32" else "feedback")
        for test in ("WindowFeedback","DeviceDepth"):
            if test=="DeviceDepth":
                for ext,text in zip(("hpp","cpp"),paired(*original),strict=True):
                    (work/f"baseline.{ext}").write_bytes(
                        text.replace("ps2sound","baseline").replace('"stretch.hpp"','"baseline.hpp"').encode())
            subprocess.run(["clang++","-ffp-contract=off","-std=c++20","-O2","-DNDEBUG","-pthread",
                            *flags,"-DPRESERVE_PACING","-DCUMULATIVE_USAGE","-I",work,work/"baseline.cpp",
                            work/"stretch.cpp",Path(__file__).with_name(test+".cpp"),"-o",exe],check=True)
            subprocess.run([exe],check=True,timeout=240)
        AcceptedAudio.test(work,"pacing",unpaired,mixer)
        ThreadBoundary.hashes["pacing"] = mixer
        ThreadBoundary.stage(work)
        ThreadBoundary.build(work,"pacing",unpaired,5)
        PublicationControl.playback(control,trial)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    check(Path(sys.argv[1]))
