"""Compare synthetic callback schedules. Only modify disposable copies of stretch.cpp."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Unexpected mixer source: {old}")
    return text.replace(old, new)


def trial(header, source, short_tail=False):
    # Keep the stock tempo, input cursor, smoothing and reserve decisions.
    # Only the selected audio changes. Let pull(1) release the reserve at
    # the usual time, even if the producer seems to have recovered sooner.
    header = replace(header, "    bool stretching() const", """    bool preview = false;
    double plain_waiting() const { return double(head()) - cont_; }
    bool stretching() const""")
    source = replace(source, "    if (best == cont_) {", """    if (preview) best = cont_;
    if (best == cont_) {""")
    source = replace(source, "    earliest_ = read_;", """    preview = false;
    earliest_ = read_;""")
    anchor = "            if (tempo > before && stretcher_.stretching()) {"
    source = replace(source, anchor, """            const bool pending = stretcher_.preview;
            const double actual = pending ? stretcher_.plain_waiting() : waiting_ms * 48;
            const double age = now - last_push_.load(std::memory_order_relaxed);
            const double gap = frame_gap_.load(std::memory_order_relaxed);
            const bool healthy = rate_.load(std::memory_order_relaxed) > 1.0 && gap <= .025;
            const bool start_copy = !stretcher_.stretching() && tempo < .995 &&
                age > std::max(.022, gap+.002) && age < .050;
            if (tempo > before && stretcher_.stretching()) {""")
    source = replace(source, "            made = stretcher_.pull(out, frames, tempo);",
                     """            stretcher_.preview = healthy && frames == 1024 && tempo < 1.0 &&
                (pending || start_copy) && actual >= frames + Stretcher::lookahead();
            made = stretcher_.pull(out, frames, tempo);""")
    if short_tail:
        # The next step reads only one hop from the outgoing source.
        # Keep the original bounds for the nominal search, and always
        # keep a full search window when first entering the experiment.
        source = replace(source, "actual >= frames + Stretcher::lookahead()",
                         "actual >= frames + (pending ? Stretcher::kHop : Stretcher::lookahead())")
    return header, source


def compile_and_run(folder, name, test):
    exe = folder / test
    subprocess.run(["clang++", "-std=c++20", "-ffp-contract=off", "-O3", "-DNDEBUG",
                    "-I", folder, folder / "stretch.cpp", Path(__file__).with_name(test + ".cpp"),
                    "-o", exe], check=True)
    text = subprocess.check_output([exe], text=True, timeout=120)
    if test == "PalRefill":
        rows = [r.split() for r in text.splitlines()]
        results = {tuple(map(int, r[:6])): (int(r[6]), int(r[7]), float(r[8]), float(r[9]), int(r[10])) for r in rows}
        assert len(rows) == len(results) == 2160
        print(name, "refill cases", len(results), "dry", sum(v[0] for v in results.values()),
              "missing", sum(v[1] for v in results.values()))
        return results
    if test == "Test-AudioResume":
        print(name, "existing audio resume, quick load, outage and NTSC jitter passed")
        return
    print(name, text, sep="\n")
    rows = [tuple(map(int, re.findall(r"=(\d+)", row))) for row in text.splitlines()
            if row.startswith("anti=")]
    assert len(rows) == 2 and [row[0] for row in rows] == [0, 1]
    return rows


def main(host):
    header = (host / "stretch.hpp").read_text()
    source = (host / "stretch.cpp").read_text()
    results = {}
    for name, pair in (("stock", (header, source)), ("short_tail", trial(header, source, True))):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "stretch.hpp").write_text(pair[0])
            (folder / "stretch.cpp").write_text(pair[1])
            results[name] = compile_and_run(folder, name, "PalRefill")
            timings = compile_and_run(folder, name, "PalTiming")
            print(name, "30 rewinds after the third request passed")
            if name == "short_tail":
                cases = timings
                compile_and_run(folder, name, "Test-AudioResume")
    stock = results.pop("stock")
    for name, table in results.items():
        assert stock.keys() == table.keys()
        worse = [(k, stock[k], v) for k, v in table.items() if v[0] > stock[k][0] or v[1] > stock[k][1]]
        slower = [(k, stock[k], v) for k, v in table.items() if v[2] < .999 and v[2] < stock[k][2]]
        print(name, "worse dry or silence:", len(worse), worse[:3])
        print(name, "slower recovery:", len(slower), slower[:3])
        for duration in (12,60,100,150,224):
            part = [k for k in stock if k[4] == duration]
            print(duration, "ms: total, dry before/after, exact before/after",
                  len(part), *(sum(t[k][0] for k in part) for t in (stock,table)),
                  *(sum(t[k][4] < 0 for k in part) for t in (stock,table)))
            if duration == 12:
                misses = [(k, table[k]) for k in part if table[k][4] >= 0]
                print("Short retry mismatches", len(misses), misses[:5])
        assert not worse and not slower
        assert all(row[1:] == (0,0,0,0,0) for row in cases)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    main(Path(sys.argv[1]))
