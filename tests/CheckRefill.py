"""Reproduce the 7x slowdown after a refill, keeping the 5x control and its thresholds."""
from collections import Counter
import hashlib
from pathlib import Path
import runpy
import sys
import tempfile

import CheckSeven
from PalTiming import replace


def recovered(source):
    # A fully recovered producer can still see the historical 40 ms
    # reserve for another 0.6 active seconds. Limit it to one device
    # request while there is at least the target queue and a recent push.
    # Leave the actual gap history and overdue checks intact.
    return replace(source, "    if (gap > 0.0) s = std::min(s, std::max(0.0, waiting_ms - kFloorMs) / 1000.0 / reserve);",
                   """    const bool fresh = rate >= kHealthy && gap >= .040 &&
        last >= 0. && now >= last && now - last < .022 && waiting_ms >= config_.target_ms;
    const double need = fresh ? std::min(reserve, std::max(.020, block * .001)) : reserve;
    if (gap > 0.0) s = std::min(s, std::max(0.0, waiting_ms - kFloorMs) / 1000.0 / need);""")


def diagnose(host):
    problems = []
    header, source = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    h, cpp = CheckSeven.seven(header, source, startup=True)
    new = recovered(cpp)
    print("Refill source",hashlib.sha256((h.split("\n",1)[1]+"\0"+new).encode()).hexdigest())
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        CheckSeven.stage(Path(__file__).parent, work, "PalTiming")
        runner = work/"PalTiming.py"
        # Select one reported failure from each suite. Capture the guard
        # inputs after recovery, without adding clocks to the mixer.
        select = """    extern bool inspect_refill;
    inspect_refill = !anti && gap == 10 && partial == 32 && resume == 60 &&
                     CONDITION;"""
        first = select.replace("CONDITION", "depth == 4096 && spacing == 864")
        second = select.replace("CONDITION", "phase == 96 && spacing == 960")
        runner.write_text(replace(runner.read_text(), '    subprocess.run(["clang++",',
                                 f'        src.write_text(replace(src.read_text(), "    Test x(", {first!r}+"\\n    Test x("))\n'
                                 '    subprocess.run(["clang++",'))
        path = work/"PalRefill.cpp"
        path.write_text(replace(path.read_text(), "    Test x(", second+"\n    Test x("))
        compile_test = runpy.run_path(str(runner))["compile_and_run"]
        for warm in (32,64):
            for test in ("FirstRefill","PalRefill"):
                tables = []
                print("Prime",warm,test)
                for label, inputs in (("stock",(header,source)),("seven",(h,cpp)),("fresh",(h,new))):
                    folder = work/label
                    folder.mkdir(exist_ok=True)
                    code = "#include <cstdio>\nbool inspect_refill = false;\n" + inputs[1]
                    if label != "stock":
                        guard = "need" if label == "fresh" else "reserve"
                        code = replace(code, "    s = std::max(s_min,", f"""
    if (::inspect_refill && now >= 3.0 && now < 3.15)
        std::fprintf(stderr,"{label} t %.6f age %.6f queue %.6f rate %.6f gap %.6f reserve %.6f requested %.6f\\n",
                     now,now-last,waiting_ms,rate,gap,{guard},s);
    s = std::max(s_min,""")
                    for ext,text in zip(("hpp","cpp"),(inputs[0],code)):
                        (folder/("stretch."+ext)).write_text(text)
                    tables.append(compile_test(folder,label,test,warm))
                stock, seven, fresh = tables
                assert stock.keys() == seven.keys() == fresh.keys()
                for key in stock:
                    if test == "PalRefill" and key[4] == 12:
                        assert seven[key][4] == fresh[key][4] == -1
                for label, table in (("seven",seven),("fresh",fresh)):
                    slower = [k for k,v in table.items() if v[2] < .999 and v[2] < stock[k][2]]
                    losses = [k for k,v in table.items() if v[0] > stock[k][0] or v[1] > stock[k][1]]
                    print(label, "slower",len(slower),"added losses",len(losses),
                          "by gap and pause", Counter((k[1],k[4]) for k in slower))
                    for k in (losses+slower)[:3]:
                        print("case",k,stock[k],seven[k],fresh[k])
                    if label == "seven" and warm == 32:
                        assert len(slower) == (31 if test == "FirstRefill" else 24)
                    if label == "fresh":
                        problems.extend((test,warm,k) for k in losses+slower)
                print("Lost recovery of previously dry case:",
                      sum(v[1] > seven[k][1] for k,v in fresh.items()))
    return problems


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    problems = diagnose(Path(sys.argv[1]))
    print("Unresolved:",len(problems),problems[:3])
    assert not problems
