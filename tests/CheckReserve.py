"""Use the paired-field mixer at adjacent limits without changing the controls."""
import hashlib
from pathlib import Path
import runpy
import shutil
import sys
import tempfile

import CheckPairs
import LoadChange
import UnevenLoad
from PalTiming import replace


def candidate(h, cpp, startup=False):
    assert startup
    h, cpp = LoadChange.trial(h, cpp, startup=True)
    cpp = CheckPairs.adjust(cpp, "restart")
    digest = hashlib.sha256((h+"\0"+cpp).encode()).hexdigest()
    assert digest == "a72fc7e2756e46257fed914f4a54cc27f75c58143c427f895ec6cc49305b0f37"
    print("Pairs source", digest)
    return h, cpp


def clocks(host):
    tests = Path(__file__).parent
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        shutil.copyfile(tests/"PalTiming.cpp",work/"PalTiming.cpp")
        # Preserve the original test and all 1,152 independent trajectories.
        for suffix, old, new in (("cpp","{500,600,800}","{675,700,725}"),
                                 ("py","\n            for limit in (500, 600, 800):",
                                  "\n            for limit in (675, 700, 725):")):
            path = tests/("RecoveryClock."+suffix)
            (work/path.name).write_text(replace(path.read_text(),old,new))
        simulate = runpy.run_path(str(work/"RecoveryClock.py"))["simulate"]
        simulate.__globals__["trial"] = candidate
        data = simulate(host, "trial")
    for limit in (675,700,725):
        group = [v for k,v in data.items() if k[5] == limit]
        assert len(group) == 384
        bad = [v for v in group if v[0] or v[1] or v[3]]
        print("Limit",limit,"clean",384-len(bad),"worst drift",max(v[2] for v in group))
    assert all(not (v[0] or v[1] or v[3]) for k,v in data.items() if k[5] == 700)


def uneven(host):
    # Report changes from the stock mixer with the same input timings.
    h, cpp = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    candidate(h, cpp, True)
    a = UnevenLoad.simulate(host, "stock", 5)
    b = UnevenLoad.simulate(host, "pairs", 7)
    assert a.keys() == b.keys()
    worse = sum(len(LoadChange.compare(str(key), a[key], b[key])) for key in a)
    missing = sum(v[3] for group in b.values() for v in group.values())
    print("Uneven load: worse schedules",worse,"of 4608, missing frames",missing)
    assert not worse and not missing


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    {"clocks":clocks, "uneven":uneven}[sys.argv[2]](Path(sys.argv[1]))
