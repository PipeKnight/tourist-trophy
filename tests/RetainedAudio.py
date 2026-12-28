"""Verify that unrelated far-future audio cannot change a WSOLA search."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile

import AcceptedAudio
from PalTiming import replace
import PushBoundary


def compare(folder, label, pair):
    print(label,sha256("\0".join(pair).encode()).hexdigest())
    h,cpp = pair
    h = replace(h,"const { return ring_[","""const {
        if (frame < 0 || std::uint64_t(frame) >= head() || head()-frame > kCapacity) ++expired_reads;
        return ring_[""")
    h = "#include <atomic>\ninline thread_local unsigned long long expired_reads = 0;\n"+h
    for suffix,text in zip(("hpp","cpp"),(h,cpp),strict=True):
        (folder/("stretch."+suffix)).write_text(text)
    exe = folder/"probe"
    subprocess.run(["clang++","-ffp-contract=off","-std=c++20","-O2","-DNDEBUG","-pthread",
                    "-fsanitize=address,undefined","-fno-sanitize-recover=all","-I",folder,
                    folder/"stretch.cpp",Path(__file__).with_suffix(".cpp"),"-o",exe],check=True)
    rows = subprocess.check_output([exe],text=True,timeout=60).splitlines()
    changes = []
    assert len(rows)==48
    for line in rows[:40]:
        reset,prefix,size,taken,mismatch = map(int,line.split())
        keep = 0 if reset or label in ("stock","paired") else min(prefix,640)
        assert taken==131072-8192-keep
        if mismatch>=0:
            assert not reset
            changes.append((prefix,size,mismatch))
    print(label,"mismatches",len(changes),changes)
    for row in rows[40:]:
        print(label,row)
        key,step,first,expired = row.split()
        assert key=="alternate"
        if label=="history":
            assert first=="-1" and expired=="0"
    return changes


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host = Path(sys.argv[1])
    h,cpp = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    revised = replace(cpp,"    std::int64_t keep = read_;",
                      """    // A plain copy can enter the search on the next request.
    std::int64_t keep = std::max(earliest_, read_ - kSeek);""")
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        old = compare(work,"stock",(h,cpp))
        paired = compare(work,"paired",PushBoundary.paired(h,cpp))
        new = compare(work,"retain",PushBoundary.paired(h,revised))
        # A step at the left search boundary can put the next continuation
        # 128 frames behind the old nominal position. Preserve enough for
        # a switch back to direct copying followed by a fresh search.
        history = replace(revised,
            "    if (stretching_) keep = std::min<std::int64_t>(cont_, static_cast<std::int64_t>(std::floor(nom_)) - kSeek - 8);",
            """    if (stretching_) {
        const auto nom = static_cast<std::int64_t>(std::floor(nom_));
        keep = std::max(earliest_, std::min(cont_, nom - kSeek + kHop) - kSeek);
    }""")
        assert not compare(work,"history",PushBoundary.paired(h,history))
        assert old and old==paired and not new
        AcceptedAudio.test(work,"retain",(h,revised),None)
        AcceptedAudio.test(work,"history",(h,history),None)
