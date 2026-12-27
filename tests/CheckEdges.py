"""Move a device request by one tick or an input batch by 32 stereo frames."""
from collections import Counter
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

import CheckHop
import CheckRefill
import CheckSeven
import CheckUnity


def simulate(work, label, pair):
    header, cpp = pair
    (work/"stretch.hpp").write_text(("" if label=="stock" else "#define QA_PAIRED_PLAYBACK\n")+header)
    (work/"stretch.cpp").write_text(cpp)
    exe = work/("edges.exe" if sys.platform=="win32" else "edges")
    subprocess.run(["clang++", "-std=c++20", "-O3", "-DNDEBUG", "-ffp-contract=off", "-I", work,
                    work/"stretch.cpp", Path(__file__).with_suffix(".cpp"), "-o", exe], check=True)
    rows = subprocess.check_output([exe], text=True, timeout=240).splitlines()
    table = {}
    for row in rows:
        *params, first, end, queue, later, speed, depth = row.split()
        key = tuple(map(int, params))
        assert len(key)==7 and key not in table
        table[key] = int(first), float(end), float(queue), int(later), float(speed), float(depth)
    assert len(table) == 2*2*3*9*4*3*6
    print(label, len(table), "exact at end and after eight more requests",
          *(sum(v[i]<0 for v in table.values()) for i in (0,3)), "peak queue ms",
          max(max(v[2],v[5]) for v in table.values()))
    return table


def main(host):
    stock = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    with patch.object(CheckRefill, "recovered", CheckUnity.recovered):
        unity = CheckUnity.candidate(*stock, startup=True)
    hop = CheckHop.candidate(*stock, startup=True)
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        CheckSeven.stage(Path(__file__).parent, work, "PalTiming")
        before = {k:simulate(work,k,v) for k,v in (("stock",stock), ("unity",unity))}
        after = simulate(work,"hop",hop)
    errors = 0
    for label, table in before.items():
        assert table.keys() == after.keys()
        for i in (0,3):
            lost = [k for k,v in after.items() if v[i]>=0 and table[k][i]<0]
            slower = [k for k,v in after.items() if v[i+1]<min(.999,table[k][i+1])]
            print("hop vs",label,"extra requests",8 if i else 0,"changed",len(lost),"slower",len(slower))
            for keys in (lost,slower):
                print("By gap and depth",Counter(k[2:4] for k in keys))
                for k in keys[:4]:
                    print("difference",k,table[k],after[k])
            errors += len(lost)+len(slower)
    assert not errors, errors


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    main(Path(sys.argv[1]))
