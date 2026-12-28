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
    for suffix,text in zip(("hpp","cpp"),pair,strict=True):
        (folder/("stretch."+suffix)).write_text(text)
    exe = folder/"probe"
    subprocess.run(["clang++","-ffp-contract=off","-std=c++20","-O2","-DNDEBUG","-pthread",
                    "-fsanitize=address,undefined","-fno-sanitize-recover=all","-I",folder,
                    folder/"stretch.cpp",Path(__file__).with_suffix(".cpp"),"-o",exe],check=True)
    rows = subprocess.check_output([exe],text=True,timeout=60).splitlines()
    changes = []
    assert len(rows)==40
    for line in rows:
        reset,prefix,size,taken,mismatch = map(int,line.split())
        keep = 0 if reset or label!="retain" else min(prefix,640)
        assert taken==131072-8192-keep
        if mismatch>=0:
            assert not reset
            changes.append((prefix,size,mismatch))
    print(label,"mismatches",len(changes),changes)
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
        assert old and old==paired and not new
        AcceptedAudio.test(work,"retain",(h,revised),None)
