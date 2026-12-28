"""Verify the actual patch against the generated mixer and two independent failure controls."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile

from PalTiming import replace
import PushBoundary
import ThreadBoundary

revision = "9220804f908c9dfb429906f60333a0106d635d4b"


def version(path):
    return subprocess.check_output(["git","show",f"{revision}:{path}"])


def run(work, pair, test):
    h, cpp = pair
    (work/"stretch.hpp").write_text(h)
    (work/"stretch.cpp").write_text(cpp)
    exe = work/"check"
    subprocess.run(["clang++","-ffp-contract=off","-std=c++20","-O2","-DNDEBUG","-I",work,
                    "-fsanitize=address,undefined","-fno-sanitize-recover=all",
                    work/"stretch.cpp",test,"-o",exe],check=True)
    return subprocess.run([exe], text=True, stdout=subprocess.PIPE,timeout=45)


def instrument(pair):
    h, cpp = pair
    h = replace(h,"    PipeStats stats() const;","""    PipeStats stats() const;
    std::uint64_t decision_head = 0;
    double stamp() const { return request_stamp_; }""")
    cpp = "void after_load(unsigned);\n"+cpp
    for i, line in enumerate((
        "        request_head = stretcher_.head();",
        "        const double pending = pending_push_.load(std::memory_order_acquire);",
        "        const auto base = push_base_.load(std::memory_order_acquire);",
        "        request_stamp_ = request_head > base ? pending : last_push_.load(std::memory_order_acquire);",
    )):
        cpp = replace(cpp,line,line+f"\n        ::after_load({i});")
    end = "    } while (request_head != stretcher_.head());"
    return h, replace(cpp,end,end+"\n    decision_head = request_head;")


def check(host, work):
    stock = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    dest = work/"host"
    dest.mkdir()
    for s, text in zip(("hpp","cpp"),stock):
        (dest/("stretch."+s)).write_text(text)
    subprocess.run(["git","apply","--no-index","-"],input=version("patches/audio-publication.patch"),
                   cwd=work,check=True)
    pair = tuple((dest/("stretch."+s)).read_text() for s in ("hpp","cpp"))
    assert pair == PushBoundary.paired(*stock)
    digest = sha256("\0".join(pair).encode()).hexdigest()
    assert digest == ThreadBoundary.hashes["stock"]
    print("Exact patch",revision,digest)
    test = work/"resume.cpp"
    test.write_bytes(version("tests/Test-AudioResume.cpp"))
    old = run(work,stock,test)
    print("Original exit",old.returncode,old.stdout)
    assert old.returncode==3 and "empty push 1: tempo 1.000000" in old.stdout
    revised = run(work,pair,test)
    revised.check_returncode()
    assert revised.stdout.count("tempo 0.200000, 3072 frames played")==2
    print("Both 2304-frame decisions and all resume tests passed.")
    h, cpp = instrument(pair)
    test = Path(__file__).with_suffix(".cpp").resolve()
    for label, src in (
        ("no retry", replace(cpp,"while (request_head != stretcher_.head());","while (false);")),
        ("base read first",replace(cpp,"const double pending = pending_push_.load(std::memory_order_acquire);",
                                   "const auto first = push_base_.load(std::memory_order_acquire);").replace(
             "const auto base = push_base_.load(std::memory_order_acquire);",
             "const auto base = first; const double pending = pending_push_.load(std::memory_order_acquire);")),
    ):
        result = run(work,(h,src),test)
        print(label,"exit",result.returncode,result.stdout)
        assert result.returncode == 42 and result.stdout.startswith("mismatch mask=")
    result = run(work,(h,cpp),test)
    result.check_returncode()
    print(result.stdout)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    with tempfile.TemporaryDirectory() as name:
        check(Path(sys.argv[1]),Path(name))
