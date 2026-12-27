"""Compare the two reserve hypotheses against the untouched mixer."""
from collections import Counter
from pathlib import Path
import subprocess
import sys
import tempfile

from Feedback import original, trial


def simulate(host, version):
    pair = [(host / ("stretch."+suffix)).read_text() for suffix in ("hpp","cpp")]
    if version:
        pair = version(*pair, startup=True)
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        (work/"stretch.hpp").write_text(pair[0])
        (work/"stretch.cpp").write_text(pair[1])
        exe = work/"boundary"
        subprocess.run(["clang++", "-std=c++20", "-O3", "-DNDEBUG", "-ffp-contract=off",
                        "-I", work, work/"stretch.cpp", Path(__file__).with_suffix(".cpp"),
                        "-o", exe], check=True)
        lines = subprocess.check_output([exe], text=True, timeout=100).splitlines()
    table = {}
    for row in lines:
        *keys,dry,silence,tempo,mismatch = row.split()
        key = tuple(map(int,keys))
        assert len(key) == 8 and key not in table
        assert key[7] == max(range(key[2],49*48,key[6]))
        table[key] = int(dry),int(silence),float(tempo),int(mismatch)
    assert len(table) == 2816
    print(len(table),"first-refill cases; dry, silence, whole PCM matches:",
          sum(v[0] for v in table.values()),sum(v[1] for v in table.values()),
          sum(v[3] < 0 for v in table.values()))
    return table


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host = Path(sys.argv[1])
    stock = simulate(host,None)
    for label,version in (("recovered physical queue",trial),):
        new = simulate(host,version)
        assert new.keys() == stock.keys()
        failures = [(k,stock[k],v) for k,v in new.items() if v[0] > stock[k][0] or v[1] > stock[k][1]
                    or (v[2] < .999 and v[2] < stock[k][2])]
        print(label,"regressions:",len(failures),failures[:4])
        for at in sorted({k[-1] for k,_,_ in failures}):
            print("last request",at,"failures",sum(k[-1] == at for k,_,_ in failures))
        print("Cases by depth, partial, recovery, spacing, final tempo and exact samples:",
              Counter((k[3:7],round(v[2],4),v[3]<0) for k,_,v in failures))
        if version is trial:
            assert not failures
