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


def trial(header, source, startup=False):
    # Track the stock WSOLA search separately from the audible position.
    # Release the reserve early only when the physical queue has recovered.
    header = replace(header, "    bool stretching() const", """    bool preview = false;
    std::int64_t copied = -1;
    std::uint64_t delayed_head = 0;
    double plain_waiting() const { return double(head()) - copied; }
    bool stretching() const""")
    # Keep cont_ on the stock search path. If copying must stop, splice
    # the outgoing samples to the stock choice, with their own correlation.
    source = replace(source, "    if (best == cont_) {", """    if (preview) {
        if (copied < 0) copied = cont_;
        if (copied + 2*kHop > head) return false;
        for (int n = 0; n < kHop; ++n) {
            pend_[2*n] = at(copied+n,0);
            pend_[2*n+1] = at(copied+n,1);
        }
        copied += kHop;
    } else {
    if (copied >= 0) {
        if (copied + kHop > head) return false;
        cont_ = copied;
        copied = -1;
        double aa = 0, ab = 0, bb = 0;
        for (int n = 0; n < kHop; ++n) {
            const double a = at(cont_+n,0) + at(cont_+n,1);
            const double b = at(best+n,0) + at(best+n,1);
            aa += a*a;
            ab += a*b;
            bb += b*b;
        }
        best_ncc = static_cast<float>(ab/std::sqrt(aa*bb+1e-9));
    }
    if (best == cont_) {""")
    source = replace(source, "    pend_pos_ = 0;", "    }\n    pend_pos_ = 0;")
    source = replace(source, "            read_ = cont_;", """            read_ = copied >= 0 ? copied : cont_;
            copied = -1;""")
    source = replace(source, "    earliest_ = read_;", """    preview = false;
    copied = -1;
    earliest_ = read_;""")
    anchor = "            if (tempo > before && stretcher_.stretching()) {"
    source = replace(source, anchor, """            const bool pending = stretcher_.preview;
            const double actual = pending ? stretcher_.plain_waiting() : waiting_ms * 48;
            const double age = now - last_push_.load(std::memory_order_relaxed);
            const double gap = frame_gap_.load(std::memory_order_relaxed);
            const bool healthy = rate_.load(std::memory_order_relaxed) > 1.0 && gap <= .025;
            const auto head = stretcher_.head();
            // A device block is larger than one PAL field. A late field can
            // supply all 960 samples while still being short of 1024. Require
            // a complete block after two fields. The 32 ms slowdown stays.
            if (!pending) stretcher_.delayed_head = 0;
            if (age >= .040) stretcher_.delayed_head = head;
            const auto start = stretcher_.delayed_head;
            const bool supplied = !pending || !start || (head == start && age < .050) ||
                                  head - start >= frames;
            // A historical gap can request repeated slowdowns even after
            // the device has a full block beyond the search reserve.
            const bool refilled = healthy && age >= 0 && age < .022 &&
                actual >= config_.target_ms * 48 && actual >= frames + Stretcher::lookahead();
            if (!stretcher_.stretching() && frames == 1024 && refilled)
                tempo = 1.0;
            const bool start_copy = !stretcher_.stretching() && tempo < .995 && age >= 0 && age < .050;
            const bool caught_up = pending && refilled && supplied && tempo == 1.0 && before >= .90;
            if (!caught_up && tempo > before && stretcher_.stretching()) {""")
    source = replace(source, "            made = stretcher_.pull(out, frames, tempo);",
                     """            stretcher_.preview = healthy && supplied && frames == 1024 && tempo < 1.0 &&
                (pending || start_copy) && actual >= frames + Stretcher::lookahead();
            made = stretcher_.pull(out, frames, tempo);""")
    if startup:
        # Keep the startup signal separate from the steady rate estimate.
        header = replace(header, "    std::atomic<double> rate_", """    std::atomic<bool> fast_start_{false};
    std::atomic<double> rate_""")
        header = replace(header, "        marks_count_ = 0;", """        marks_count_ = 0;
        fast_start_.store(false, std::memory_order_relaxed);""")
        source = replace(source, "    const double measured = speed_over(kWindow);", """
    const double measured = speed_over(kWindow);
    fast_start_.store(measured < 0 && speed_over(kWindow / 2) > 1.1, std::memory_order_relaxed);""")
        source = replace(source, "rate_.load(std::memory_order_relaxed) > 1.0 && gap <= .025",
                         "(rate_.load(std::memory_order_relaxed) > 1.0 || "
                         "fast_start_.load(std::memory_order_relaxed)) && gap <= .025")
    return header, source


