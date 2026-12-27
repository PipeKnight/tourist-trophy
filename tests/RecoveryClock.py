"""Measure recovery after varying the excluded fraction of a long PAL pause."""
from collections import Counter
from pathlib import Path
import subprocess
import sys
import tempfile

from PalTiming import replace, trial

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from check_movie import drift_metrics


def recovery(source, name):
    # Keep the short estimate for ordinary frames and sustained slowdowns.
    # After an isolated long frame, check whether a full second of producer
    # history still shows headroom. Once six new fields arrive they must
    # also be keeping up. This changes neither clock deadlines nor samples.
    if name in ("history", "reserve"):
        source = replace(source, "    rate_.store(std::max(0.02, std::min(8.0, rate)), std::memory_order_relaxed);", "")
        source = replace(source, "    frame_gap_.store(longest, std::memory_order_relaxed);", """
    double observed = rate;
    if (rate < kHealthy && longest >= .100 && speed_over(1.) > 1.1 && marks_count_ > 6) {
        const auto& previous = back(6);
        bool recent_pause = false;
        for (int i = 0; i < 6; ++i)
            recent_pause |= back(i).alive - back(i+1).alive >= .100;
        if (recent_pause || pushed_ - previous.pushed >= kRate * (alive - previous.alive))
            observed = 1.;
    }
    rate_.store(std::clamp(observed, 0.02, 8.0), std::memory_order_relaxed);
    frame_gap_.store(longest, std::memory_order_relaxed);""")
    if name == "reserve":
        source = replace(source, "now >= deadline && !stalled;",
                         "now >= deadline && (!stalled || now - last < .075);")
    return source


def simulate(host, name):
    pair = [(host / ("stretch."+suffix)).read_text() for suffix in ("hpp", "cpp")]
    if name != "stock":
        pair = trial(*pair, startup=True)
    pair = pair[0], recovery(pair[1], name)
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
    missing = Counter()
    incomplete = []
    for row in rows:
        fields = row.split()
        key = tuple(map(int, fields[:7]))
        depth, resets, dry, silence, last_slow, end = map(int, fields[7:13])
        assert len(fields) == 49 and key not in table and resets == 2
        assert depth > 0 and bool(dry) == bool(silence) and last_slow >= 1546
        anchors = []
        errors = []
        for i, point in enumerate(fields[13:]):
            time, mix, shift = map(int, point.split(":"))
            n = 500 + i*50
            if min(shift, mix) < -4096:
                missing[n, mix == -99998, shift == -99998] += 1
                if n != 1550:
                    incomplete.append((key, n, mix, shift, dry, silence, last_slow, end))
                continue
            assert 0 <= shift-mix <= silence, (key, n, mix, shift, silence)
            position = n*960 + shift
            anchors.append((n, time/48000, (n*960+mix)/48, position/48))
            errors.append(position*1000-time)
        assert len(anchors) >= 30 and anchors[-1][0]-anchors[0][0] >= 1500, (key, incomplete[-6:])
        span, crossing = drift_metrics(anchors, 50)
        assert abs(span-(max(errors)-min(errors))/48000) < .00151
        assert shift == end, (key, shift, end)
        if name != "stock":
            assert all(round(heard*48) == n*960 for n, _, _, heard in anchors if n <= 1500), key
        table[key] = (dry, silence, span, bool(crossing), len(anchors), end, depth, last_slow)
    assert len(table) == 1152
    print(name, "unmatched anchors by field and ambiguity in each tap", dict(missing))
    print(name, "outside field 1550", len(incomplete), incomplete[:5])
    assert not incomplete
    print(name, len(table), "trajectories; both 8192-frame tails matched in each")
    for pause in (150000, 224632):
        for excluded in (0, 1, 2):
            for limit in (500, 600, 800):
                group = [v for k, v in table.items() if k[4:] == (excluded, limit, pause)]
                assert len(group) == 64
                print(name, pause, excluded, limit, "dry/silent", sum(v[0] for v in group),
                      sum(v[1] for v in group), "above20", sum(v[3] for v in group),
                      "worst", max(v[2] for v in group), "clean",
                      sum(not v[0] and not v[3] for v in group), "lost anchors",
                      sum(36-v[4] for v in group), "last slow", max(v[7] for v in group))
    return table


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    policies = sys.argv[2:] or ["stock", "trial"]
    assert policies in (["stock", "trial"], ["history", "reserve"])
    old, new = (simulate(Path(sys.argv[1]), name) for name in policies)
    assert old.keys() == new.keys()
    for name, table in zip(policies, (old, new)):
        base = {k: v for k, v in table.items() if k[5] == 500}
        assert any(v[0] for v in base.values())
        for limit in (600, 800):
            pairs = [(v, table[(*k[:5], limit, k[6])]) for k, v in base.items()]
            print(name, limit, "vs 5x: more silence, new drift failure, dry resolved, both clean",
                  sum(b[1] > a[1] for a, b in pairs), sum(b[3] and not a[3] for a, b in pairs),
                  sum(a[0] > 0 and not b[0] for a, b in pairs),
                  sum(not b[0] and not b[3] for a, b in pairs))
        for limit in (500, 600, 800):
            triples = [[table[(*k[:4], part, *k[5:])] for part in (0,1,2)]
                       for k in table if k[4:] == (0,limit,224632)]
            assert len(triples) == 64 and all(len({v[6] for v in group}) == 1 for group in triples)
            print(name, limit, "different dry, silence, drift, latest normal-speed recovery",
                  *(sum(len({v[i] for v in group}) > 1 for group in triples) for i in (0,1,2,7)))
    if policies[0] == "history":
        assert all(old[k] == new[k] for k in old if k[5] == 500)
        for limit in (600,800):
            worse = [(k,old[k],new[k]) for k in old if k[5] == limit and
                     (new[k][0] > old[k][0] or new[k][1] > old[k][1] or (new[k][3] and not old[k][3]))]
            print("75 ms delay",limit,"regressions",len(worse),worse[:2])
    print("Paired comparisons complete. Injected stalls remain timing failures.")
