"""Reproduce the inclusive one-tick cut-off at multiple clock origins."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile

from PalTiming import replace
import PartialMatrix
import SupplyState


def candidate(h, cpp, startup=False):
    h, cpp = PartialMatrix.pinned(h,cpp,startup)
    cpp = replace(cpp,"pushed_ - back(6).pushed + 1 >= (now - back(6).wall) * kRate;",
                  "now <= back(6).wall + (pushed_ - back(6).pushed + 1) / double(kRate);")
    print("Deadline digest",sha256((h+"\0"+cpp).encode()).hexdigest())
    return h,cpp


def run(host, factory):
    pair = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    h, cpp = factory(*pair,startup=True)
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        (work/"stretch.hpp").write_text(SupplyState.accessors(h))
        (work/"stretch.cpp").write_text(cpp)
        exe = work/("clock.exe" if sys.platform=="win32" else "clock")
        subprocess.run(["clang++","-ffp-contract=off","-std=c++20","-O3","-DNDEBUG","-I",work,
                        work/"stretch.cpp",Path(__file__).with_suffix(".cpp"),"-o",exe],check=True)
        rows = subprocess.check_output([exe],text=True,timeout=60).splitlines()
    table = {}
    for row in rows:
        period,exp,delta,ok = map(int,row.split())
        assert ok in (0,1)
        table[period,exp,delta] = ok
    expected = {(p,e,d):int(d<=1) for p in (800,960) for e in range(-1,22) for d in (-1,0,1,2)}
    assert len(rows)==len(table)==184 and table.keys()==expected.keys()
    wrong = {k for k in expected if table[k]!=expected[k]}
    print(factory.__module__,len(table),"clock cases; wrong",len(wrong),sorted(wrong))
    return wrong


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host = Path(sys.argv[1])
    before = run(host,PartialMatrix.pinned)
    assert (800,2,1) in before and (960,4,1) in before and all(k[2]==1 for k in before)
    assert not run(host,candidate)
    SupplyState.check(host,candidate,partial_reserve=True)
