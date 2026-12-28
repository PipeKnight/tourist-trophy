"""Isolate the timestamp change from the experimental tempo policy."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile

import AcceptedAudio
import AudioLimits
from PalTiming import replace
import PushBoundary
import ThreadBoundary


def check(host):
    pair = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    h,cpp = PushBoundary.paired(*pair)
    assert sha256((h+"\0"+cpp).encode()).hexdigest()==ThreadBoundary.hashes["stock"]
    before, mid, _ = PushBoundary.simulate("stock original",pair,5)
    assert sum(v!=before[k] for k,v in mid.items())==928
    assert sum(v[4]>before[k][4] for k,v in mid.items())==276
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        AcceptedAudio.test(work,"stock",pair,ThreadBoundary.hashes["stock"])
    playback(pair,(h,cpp))


def playback(pair,revised):
    tests = Path(__file__).resolve().parent
    h,cpp = revised
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        control = work/"before"
        control.mkdir()
        (control/"stretch.hpp").write_text(pair[0])
        (control/"stretch.cpp").write_text(pair[1])
        (work/"stretch.hpp").write_text(h)
        (work/"stretch.cpp").write_text(cpp)
        assert AudioLimits.build(control,False)==AudioLimits.build(work,False)
        print("All 340 original and revised ring-wrap results matched.")
        (work/"baseline.hpp").write_text(pair[0].replace("ps2sound","baseline"))
        (work/"baseline.cpp").write_text(pair[1].replace("ps2sound","baseline").replace(
            '"stretch.hpp"','"baseline.hpp"'))
        (work/"compare.hpp").write_bytes((tests/"PublicationControl.hpp").read_bytes())
        text = replace((tests/"PalTiming.cpp").read_text(),'#include "stretch.hpp"','#include "compare.hpp"')
        (work/"PalTiming.cpp").write_text(replace(text,"ps2sound::SoundPipe pipe;","ComparePipe pipe;"))
        (work/"PalRefill.cpp").write_bytes((tests/"PalRefill.cpp").read_bytes())
        (work/"FirstRefill.cpp").write_bytes(subprocess.check_output(
            ["git","show","9be057c81d69ca3ae5e189cd22696053e4ba5e97:tests/PalRefill.cpp"]))
        exe = work/("control.exe" if sys.platform=="win32" else "control")
        for warm in (32,64):
            for case,count in (("PalTiming",None),("PalRefill",2160),("FirstRefill",1800)):
                subprocess.run(["clang++","-std=c++20","-O3","-DNDEBUG","-ffp-contract=off",
                                f"-DPRIME_BLOCKS={warm}",work/"baseline.cpp",work/"stretch.cpp",
                                work/(case+".cpp"),"-o",exe],check=True)
                lines = subprocess.check_output([exe],text=True,timeout=150).splitlines()
                if count:
                    assert len(lines)==count and len({tuple(row.split()[:6]) for row in lines})==count
                else:
                    assert sum(row.startswith("anti=") for row in lines)==2
                print("Verified 5x output and stats",warm,case,count or "movie, pause, 30 rewinds")


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    check(Path(sys.argv[1]))
