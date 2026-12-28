"""Compare device callbacks before, within and after a producer write."""
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

import CheckRefill
import CheckUnity
from PalTiming import replace
import SupplyMatrix


def simulate(label, pair, limit, *, after_head=False):
    header, cpp = pair
    hook = "    head_.store(head + n, std::memory_order_release);"
    sample = "    ::before_publish();"
    cpp = "void before_publish();\n"+replace(cpp,hook,"\n".join(
        (hook,sample) if after_head else (sample,hook)))
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        (work/"stretch.hpp").write_text(header)
        (work/"stretch.cpp").write_text(cpp)
        exe = work/("probe.exe" if sys.platform=="win32" else "probe")
        subprocess.run(["clang++","-ffp-contract=off","-std=c++20","-O3","-DNDEBUG",
                        f"-DTEST_LIMIT={limit}",f"-DAFTER_HEAD={int(after_head)}","-I",work,work/"stretch.cpp",
                        Path(__file__).with_suffix(".cpp"),"-o",exe],check=True)
        rows = subprocess.check_output([exe],text=True,timeout=180).splitlines()
    tables = [{},{},{}]
    for row in rows:
        items = row.split()
        key = tuple(map(int,items[:7]))
        table = tables[int(items[7])]
        assert len(items)==15 and key not in table
        table[key] = tuple(map(float,items[8:]))
    before, mid, after = tables
    assert len(before)==1296 and before.keys()==mid.keys()==after.keys()
    ref = after if after_head else before
    assert all(v[0]==ref[k][0] and abs(after[k][0]-before[k][0]-32)<1e-5 for k,v in mid.items())
    assert any(v[1]!=before[k][1] for k,v in after.items())
    changed = [k for k,v in mid.items() if v!=ref[k]]
    losses = [k for k in changed if mid[k][4]>ref[k][4]]
    pcm = [k for k in changed if mid[k][5]>=0 and ref[k][5]<0]
    print(label, len(before), "equal-depth callback pairs; different",len(changed),
          "more silence",len(losses),"lost exact PCM",len(pcm))
    for keys in (changed,losses,pcm):
        if keys:
            k = keys[0]
            print(k,"before",before[k],"during",mid[k],"after",after[k])
    return tables


def paired(header, source):
    # One producer: the new time belongs to the first head past push_base_.
    # If the producer stops on either side of the release, a callback can
    # still finish without waiting for it. Never mark dropped input fresh.
    header = replace(header, "    // emulation thread only", """    std::atomic<std::uint64_t> push_base_{0};
    std::atomic<double> pending_push_{-1.0};
    double request_stamp_ = -1.0;  // device thread only

    // emulation thread only""")
    source = replace(source, "    last_push_.store(now, std::memory_order_relaxed);\n","")
    source = replace(source, "    const std::size_t took = stretcher_.push(lr, frames);",
                     """    push_base_.store(pushed_, std::memory_order_release);
    pending_push_.store(now, std::memory_order_release);
    const std::size_t took = stretcher_.push(lr, frames);
    if (took) last_push_.store(now, std::memory_order_release);""")
    source = replace(source, "    const double waiting_ms = stretcher_.waiting() / (kRate / 1000.0);",
                     """    // Retry only on forward progress. This consumer is the only
    // thread that can free more room in the ring.
    std::uint64_t request_head;
    do {
        request_head = stretcher_.head();
        const double pending = pending_push_.load(std::memory_order_acquire);
        const auto base = push_base_.load(std::memory_order_acquire);
        request_stamp_ = request_head > base ? pending : last_push_.load(std::memory_order_acquire);
    } while (request_head != stretcher_.head());
    const double waiting_ms = (double(request_head) - stretcher_.position()) / (kRate / 1000.0);""")
    assert "last_push_.load(std::memory_order_relaxed)" in source
    source = source.replace("last_push_.load(std::memory_order_relaxed)","request_stamp_")
    source = source.replace("const auto head = stretcher_.head();","const auto head = request_head;")
    source = source.replace("stretcher_.plain_waiting()", "(double(request_head) - stretcher_.copied)")
    return header,source


def check(host):
    stock = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    with patch.object(CheckRefill,"recovered",CheckUnity.recovered):
        unity = CheckUnity.candidate(*stock, True)
    supply = SupplyMatrix.pinned(*stock, True)
    for label,pair,limit in (("stock",stock,5),("unity",unity,7),("supply",supply,7)):
        # A plain move reverses the split: after head publication the
        # device can now see the new data with an obsolete timestamp.
        h,cpp = pair
        store = "    last_push_.store(now, std::memory_order_relaxed);"
        cpp = replace(cpp,store,"")
        cpp = replace(cpp,"    pushed_ += took;",
                      "    if (took) last_push_.store(now, std::memory_order_release);\n    pushed_ += took;")
        before,mid,after = simulate(label+" moved post-head",(h,cpp),limit,after_head=True)
        assert after!=mid
        revised = paired(*pair)
        for side in (False,True):
            start,inside,end = simulate(label+(" paired post-head" if side else " paired pre-head"),
                                        revised,limit,after_head=side)
            assert start==before and end==after and inside==(end if side else start)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    check(Path(sys.argv[1]))