def compile_and_run(folder, name, test, warm):
    exe = folder / (test + ".exe" if sys.platform == "win32" else test)
    src = Path(__file__).with_name(test + ".cpp")
    if test == "FirstRefill":
        src = folder / "first.cpp"
        src.write_bytes(subprocess.check_output(["git", "show",
            "9be057c81d69ca3ae5e189cd22696053e4ba5e97:tests/PalRefill.cpp"]))
    subprocess.run(["clang++", "-std=c++20", "-ffp-contract=off", "-O3", "-DNDEBUG",
                    f"-DPRIME_BLOCKS={warm}", "-I", folder, "-I", Path(__file__).parent, folder / "stretch.cpp", src,
                    "-o", exe], check=True)
    text = subprocess.check_output([exe], text=True, timeout=120)
    if test == "FirstRefill":
        rows = [r.split() for r in text.splitlines()]
        results = {tuple(map(int, r[:6])): (int(r[6]), int(r[7]), float(r[8]), float(r[9])) for r in rows}
        assert len(rows) == len(results) == 1800
        print(name, "first refill", len(results), "dry", sum(v[0] for v in results.values()),
              "missing", sum(v[1] for v in results.values()))
        return results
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


def main(host, warm):
    header = (host / "stretch.hpp").read_text()
    source = (host / "stretch.cpp").read_text()
    results, initial = {}, {}
    for name, pair in (("stock", (header, source)), ("catchup", trial(header, source, startup=True))):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "stretch.hpp").write_text(pair[0])
            (folder / "stretch.cpp").write_text(pair[1])
            initial[name] = compile_and_run(folder, name, "FirstRefill", warm)
            results[name] = compile_and_run(folder, name, "PalRefill", warm)
            timings = compile_and_run(folder, name, "PalTiming", warm)
            print(name, "30 rewinds after the third request passed")
            if name == "catchup":
                cases = timings
                compile_and_run(folder, name, "Test-AudioResume", warm)
    original, modified = initial.values()
    assert original.keys() == modified.keys()
    differences = [(k, original[k], v) for k, v in modified.items()
                   if v[0] > original[k][0] or v[1] > original[k][1] or
                   (v[2] < .999 and v[2] < original[k][2])]
    print("First refill regressions", len(differences), differences[:3])
    stock = results.pop("stock")
    for name, table in results.items():
        assert stock.keys() == table.keys()
        worse = [(k, stock[k], v) for k, v in table.items() if v[0] > stock[k][0] or v[1] > stock[k][1]]
        slower = [(k, stock[k], v) for k, v in table.items() if v[2] < .999 and v[2] < stock[k][2]]
        print(name, "worse dry or silence:", len(worse), worse[:3])
        print(name, "slower recovery:", len(slower), slower[:8])
        for duration in (12,60,100,150,224):
            part = [k for k in stock if k[4] == duration]
            assert len(part) == 432, (duration, len(part))
            print(duration, "ms: total, dry before/after, exact before/after",
                  len(part), *(sum(t[k][0] for k in part) for t in (stock,table)),
                  *(sum(t[k][4] < 0 for k in part) for t in (stock,table)))
            if duration == 12:
                misses = [(k, table[k]) for k in part if table[k][4] != -1]
                print("Short retry mismatches", len(misses), misses[:5])
                assert not misses, "Incomplete sample recovery after the 12 ms retry"
                print("12 ms retry: 432/432 exact PCM matches")
        assert not worse and not slower and not differences
        assert all(row[1:] == (0,0,0,0,0) for row in cases)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    main(Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 64)
