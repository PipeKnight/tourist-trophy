"""Check both sides of a transition to slow production with a shared clock."""
from pathlib import Path
import subprocess
import sys
import tempfile

from RecoveryClock import recovery, trial


def simulate(host, policy, limit):
    pair = [(host / ("stretch."+suffix)).read_text() for suffix in ("hpp", "cpp")]
    if policy != "stock":
        pair = trial(*pair, startup=True)
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        (work / "stretch.hpp").write_text(pair[0])
        (work / "stretch.cpp").write_text(recovery(pair[1], policy))
        exe = work / "load"
        subprocess.run(["clang++", "-std=c++20", "-O3", "-DNDEBUG", "-ffp-contract=off",
                        f"-DTEST_LIMIT={limit}", "-I", work, work/"stretch.cpp",
                        Path(__file__).with_suffix(".cpp"), "-o", exe], check=True)
        result = subprocess.check_output([exe], text=True, timeout=180)
    data = {}
    for line in result.splitlines():
        fields = line.split()
        key = tuple(map(int,fields[:7]))
        assert len(fields) == 17 and key not in data
        data[key] = (*map(int,fields[7:11]), *map(float,fields[11:]))
    assert len(data) == 1536
    print(policy, limit, "dry/silence before and after recovery",
          *(sum(v[i] for v in data.values()) for i in range(4)),
          "worst mean error", max(abs(v[4]-k[1]/k[0]) for k,v in data.items()),
          "worst RMS",max(v[5] for v in data.values()),
          "peak queue after 2 seconds",max(v[7] for v in data.values()),
          "slow endings",sum(v[8] != 1 for v in data.values()))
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
    for k, why in list(regressions.items())[:3]:
        print("case",k,why,a[k],b[k])
    return regressions


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host = Path(sys.argv[1])
    stock, base, history, reserve = [simulate(host, name, limit) for name,limit in
                                    (("stock",5),("trial",6),("history",6),("reserve",6))]
    compare("trial 6 vs stock 5",stock,base)
    compare("history vs trial 6",base,history)
    compare("reserve vs history",history,reserve)
    failures = compare("reserve 6 vs stock 5",stock,reserve)
    assert not failures, "Keep the experimental policy out of packages"
