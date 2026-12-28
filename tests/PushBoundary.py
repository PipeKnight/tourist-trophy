"""Compare device callbacks before, within and after a producer write."""
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

import CheckRefill
import CheckUnity
from PalTiming import replace
import SupplyMatrix


def simulate(label, pair, limit):
    header, cpp = pair
    hook = "    head_.store(head + n, std::memory_order_release);"
    cpp = "void before_publish();\n"+replace(cpp,hook,"    ::before_publish();\n"+hook)
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        (work/"stretch.hpp").write_text(header)
        (work/"stretch.cpp").write_text(cpp)
        exe = work/("probe.exe" if sys.platform=="win32" else "probe")
        subprocess.run(["clang++","-ffp-contract=off","-std=c++20","-O3","-DNDEBUG",
                        f"-DTEST_LIMIT={limit}","-I",work,work/"stretch.cpp",
                        Path(__file__).with_suffix(".cpp"),"-o",exe],check=True)
        rows = subprocess.check_output([exe],text=True,timeout=180).splitlines()
    tables = [{},{},{}]
    for row in rows:
        items = row.split()
        key = tuple(map(int,items[:7]))
        table = tables[int(items[7])]
        assert len(items)==15 and key not in table
        table[key] = tuple(map(float,items[8:]))
    before, mid, after = tables
    assert len(before)==1296 and before.keys()==mid.keys()==after.keys()
    assert all(v[0]==before[k][0] and abs(after[k][0]-v[0]-32)<1e-5 for k,v in mid.items())
    assert any(v[1]!=before[k][1] for k,v in after.items())
    changed = [k for k,v in mid.items() if v!=before[k]]
    losses = [k for k in changed if mid[k][4]>before[k][4]]
    pcm = [k for k in changed if mid[k][5]>=0 and before[k][5]<0]
    print(label, len(before), "equal-depth callback pairs; different",len(changed),
          "more silence",len(losses),"lost exact PCM",len(pcm))
    for keys in (changed,losses,pcm):
        if keys:
            k = keys[0]
            print(k,"before",before[k],"during",mid[k],"after",after[k])
    return tables


def check(host):
    stock = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    with patch.object(CheckRefill,"recovered",CheckUnity.recovered):
        unity = CheckUnity.candidate(*stock, True)
    supply = SupplyMatrix.pinned(*stock, True)
    for label,pair,limit in (("stock",stock,5),("unity",unity,7),("supply",supply,7)):
        before,mid,after = simulate(label,pair,limit)
        assert before!=mid
        h,cpp = pair
        store = "    last_push_.store(now, std::memory_order_relaxed);"
        cpp = replace(cpp,store,"")
        cpp = replace(cpp,"    pushed_ += took;",
                      "    if (took) last_push_.store(now, std::memory_order_release);\n    pushed_ += took;")
        start,inside,end = simulate(label+" after push",(h,cpp),limit)
        assert start==inside==before and end==after


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    check(Path(sys.argv[1]))
