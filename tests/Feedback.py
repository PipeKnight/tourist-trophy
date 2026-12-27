"""Compare paired clock trajectories. Never substitute this for check_movie."""
from pathlib import Path
import subprocess
import sys
import tempfile

from PalTiming import replace, trial as original


def trial(header, source, startup):
    h, cpp = original(header, source, startup=startup)
    cpp = replace(cpp, "if (age >= .032)", "if (age >= .040)")
    # A previous long field can trigger another slowdown every 15 device
    # requests even with an on-time producer. Require a whole device
    # block beyond the search reserve, as on the continuous copy path.
    cpp = replace(cpp, "            const bool start_copy =", """
            if (!stretcher_.stretching() && healthy && frames == 1024 &&
                age >= 0 && age < .022 && actual >= config_.target_ms * 48 &&
                actual >= frames + Stretcher::lookahead())
                tempo = 1.0;
            const bool start_copy =""")
    # Once production has recovered, avoid smoothing a speed increase
    # that the listener never heard. Keep the full reserve during stalls
    # and until both the real and nominal queues have recovered.
    cpp = replace(cpp, "            if (tempo > before && stretcher_.stretching()) {", """
            const bool caught_up = pending && healthy && supplied && age >= 0 && age < .022 &&
                actual >= config_.target_ms * 48 && actual >= frames + Stretcher::lookahead() &&
                tempo == 1.0 && before >= .90;
            if (!caught_up && tempo > before && stretcher_.stretching()) {""")
    return h, cpp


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
        texts = [subprocess.check_output([exe,*args], text=True, timeout=150)
                 for args in ([],["boundaries"])]
    return [summarize(text,candidate,n) for text,n in zip(texts,(120,564))]


def summarize(text, candidate, n):
    rows = [tuple(map(int, row.split())) for row in text.splitlines()]
    table = {row[:4]: row[4:] for row in rows}
    assert len(rows) == len(table) == n and all(len(r) == 17 for r in rows)
    print("trial" if candidate else "stock", "pairs",len(rows),"over 20 ms",
          sum(r[0] > 960000 for r in table.values()),"changed anchors",sum(r[2] for r in table.values()),
          "worst paired span ms",max(r[0] for r in table.values())/48000,
          "largest timer difference ms",max(r[1] for r in table.values())/48000,
          "nonzero offsets (control, delayed)",sum(r[3] for r in table.values()),sum(r[4] for r in table.values()))
    print("individual clock spans over 20 ms",sum(v > 960000 for r in table.values() for v in r[5:7]),
          "worst ms",max(max(r[5:7]) for r in table.values())/48000,
          "whole PCM mismatches",sum(v >= 0 for r in table.values() for v in r[7:9]),
          "shifted final positions",sum(v != 0 for r in table.values() for v in r[9:11]),
          "returns from copy",sum(sum(r[11:]) for r in table.values()))
    return table


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    host = Path(sys.argv[1])
    errors = 0
    for old,new in zip(simulate(host,False),simulate(host,True)):
        assert old.keys() == new.keys() and any(r[0] > 960000 for r in old.values())
        assert any(sum(r[11:]) for r in new.values())
        problems = [(k,old[k],v) for k,v in new.items() if v[0] > 960000 or any(v[2:5])]
        print("Changed PCM anchors or excessive paired clock drift:",len(problems),problems[:5])
        errors += len(problems)
        other = [(k,v) for k,v in new.items() if max(v[5:7]) > 960000 or
                 v[7:9] != (-1,-1) or any(v[9:11])]
        print("Single-run clock, PCM or final position failures:",len(other),other[:3])
        errors += len(other)
        for phase in sorted({k[2] for k,_,_ in problems}):
            bad = [k for k,_,_ in problems if k[2] == phase]
            print("phase",phase,len(bad),"failures, active ticks",sorted({k[3] for k in bad}))
    assert not errors
