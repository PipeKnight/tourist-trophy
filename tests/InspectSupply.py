"""Reproduce the first divergent device requests using the paced fixture itself."""
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

import CheckRefill
import CheckUnity
import LoadChange
from PalTiming import replace
import SupplyMatrix


cases = (
    # period, final on-time fields, fields, gap, depth, phase, batch, pause
    (979,0,42,21,4096,1,128,224),
    (1024,6,60,23,4736,959,128,224),
    (1024,7,24,10,4096,1,128,0),
    (1024,7,24,10,3712,1,128,150),
)


def inspect(work, name, pair, *, warm=32):
    tests = Path(__file__).parent
    h, cpp = LoadChange.probes(*pair, name)
    if name == "supply":
        h = replace(h, "    double request = 1.;", """    bool regular() const {
        return stretcher_.head() == recent_head_.load();
    }
    double request = 1.;""")
    (work/"stretch.hpp").write_text(h)
    (work/"stretch.cpp").write_text(cpp)
    test = replace((tests/"PalTiming.cpp").read_text(), "        pipe.render(out.data(), block, clock(t));",
                   """        const auto initial = pipe.queued_ms()*48;
        const auto actual = input-pipe.audible();
        pipe.render(out.data(), block, clock(t));
        if (t>=0) std::printf("r %d %d %.5f %lld %.6f %.6f %.6f %.6f %d %llu %d\\n",
            t,input,initial,(long long)actual,pipe.production(),pipe.gap()*1000,pipe.request,
            pipe.tempo(),int("""+("pipe.regular()" if name=="supply" else "false")+"""),
            (unsigned long long)pipe.stats().silence,mismatch);""")
    (work/"PalTiming.cpp").write_text(test)
    driver = (tests/"PartialField.cpp").read_text()
    start = driver.index("    for (bool inverse")
    stop = driver.index("        const auto stamp")
    driver = driver[:start]+"""    const bool inverse=false;
    const int warmup="""+str(warm)+""";
    const int inputs[][8] = {
""" + "".join("        {"+",".join(map(str,k))+"},\n" for k in cases) + """    };
    for (auto [interval,last,fields,gap,depth,phase,batch,pause] : inputs) {
        std::puts("case");
""" + driver[stop:driver.index("#elif defined(ARRIVING_FIELD)")].replace(
        "[](int i, int total)", "[=](int i, int total)").replace(
        "PACED_RECENT","last").replace("PACED_FIELD","interval") + driver[driver.index("        const double before ="):]
    (work/"selected.cpp").write_text(driver)
    exe = work/("probe.exe" if sys.platform=="win32" else "probe")
    subprocess.run(["clang++","-ffp-contract=off","-std=c++20","-O3","-DNDEBUG",
                    "-DTEST_LIMIT="+("5" if name=="stock" else "7"),work/"stretch.cpp",
                    work/"selected.cpp","-o",exe],check=True)
    rows = subprocess.check_output([exe],text=True,timeout=60).split("case\n")
    assert not rows[0] and len(rows)==len(cases)+1
    result = {}
    for key, block in zip(cases,rows[1:],strict=True):
        *events,end = block.splitlines()
        assert all(row.startswith("r ") for row in events)
        fields = end.split()
        assert tuple(map(int,fields[:8]))==(0,warm,*key[2:])
        result[key] = [tuple(map(float,r.split()[1:])) for r in events], tuple(map(float,fields[8:]))
    return result


def check(host):
    stock = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    with patch.object(CheckRefill,"recovered",CheckUnity.recovered):
        unity = CheckUnity.candidate(*stock, True)
    supply = SupplyMatrix.pinned(*stock, True)
    with tempfile.TemporaryDirectory() as name:
        runs = {label:inspect(Path(name),label,pair) for label,pair in
                (("stock",stock),("unity",unity),("supply",supply))}
    for k in cases:
        print("Case",k)
        rows = [r[k][0] for r in runs.values()]
        for label,table in runs.items():
            print(label,table[k][1])
        assert all([r[:2] for r in group]==[r[:2] for r in rows[0]] for group in rows)
        print("index, tick, written; each: queue, audible, rate, gap, request, tempo, regular, silence, mismatch")
        for i,(a,b,c) in enumerate(zip(*rows,strict=True)):
            if (i and (b[7]!=c[7] or a[7]!=c[7] or b[9]!=c[9] or a[9]!=c[9]) and
                    (i<k[2]+2 or c[9]!=rows[2][i-1][9] or c[10]!=rows[2][i-1][10])):
                print(i,int(a[0]),int(a[1]),a[2:],b[2:],c[2:])
    assert [runs["supply"][k][1][4] for k in cases]==[4096,2560,0,3072]
    assert runs["supply"][cases[2]][1][5]==66610
    assert runs["stock"][cases[2]][1][5]==runs["unity"][cases[2]][1][5]==-1


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    check(Path(sys.argv[1]))
