"""Use read-only probes on two temporary copies. No change to the bundled sources."""
from pathlib import Path
import subprocess
import sys
import tempfile

from PalTiming import replace, trial


def build(host, candidate):
    header = (host / "stretch.hpp").read_text()
    source = (host / "stretch.cpp").read_text()
    if candidate:
        header, source = trial(header, source, startup=True)
    header = replace(header, "    bool step(double tempo);", """
public:
    bool copying() const { return """ + ("preview" if candidate else "false") + """; }
    std::int64_t next_source() const { return """ + ("copied >= 0 ? copied : " if candidate else "") + """stretching_ ? cont_ : read_; }
    bool bounds() const {
        const auto oldest = (std::int64_t)keep_.load();
        const auto end = (std::int64_t)head();
        return oldest >= 0 && end-oldest <= kCapacity && next_source() >= oldest &&
               next_source() <= end && position() >= oldest && position() <= end &&
               (!stretching_ || (cont_ >= oldest && cont_ <= end)) &&
               (!stretching_ || oldest <= std::max<std::int64_t>(0, (std::int64_t)nom_-kSeek));
    }
private:
    bool step(double tempo);""")
    header = replace(header, "    PipeStats stats() const;", """    PipeStats stats() const;
    const Stretcher& reader() const { return stretcher_; }""")
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        (folder / "stretch.hpp").write_text("#include <algorithm>\n"+header)
        (folder / "stretch.cpp").write_text(source)
        exe = folder / ("limits.exe" if sys.platform == "win32" else "limits")
        subprocess.run(["clang++", "-std=c++20", "-O3", "-ffp-contract=off", "-DNDEBUG",
                        "-I", folder, folder / "stretch.cpp", Path(__file__).with_suffix(".cpp"),
                        "-o", exe], check=True)
        out = subprocess.run([exe], text=True, stdout=subprocess.PIPE, timeout=180)
        if out.returncode:
            print(out.stdout.splitlines()[-4:])
            out.check_returncode()
    table = {}
    for line in out.stdout.splitlines():
        if line.startswith("burst "):
            fields = line.split()
            key = tuple(map(float, fields[1:6]))
            assert key not in table and len(fields) == 11
            table[key] = tuple(map(int, fields[6:]))
        elif not line.startswith("begin "):
            print(line)
    assert len(table) == 340
    return table


def main(host):
    print("Stock")
    old = build(host, False)
    print("Late onset with early production estimate")
    new = build(host, True)
    assert old.keys() == new.keys() and all(v[0] == 0 for v in old.values())
    for warmup in (16, 24, 25, 26, 32, 48, 49, 50, 51, 64):
        for ratio in (5, 5.25, 5.5, 6, 8):
            keys = [k for k in old if k[1] == warmup and k[3] == ratio]
            if not keys:
                continue
            short = [k for k in keys if k[4] == 2348]
            assert len(short) == 10
            print(warmup, ratio, "short exact stock/trial", *(sum(t[k][3] < 0 for k in short)
                  for t in (old, new)), "trials copying", sum(new[k][0] > 0 for k in short),
                  "dry", *(sum(t[k][1] for k in keys) for t in (old, new)),
                  "silence", *(sum(t[k][2] for k in keys) for t in (old, new)))
            if warmup < 25:
                assert all(old[k] == new[k] for k in short)
            elif warmup > 25:
                assert all(new[k][0] and new[k][3] == -1 for k in short)
    worse = [(k, old[k], new[k]) for k in old if new[k][1] > old[k][1] or new[k][2] > old[k][2]]
    print("Added underruns or silence:", len(worse), worse[:5])
    assert not worse


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    main(Path(sys.argv[1]))
