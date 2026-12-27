"""Compare saved headroom before a second pause at six recovery points."""
from collections import Counter
from pathlib import Path
import subprocess
import sys
import tempfile

import CheckFresh
import CheckReserve


def simulate(pair, limit):
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        for ext, text in zip(("hpp","cpp"), pair):
            (work/("stretch."+ext)).write_text(text)
        exe = work/"check"
        subprocess.run(["clang++","-ffp-contract=off","-std=c++20","-O3","-DNDEBUG",
                        f"-DTEST_LIMIT={limit}","-I",work,work/"stretch.cpp",
                        Path(__file__).with_suffix(".cpp"),"-o",exe],check=True)
        data = {}
        for line in subprocess.check_output([exe],text=True,timeout=240).splitlines():
            row = line.split()
            key = tuple(map(int,row[:6]))
            assert len(row) == 13 and key not in data
            data[key] = (*map(int,row[6:9]),*map(float,row[9:]))
            dry, silence, stopped = data[key][:3]
            assert (dry > 0) == (silence > 0) and silence >= stopped
            if not key[4]:
                assert not silence
        assert len(data) == 3456
        return data


def compare(name, a, b):
    assert a.keys() == b.keys()
    lost = [k for k,v in b.items() if v[0] > a[k][0] or v[1] > a[k][1]]
    slower = [k for k,v in b.items() if v[6] < .999 and v[6] < a[k][6]]
    print(name,"more loss",len(lost),"slower",len(slower))
    for keys in (lost,slower):
        print("By fields and pause", Counter(k[3:5] for k in keys))
        for k in keys[:3]:
            print(k,a[k],b[k])
    return lost,slower


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host = Path(sys.argv[1])
    files = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    stock = simulate(files,5)
    paired = simulate(CheckReserve.candidate(*files,True),7)
    fresh = simulate(CheckFresh.candidate(*files,True),7)
    for label,table in (("stock",stock),("paired",paired),("fresh",fresh)):
        print(label,"dry",sum(v[0] for v in table.values()),"missing",sum(v[1] for v in table.values()),
              "by pause",Counter(k[4] for k,v in table.items() if v[0]))
    compare("paired vs stock",stock,paired)
    lost,slower = compare("fresh vs stock",stock,fresh)
    extra,_ = compare("fresh vs paired",paired,fresh)
    assert not lost and not slower and not extra
