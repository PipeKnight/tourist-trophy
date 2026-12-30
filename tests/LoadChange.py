"""Check both sides of a transition to slow production with a shared clock."""
from collections import Counter
import math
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


def check_clock(samples, remaining):
    # 46 FPS rounded to 1,043 audio ticks per field. Reconstruct the
    # input bursts, guard and smoothing from timestamps and queue depths.
    expected = range(103616,198849,1024)
    assert [row[0] for row in samples] == list(expected)
    missing = []
    for i,(tick,age,queue,level,rate,gap,request,tempo,step,limited) in enumerate(samples):
        assert age == (tick-7200)%1043 and abs(rate-960/1043) < 1e-9
        assert abs(gap-1043/48000) < 1e-9
        assert abs(step*1024-round(step*1024)) < 1e-6
        normal = 960/1043+(level-60)/900
        reserve = max(512,1043-age) if remaining else 1043
        capped = (queue*48-1856)/reserve
        assert limited == (normal > capped)
        assert abs(request-min(normal,capped)) < 1e-8
        if not i:
            continue
        prior = samples[i-1]
        fields = (tick-7200)//1043-(prior[0]-7200)//1043
        if not fields:
            missing.append(tick)
        if prior[7] < 1:
            assert abs(queue-prior[2]-(fields*960-1024*prior[7])/48) < 2e-8
        assert abs(level-queue-(prior[3]-queue)*math.exp(-1024/5760)) < 2e-9
        target = request-max(0.,request-prior[7])*math.exp(-1024/7200)
        assert abs(tempo-target) < 2e-9
    assert missing == [129216,185536]


def diagnose(samples, data, remaining):
    key = (50,46,192,4352,150,0,0)
    stats = data[key]
    assert len(samples) > 90 and all(b[0]-a[0] == 1024 for a,b in zip(samples,samples[1:]))
    assert abs((sum((row[7]-.92)**2 for row in samples)/len(samples))**.5-stats[5]) < 1e-6
    assert abs(sum(row[8] for row in samples)/len(samples)-stats[15]) < 1e-8
    assert sum(row[-1] for row in samples) == stats[11]
    check_clock(samples, remaining)
    for index in (0,1,2,3,4,5,6,7,8,9):
        mutated = list(samples)
        row = list(mutated[25])
        row[index] += .0001 if index != 8 else 1/2048
        mutated[25] = row
        try:
            check_clock(mutated, remaining)
        except AssertionError:
            continue
        raise AssertionError(f"Missed change to field {index}")
    print("94 requests checked, ten changed readings rejected")
    print("PAL 46: tick, age (ticks), queue, filtered ms, rate, gap s, request, tempo, source step, limited")
    worst = min(range(len(samples)), key=lambda i:samples[i][7])
    for row in samples[max(0,worst-1):worst+3]:
        print("sample",*row)
    print("PAL 46: limited, min request, min queue, max limited age, mean step, max step difference, tick",*stats[11:])


