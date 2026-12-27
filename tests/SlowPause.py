"""Compare interruption costs after three seconds of stable slow production."""
from collections import Counter
from pathlib import Path
import subprocess
import sys
import tempfile

from LoadChange import adjust, trial


def simulate(host, policy, limit):
    pair = [(host / ("stretch."+suffix)).read_text() for suffix in ("hpp", "cpp")]
    if policy != "stock":
        pair = trial(*pair, startup=True)
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        (work / "stretch.hpp").write_text(pair[0])
        (work / "stretch.cpp").write_text(adjust(pair[1], policy))
        exe = work / "pause"
        subprocess.run(["clang++", "-std=c++20", "-O3", "-DNDEBUG", "-ffp-contract=off",
                        f"-DTEST_LIMIT={limit}", "-I", work, work/"stretch.cpp",
                        Path(__file__).with_suffix(".cpp"), "-o", exe], check=True)
        result = subprocess.check_output([exe], text=True, timeout=180)
    data = {}
    for line in result.splitlines():
        fields = line.split()
        key = tuple(map(int,fields[:6]))
        assert len(fields) == 15 and key not in data
        data[key] = tuple(map(float,fields[6:]))
    assert len(data) == 640
    print(policy, "minimum initial queue",min(v[0] for v in data.values()),
          "dry/silent before, during, end",*(int(sum(v[i] for v in data.values())) for i in range(1,7)),
          "slow endings",sum(v[7] != 1 for v in data.values()),"peak end",max(v[8] for v in data.values()))
    return data


def compare(name, a, b):
    assert a.keys() == b.keys()
    worse = []
    for k in a:
        old, new = a[k], b[k]
        if (any(new[i] > old[i] for i in range(1,7)) or new[7] < old[7] or
                new[8] > max(120,old[8])):
            worse.append(k)
    print(name, "worse",len(worse),"by device/pause",Counter(k[3:5] for k in worse))
    for k in worse[:3]:
        print("case",k,a[k],b[k])
    return worse


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host = Path(sys.argv[1])
    stock, history, recent = [simulate(host, policy, limit) for policy,limit in
                              (("stock",5),("history",6),("recent",6))]
    compare("history vs stock",stock,history)
    compare("recent vs history",history,recent)
    assert not compare("recent vs stock",stock,recent), "Added losses after slow frames"
