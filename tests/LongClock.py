"""Full-length synthetic PAL drift and sample comparison."""
from pathlib import Path
import subprocess
import sys
import tempfile

from PalTiming import trial


def simulate(host, candidate):
    pair = [(host / ("stretch."+suffix)).read_text() for suffix in ("hpp", "cpp")]
    if candidate:
        pair = trial(*pair, startup=True)
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        (work/"stretch.hpp").write_text(pair[0])
        (work/"stretch.cpp").write_text(pair[1])
        exe = work/("clock.exe" if sys.platform == "win32" else "clock")
        subprocess.run(["clang++", "-std=c++20", "-O3", "-DNDEBUG", "-ffp-contract=off",
                        "-I", work, work/"stretch.cpp", Path(__file__).with_suffix(".cpp"),
                        "-o", exe], check=True)
        rows = subprocess.check_output([exe], text=True, timeout=180).splitlines()
    table = {}
    for row in rows:
        fields = row.split()
        key = tuple(map(int,fields[:5]))
        assert len(fields) == 14 and key not in table
        table[key] = (*map(int,fields[5:13]),float(fields[13]))
    assert len(table) == 288
    print("trial" if candidate else "stock", "46 s, 36 anchors per run")
    for delayed in (0,1):
        group = [v for k,v in table.items() if k[-1] == delayed]
        assert len(group) == 144
        print("delay", delayed, "dry/silence", sum(v[1] for v in group),sum(v[2] for v in group),
              "exact PCM",sum(v[3] < 0 for v in group), "lost/shifted anchors",
              sum(v[4] for v in group),sum(v[5] for v in group),
              "worst wall ms",max(v[6] for v in group)/48000,
              "worst drift ms",max(v[7] for v in group if not v[4])/48000,
              "above 20 ms",sum(v[7] > 960000 for v in group if not v[4]))
    return table


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host = Path(sys.argv[1])
    old, new = (simulate(host, candidate) for candidate in (False,True))
    assert old.keys() == new.keys()
    assert any(v[7] > 960000 and not v[4] for v in old.values())
    problems = []
    for k,v in new.items():
        assert v[0] == new[(*k[:-1],1-k[-1])][0]
        if any(v[1:3]) or v[3] != -1 or any(v[4:6]) or v[7] > 960000 or v[8]:
            problems.append((k,old[k],v))
    print("Failed trajectories:",len(problems))
    for case in problems[:8]:
        print(case)
    assert not problems
