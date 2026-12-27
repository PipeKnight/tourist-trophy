"""Probe starvation after a 32-frame partial push at the reserve thresholds."""
from collections import Counter
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

import CheckHop
import CheckRefill
import CheckUnity


def simulate(label, pair, limit, *, complete=False, arriving=False, paced=None):
    assert sum(map(bool,(complete,arriving,paced))) <= 1
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        for ext, text in zip(("hpp","cpp"), pair, strict=True):
            (work/("stretch."+ext)).write_text(text)
        exe = work/("partial.exe" if sys.platform=="win32" else "partial")
        subprocess.run(["clang++","-ffp-contract=off","-std=c++20","-O3","-DNDEBUG",
                        *(["-DCOMPLETED_FIELD"] if complete else []),
                        *(["-DARRIVING_FIELD"] if arriving else []),
                        *([f"-DPACED_FIELD={paced[0]}",f"-DPACED_RECENT={paced[1]}"] if paced else []),
                        f"-DTEST_LIMIT={limit}","-I",work,work/"stretch.cpp",
                        Path(__file__).with_suffix(".cpp"),"-o",exe],check=True)
        data = {}
        for row in subprocess.check_output([exe],text=True,timeout=240).splitlines():
            values = row.split()
            key = tuple(map(int,values[:8]))
            assert len(values)==15 and key not in data
            data[key] = v = tuple(map(float,values[8:]))
            assert (v[3]>0) == (v[4]>0)
        assert len(data)==(5184 if paced else 6912 if arriving else 19440 if complete else 5832)
        if not (arriving or paced):
            assert all(k[4]==v[1] for k,v in data.items())
        print(label,"schedules",len(data),"starting queues",min(v[1] for v in data.values()),max(v[1] for v in data.values()),
              "dry",sum(int(v[3]) for v in data.values()),"missing",sum(int(v[4]) for v in data.values()),
              "exact",sum(v[5]<0 for v in data.values()))
        print("Dry by pause",Counter(k[-1] for k,v in data.items() if v[3]))
        return data


def compare(after, controls):
    failures = 0
    for label, before in controls.items():
        assert before.keys()==after.keys()
        for reason, check in (
                ("loss",lambda a,b: b[3]>a[3] or b[4]>a[4]),
                ("PCM",lambda a,b: b[5]>=0 and a[5]<0),
                ("tempo",lambda a,b: b[6]<min(.999,a[6]))):
            bad = [k for k,v in after.items() if check(before[k],v)]
            print("vs",label,reason,len(bad),"fields",Counter(k[2] for k in bad),
                  "target",Counter(k[4] for k in bad),"pause",Counter(k[-1] for k in bad))
            print("By request tick",Counter(k[5] for k in bad))
            print("By batch",Counter(k[6] for k in bad))
            for k in bad[:3]:
                print(k,before[k],after[k])
            failures += len(bad)
    return failures


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host = Path(sys.argv[1])
    stock = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    with patch.object(CheckRefill,"recovered",CheckUnity.recovered):
        unity = CheckUnity.candidate(*stock, True)
    hop = CheckHop.candidate(*stock, True)
    controls = {"stock":simulate("stock",stock,5),"unity":simulate("unity",unity,7)}
    assert not compare(simulate("hop",hop,7), controls)
