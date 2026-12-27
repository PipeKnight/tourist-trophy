"""Compare paired clock trajectories. Never substitute this for check_movie."""
from pathlib import Path
import subprocess
import sys
import tempfile

from PalTiming import replace, trial


def simulate(host, candidate):
    h, cpp = [(host / ("stretch."+suffix)).read_text() for suffix in ("hpp","cpp")]
    if candidate:
        h, cpp = trial(h, cpp, startup=True)
        h = replace(h, "    PipeStats stats() const;", """    PipeStats stats() const;
    bool copying() const { return stretcher_.preview; }
    double physical() const { return copying() ? stretcher_.plain_waiting() : queued_ms()*48; }
    double gap() const { return frame_gap_.load()*1000; }
    double speed() const { return rate_.load(); }""")
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        (work/"stretch.hpp").write_text(h)
        (work/"stretch.cpp").write_text(cpp)
        exe = work/"feedback"
        subprocess.run(["clang++", "-std=c++20", "-O3", "-DNDEBUG", "-ffp-contract=off",
                        *(["-DTRACE_COPY"] if candidate else []),
                        "-I", work, work/"stretch.cpp", Path(__file__).with_suffix(".cpp"),
                        "-o", exe], check=True)
        text = subprocess.check_output([exe], text=True, timeout=120)
    rows = [tuple(map(int, row.split())) for row in text.splitlines()]
    table = {row[:4]: row[4:] for row in rows}
    assert len(rows) == len(table) == 120
    print("trial" if candidate else "stock", "pairs",len(rows),"over 20 ms",
          sum(r[0] > 960000 for r in table.values()),"changed anchors",sum(r[2] for r in table.values()),
          "worst paired span ms",max(r[0] for r in table.values())/48000,
          "largest timer difference ms",max(r[1] for r in table.values())/48000,
          "nonzero offsets (control, delayed)",sum(r[3] for r in table.values()),sum(r[4] for r in table.values()))
    return table


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    host = Path(sys.argv[1])
    old = simulate(host,False)
    new = simulate(host,True)
    assert old.keys() == new.keys() and any(r[0] > 960000 for r in old.values())
    problems = [(k,old[k],v) for k,v in new.items() if v[0] > 960000 or any(v[2:])]
    print("Changed PCM anchors or excessive paired clock drift:",len(problems),problems[:5])
    assert not problems
