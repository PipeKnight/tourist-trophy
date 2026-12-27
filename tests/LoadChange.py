"""Check both sides of a transition to slow production with a shared clock."""
from collections import Counter
from pathlib import Path
import subprocess
import sys
import tempfile

from RecoveryClock import recovery, trial
from PalTiming import replace


def probes(header, source, policy):
    # Inspect the end of the selected WSOLA window separately from the
    # nominal position. Every device request here is exactly two hops.
    cursor = "copied >= 0 ? copied : " if policy != "stock" else ""
    header = replace(header, "    bool step(double tempo);", """
public:
    std::int64_t next_source() const { return """ + cursor + """stretching_ ? cont_ : read_; }
private:
    bool step(double tempo);""")
    header = replace(header, "    PipeStats stats() const;", """
    double request = 1.;
    bool limited = false;
    double production() const { return rate_.load(); }
    double gap() const { return frame_gap_.load(); }
    double level() const { return level_ms_; }
    std::int64_t audible() const { return stretcher_.next_source(); }
    PipeStats stats() const;""")
    source = replace(source, "    if (gap > 0.0) s = std::min", """
    const double unguarded = s;
    if (gap > 0.0) s = std::min""")
    source = replace(source, "    s = std::max(s_min,", """
    limited = s < unguarded;
    s = std::max(s_min,""")
    source = replace(source, "            tempo = choose_tempo(now, waiting_ms);", """
            limited = false;
            request = tempo = choose_tempo(now, waiting_ms);""")
    return header, source


def diagnose(samples, data):
    key = (50,46,192,4352,150,0,0)
    stats = data[key]
    assert len(samples) > 90 and all(b[0]-a[0] == 1024 for a,b in zip(samples,samples[1:]))
    assert abs((sum((row[7]-.92)**2 for row in samples)/len(samples))**.5-stats[5]) < 1e-6
    assert abs(sum(row[8] for row in samples)/len(samples)-stats[15]) < 1e-8
    assert sum(row[-1] for row in samples) == stats[11]
    print("PAL 46: tick, age (ticks), queue, filtered ms, rate, gap s, request, tempo, source step, limited")
    worst = min(range(len(samples)), key=lambda i:samples[i][7])
    for row in samples[max(0,worst-1):worst+3]:
        print("sample",*row)
    print("PAL 46: limited, min request, min queue, max limited age, mean step, max step difference, tick",*stats[11:])


def simulate(host, policy, limit, steer):
    pair = [(host / ("stretch."+suffix)).read_text() for suffix in ("hpp", "cpp")]
    if policy != "stock":
        pair = trial(*pair, startup=True)
    source = recovery(pair[1], "history" if policy == "remaining" else policy)
    if policy == "remaining":
        source = replace(source, "    if (gap > 0.0) s = std::min(s, std::max(0.0, waiting_ms - kFloorMs) / 1000.0 / std::min(gap, 0.040));", """
    // At a steady slow cadence only part of the interval remains until
    // the next push. Keep at least one hop beyond the search reserve.
    const double reserve = rate < kHealthy && gap < .040 && last >= 0. && now >= last && !overdue_push
        ? std::max(Stretcher::kHop / double(kRate), gap - (now - last)) : std::min(gap,.040);
    if (gap > 0.0) s = std::min(s, std::max(0.0, waiting_ms - kFloorMs) / 1000.0 / reserve);""")
    pair = probes(pair[0], source, policy)
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        (work / "stretch.hpp").write_text(pair[0])
        (work / "stretch.cpp").write_text(pair[1])
        exe = work / "load"
        subprocess.run(["clang++", "-std=c++20", "-O3", "-DNDEBUG", "-ffp-contract=off",
                        f"-DTEST_LIMIT={limit}", f"-DSTEER={int(steer)}", "-I", work, work/"stretch.cpp",
                        Path(__file__).with_suffix(".cpp"), "-o", exe], check=True)
        result = subprocess.check_output([exe], text=True, timeout=180)
    data = {}
    samples = []
    for line in result.splitlines():
        fields = line.split()
        if fields[0] == "sample":
            samples.append(tuple(map(float,fields[1:])))
            continue
        key = tuple(map(int,fields[:7]))
        assert len(fields) == 25 and key not in data
        data[key] = (*map(int,fields[7:11]), *map(float,fields[11:]))
    assert len(data) == 1536
    print(policy, limit, "dry/silence before and after recovery",
          *(sum(v[i] for v in data.values()) for i in range(4)),
          "worst mean error", max(abs(v[4]-k[1]/k[0]) for k,v in data.items()),
          "worst RMS",max(v[5] for v in data.values()),
          "peak queue after 2 seconds",max(v[7] for v in data.values()),
          "slow endings",sum(v[8] != 1 for v in data.values()),
          "peak after 5s",max(v[10] for v in data.values()),
          "end peak",max(v[9] for v in data.values()))
    diagnose(samples, data)
    return data


def compare(name, a, b):
    assert a.keys() == b.keys()
    def tests(k,v):
        mean = abs(v[4]-k[1]/k[0])
        return (*v[:4],max(.02,mean),max(.055,v[5]),max(120,v[7]),1-v[8],max(120,v[9]))
    regressions = {}
    for k in a:
        changes = [i for i,(before,after) in enumerate(zip(tests(k,a[k]),tests(k,b[k])))
                   if after > before+1e-6]
        if changes:
            regressions[k] = changes
    print(name, "worse schedules",len(regressions), "by metric",
          [sum(i in values for values in regressions.values()) for i in range(9)])
    print("by region, speed, guard active before/after",
          Counter((k[:2],a[k][11]>0,b[k][11]>0) for k in regressions))
    for metric in (4,5,6,8):
        cases = [k for k in regressions if metric in regressions[k]]
        if cases:
            k = max(cases, key=lambda key: tests(key,b[key])[metric]-tests(key,a[key])[metric])
            print("largest increase",metric,k,tests(k,a[k])[metric],tests(k,b[k])[metric])
    return regressions


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host = Path(sys.argv[1])
    assert sys.argv[2:] in ([], ["--steer"])
    steer = bool(sys.argv[2:])
    stock, base, history, reserve = [simulate(host, name, limit, steer) for name,limit in
                                    (("stock",5),("trial",6),("history",6),("reserve",6))]
    compare("trial 6 vs stock 5",stock,base)
    compare("history vs trial 6",base,history)
    compare("reserve vs history",history,reserve)
    compare("history 6 vs stock 5",stock,history)
    compare("reserve 6 vs stock 5",stock,reserve)
    candidate = simulate(host,"remaining",6,steer)
    compare("remaining vs history",history,candidate)
    failures = compare("remaining 6 vs stock 5",stock,candidate)
    assert not failures, "Keep the experimental policy out of packages"
