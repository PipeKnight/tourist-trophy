"""Compare drift after a split PAL stall at five existing stretch limits."""
from pathlib import Path
import subprocess
import sys
import tempfile

from PalTiming import trial

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from check_movie import drift_metrics


def simulate(host, name):
    pair = [(host / ("stretch."+suffix)).read_text() for suffix in ("hpp", "cpp")]
    if name == "trial":
        pair = trial(*pair, startup=True)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "stretch.hpp").write_text(pair[0])
        (work / "stretch.cpp").write_text(pair[1])
        exe = work / "recovery"
        subprocess.run(["clang++", "-std=c++20", "-O3", "-DNDEBUG", "-ffp-contract=off",
                        "-I", work, work/"stretch.cpp", Path(__file__).with_suffix(".cpp"),
                        "-o", exe], check=True)
        rows = subprocess.check_output([exe], text=True, timeout=300).splitlines()
    table = {}
    for row in rows:
        fields = row.split()
        key = tuple(map(int, fields[:7]))
        depth, resets, dry, silence, last_slow, end = map(int, fields[7:13])
        assert len(fields) == 49 and key not in table and resets == 1+key[4]
        assert depth > 0 and bool(dry) == bool(silence) and last_slow >= 1546
        anchors = []
        errors = []
        for i, point in enumerate(fields[13:]):
            time, shift = map(int, point.split(":"))
            if shift == -99999:
                assert i == 21
                continue
            n = 500 + i*50
            position = n*960 + shift
            anchors.append((n, time/48000, (position-(silence if n >= 1550 else 0))/48, position/48))
            errors.append(position*1000-time)
        span, crossing = drift_metrics(anchors, 50)
        assert abs(span-(max(errors)-min(errors))/48000) < .00151
        assert shift == end, (key, shift, end)
        if name == "trial":
            assert all(round(heard*48) == n*960 for n, _, _, heard in anchors if n <= 1500), key
        table[key] = (dry, silence, span, bool(crossing), len(anchors), end, depth, last_slow)
    assert len(table) == 1280
    print(name, "1280 trajectories; both 8192-frame tails matched in each")
    for pause in (150000, 224632):
        for excluded in (0, 1):
            for limit in (500, 525, 550, 600, 800):
                group = [v for k, v in table.items() if k[4:] == (excluded, limit, pause)]
                assert len(group) == 64
                print(name, pause, excluded, limit, "dry/silent", sum(v[0] for v in group),
                      sum(v[1] for v in group), "above20", sum(v[3] for v in group),
                      "worst", max(v[2] for v in group), "clean",
                      sum(not v[0] and not v[3] for v in group), "lost1550",
                      sum(36-v[4] for v in group), "last slow", max(v[7] for v in group))
    return table


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    old, new = (simulate(Path(sys.argv[1]), name) for name in ("stock", "trial"))
    assert old.keys() == new.keys()
    for name, table in (("stock", old), ("trial", new)):
        base = {k: v for k, v in table.items() if k[5] == 500}
        assert any(v[0] for v in base.values())
        for limit in (525, 550, 600, 800):
            pairs = [(v, table[(*k[:5], limit, k[6])]) for k, v in base.items()]
            print(name, limit, "vs 5x: more silence, new drift failure, dry resolved, both clean",
                  sum(b[1] > a[1] for a, b in pairs), sum(b[3] and not a[3] for a, b in pairs),
                  sum(a[0] > 0 and not b[0] for a, b in pairs),
                  sum(not b[0] and not b[3] for a, b in pairs))
    print("Paired comparisons complete. Injected stalls remain timing failures.")
