"""Vary producer spacing or the number of 32-frame batches, preserving totals."""
from pathlib import Path
import subprocess
import sys
import tempfile

from LoadChange import adjust, compare, probes, replace, trial


def paired(source):
    # Do not mistake alternating device-sized batches or deadlines for a
    # rate change. Three two-field windows must each agree with the mean.
    # Reject pauses followed by catch-up bursts even if their totals match.
    first = source.index("        const auto frames = pushed_ - back(1).pushed;")
    last = source.index("        if (steady) {",first)
    return source[:first]+"""        const double frames = (pushed_ - back(6).pushed) / 6.;
        bool steady = period > 0. && period < .050 && frames > 0;
        for (int i = 0; i < 6; ++i) {
            const double dt = back(i).alive - back(i+1).alive;
            const double count = back(i).pushed - back(i+1).pushed;
            steady &= std::abs(dt - period) < .25 * period &&
                      std::abs(count - frames) <= .125 * frames;
            if (i%2 == 0) {
                const double dt2 = back(i).alive - back(i+2).alive;
                const double count2 = back(i).pushed - back(i+2).pushed;
                steady &= std::abs(dt2 - 2*period) < .10 * period &&
                          std::abs(count2 - 2*frames) <= .05 * frames;
            }
        }
""" + source[last:]


def simulate(host, policy, limit):
    pair = [(host / ("stretch."+suffix)).read_text() for suffix in ("hpp","cpp")]
    if policy != "stock":
        pair = trial(*pair, startup=True)
    source = adjust(pair[1], "restart" if policy == "pairs" else policy)
    pair = probes(pair[0], paired(source) if policy == "pairs" else source, policy)
    tests = Path(__file__).parent
    cpp = (tests/"LoadChange.cpp").read_text()
    cpp = replace(cpp, "namespace {", "namespace {\nint spacing, batch;")
    cpp = replace(cpp, "        const int start = origin+i*interval;\n        add(size,start);", """
        // Every pair ends at its original time and provides two fields.
        const int start = origin+i*interval+(i%2 ? spacing : 0);
        const int duration = interval+(i%2 ? -spacing : spacing);
        add(size+(i%2 ? -batch : batch),start);""")
    cpp = replace(cpp, "x.pipe.note_wait(interval*.5/rate);", "x.pipe.note_wait(duration*.5/rate);")
    cpp = replace(cpp, "next < start+interval", "next < start+duration")
    cpp = replace(cpp, "int main(int argc, char**) {", """int main(int argc, char** argv) {
    require(argc == 3, "pass spacing and batch offsets");
    spacing = std::atoi(argv[1]);
    batch = std::atoi(argv[2]);""")
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        (work/"stretch.hpp").write_text(pair[0])
        (work/"stretch.cpp").write_text(pair[1])
        (work/"input.cpp").write_text("#include <cstdlib>\n"+cpp)
        exe = work/"uneven"
        subprocess.run(["clang++","-std=c++20","-O3","-DNDEBUG","-ffp-contract=off",
                        f"-DTEST_LIMIT={limit}","-DSTEER=1","-I",work,"-I",tests,
                        work/"stretch.cpp",work/"input.cpp","-o",exe],check=True)
        tables = {}
        for spacing,batch in ((96,0),(0,32),(96,-32)):
            lines = subprocess.check_output([exe,str(spacing),str(batch)],text=True,timeout=900)
            table = {}
            for line in lines.splitlines():
                fields = line.split()
                if fields[0] in ("sample","backlog"):
                    continue
                key = tuple(map(int,fields[:7]))
                assert len(fields) == 25 and key not in table
                table[key] = (*map(int,fields[7:11]),*map(float,fields[11:]))
            assert len(table) == 1536
            tables[spacing,batch] = table
            print(policy,spacing,batch,"dry and missing",sum(v[2] for v in table.values()),
                  sum(v[3] for v in table.values()),"worst RMS",max(v[5] for v in table.values()),
                  "peak during load, at five seconds and at end",
                  *(max(v[i] for v in table.values()) for i in (7,10,9)))
    return tables


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host = Path(sys.argv[1])
    stock, candidate = [simulate(host,p,n) for p,n in (("stock",5),("pairs",6))]
    assert stock.keys() == candidate.keys()
    failures = 0
    for mode in stock:
        differences = compare(str(mode),stock[mode],candidate[mode])
        failures += len(differences)
        for k in list(differences)[:2]:
            print("case",mode,k,stock[mode][k][:11],candidate[mode][k][:11])
    print("Uneven load: worse schedules",failures,"of",sum(map(len,stock.values())))
    assert not failures