def adjust(source, policy):
    source = recovery(source, "history" if policy in ("remaining","recent","restart") else policy)
    if policy in ("recent","restart"):
        source = replace(source, "    rate_.store(std::clamp(observed,", """
    // When the half-second estimate still spans a long interruption,
    // check six consecutive fields for a stable, slower-than-real cadence.
    // Do not infer this from a catch-up burst, a menu hold or a single push.
    if (observed < kHealthy && longest >= .100 && marks_count_ > 6) {
        const double period = (alive - back(6).alive) / 6;
        const auto frames = pushed_ - back(1).pushed;
        bool steady = period > 0. && period < .050 && frames > 0;
        for (int i = 0; i < 6; ++i) {
            const auto dt = back(i).alive - back(i+1).alive;
            steady &= std::abs(dt - period) < .05 * period &&
                      back(i).pushed - back(i+1).pushed == frames;
        }
        if (steady) {
            const double recent = frames / (period * kRate);
            if (recent < kHealthy) observed = std::max(observed, recent);
        }
    }
    rate_.store(std::clamp(observed,""")
    if policy == "restart":
        # A sustained recovery can arrive before the half-second window
        # stops reporting the previous overload. Keep the six-field test.
        source = replace(source, "if (observed < kHealthy && longest >= .100 && marks_count_ > 6)",
                         "if (observed < kHealthy && marks_count_ > 6)")
        source = replace(source, "if (recent < kHealthy) observed = std::max(observed, recent);",
                         """if (recent > 1.1) observed = 1.;
            else if (longest >= .100 && recent < kHealthy) observed = std::max(observed, recent);""")
    if policy in ("remaining","recent","restart"):
        source = replace(source, "    if (gap > 0.0) s = std::min(s, std::max(0.0, waiting_ms - kFloorMs) / 1000.0 / std::min(gap, 0.040));", """
    // At a steady slow cadence only part of the interval remains until
    // the next push. Keep at least one hop beyond the search reserve.
    const double reserve = rate < kHealthy && gap < .040 && last >= 0. && now >= last && !overdue_push
        ? std::max(Stretcher::kHop / double(kRate), gap - (now - last)) : std::min(gap,.040);
    if (gap > 0.0) s = std::min(s, std::max(0.0, waiting_ms - kFloorMs) / 1000.0 / reserve);""")
    return source


def simulate(host, policy, limit, steer, focus=False):
    pair = [(host / ("stretch."+suffix)).read_text() for suffix in ("hpp", "cpp")]
    if policy != "stock":
        pair = trial(*pair, startup=True)
    pair = probes(pair[0], adjust(pair[1],policy), policy)
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        (work / "stretch.hpp").write_text(pair[0])
        (work / "stretch.cpp").write_text(pair[1])
        exe = work / "load"
        subprocess.run(["clang++", "-std=c++20", "-O3", "-DNDEBUG", "-ffp-contract=off",
                        f"-DTEST_LIMIT={limit}", f"-DSTEER={int(steer)}", "-I", work, work/"stretch.cpp",
                        Path(__file__).with_suffix(".cpp"), "-o", exe], check=True)
        result = subprocess.check_output([exe, *(["--focus"] if focus else [])], text=True, timeout=180)
    data = {}
    samples = []
    for line in result.splitlines():
        fields = line.split()
        if fields[0] == "backlog":
            print(policy,line)
            continue
        if fields[0] == "sample":
            samples.append(tuple(map(float,fields[1:])))
            continue
        key = tuple(map(int,fields[:7]))
        assert len(fields) == 25 and key not in data
        data[key] = (*map(int,fields[7:11]), *map(float,fields[11:]))
    assert len(data) == (1 if focus else 1536)
    print(policy, limit, "dry/silence before and after recovery",
          *(sum(v[i] for v in data.values()) for i in range(4)),
          "worst mean error", max(abs(v[4]-k[1]/k[0]) for k,v in data.items()),
          "worst RMS",max(v[5] for v in data.values()),
          "peak queue after 2 seconds",max(v[7] for v in data.values()),
          "slow endings",sum(v[8] != 1 for v in data.values()),
          "peak after 5s",max(v[10] for v in data.values()),
          "end peak",max(v[9] for v in data.values()))
    diagnose(samples, data, policy in ("remaining","recent","restart"))
    for paired in (0,1):
        k = (50,46,1,3712,225,paired,0)
        if k in data:
            print("225 ms", policy, "paired", paired, data[k][:11])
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
    if sys.argv[2:] == ["--focus"]:
        for policy in ("stock","history","reserve","remaining"):
            simulate(host,policy,5 if policy == "stock" else 6,True,True)
        raise SystemExit(0)
    assert sys.argv[2:] in ([], ["--steer"])
    steer = bool(sys.argv[2:])
    stock, recent, candidate = [simulate(host, name, limit, steer) for name,limit in
                                (("stock",5),("recent",6),("restart",6))]
    compare("recent 6 vs stock 5",stock,recent)
    compare("restart vs recent",recent,candidate)
    failures = compare("restart 6 vs stock 5",stock,candidate)
    assert not failures, "Keep the experimental policy out of packages"
