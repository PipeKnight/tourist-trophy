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


def trial(header, source):
    # Keep the ordinary nominal cursor as protection against an extended
    # stall. For at most two calls let the listener hear the continuation.
    # If production has resumed, the existing pull(1) restores cont_.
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
            const bool recovered_copy = pending && healthy && age < .022 &&
                actual >= 1856 + gap * kRate && tempo == 1.0;
            stretcher_.preview = healthy && frames == 1024 &&
                (!stretcher_.stretching() || pending) && tempo < .995 &&
                age > std::max(.022, gap+.002) && age < .050 &&
                actual >= frames + Stretcher::lookahead();
            if (!recovered_copy && tempo > before && stretcher_.stretching()) {""")
    return header, source


def compile_and_run(folder, name, test):
    exe = folder / test
    subprocess.run(["clang++", "-std=c++20", "-ffp-contract=off", "-O3", "-DNDEBUG",
                    "-I", folder, folder / "stretch.cpp", Path(__file__).with_name(test + ".cpp"),
                    "-o", exe], check=True)
    text = subprocess.check_output([exe], text=True, timeout=30)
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
    early = replace(source, "    const bool overdue_push = ", """    if (rate > 1.0 && gap <= .022 && !stretcher_.stretching() &&
        now - last < .050 && waiting_ms >= block + lookahead) return 1.0;
    const bool overdue_push = """)
    late = replace(source, "    const bool stalled = ", """    if (overdue_push && rate > 1.0 && gap <= .025 && !stretcher_.stretching() &&
        now - last < .050 && waiting_ms >= block + lookahead) return 1.0;
    const bool stalled = """)
    results = {}
    for name, pair in (("stock", (header, source)), ("early", (header, early)),
                       ("late", (header, late)), ("continuation", trial(header, source))):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "stretch.hpp").write_text(pair[0])
            (folder / "stretch.cpp").write_text(pair[1])
            results[name] = compile_and_run(folder, name, "PalTiming")
            if name in ("stock", "continuation"):
                compile_and_run(folder, name, "Test-AudioResume")
    for signal in range(2):
        old, first, second, current = [rows[signal] for rows in results.values()]
        assert old[1] == 0 and old[2] > 0 and old[3:] == (0, 0, 0)
        assert first[1] == 0 and first[3:] == (4, 2, 1)
        assert second[1:] == (0, 0, 0, 2, 1)
        assert current[1:] == (0, 0, 0, 0, 0)
    print("392 synthetic cases checked, including both rejected changes.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    main(Path(sys.argv[1]))
