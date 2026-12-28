"""Reproduce the two short queues after eight and nine regular fields."""
from hashlib import sha256
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

import CheckRefill
import CheckUnity
import DeadlineMatrix
import InspectSupply
from PalTiming import replace


def guarded(h, cpp, startup=False):
    h,cpp = DeadlineMatrix.pinned(h,cpp,startup)
    # One period from the last push to this request can inflate the
    # projected depth. Even at full speed a completed PAL field only
    # replaces 960 of the 1024 frames requested. Leave one whole device
    # block plus one hop in the real queue after playing a plain block.
    cpp = replace(cpp,"actual >= Stretcher::lookahead() + Stretcher::kHop)))",
                  "actual >= 2*frames + Stretcher::kHop)))")
    print("Physical reserve",sha256((h+"\0"+cpp).encode()).hexdigest())
    return h,cpp


def check(host):
    stock = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    with patch.object(CheckRefill,"recovered",CheckUnity.recovered):
        unity = CheckUnity.candidate(*stock, True)
    cases = [(1024,n,24,10,3712,384,b,p) for n in (8,9)
             for b in (128,480,960) for p in (0,150,224)]
    with tempfile.TemporaryDirectory() as name, patch.object(InspectSupply,"cases",cases):
        def experiment(pair):
            return InspectSupply.inspect(Path(name),"supply",pair)
        control = InspectSupply.inspect(Path(name),"unity",unity)
        before = experiment(DeadlineMatrix.pinned(*stock,True))
        after = experiment(guarded(*stock,True))
    for k in cases:
        rows = [r[k][0] for r in (control,before,after)]
        assert all([r[:2] for r in group]==[r[:2] for r in rows[0]] for group in rows)
        print("Case",k,"unity, deadline, guarded silence and first mismatch:",
              *(r[k][1][4:6] for r in (control,before,after)))
        if k[-2:] == (128,150):
            print("request tick, queued, audible, rate, gap, request, tempo, regular, silence, mismatch")
            for i,(a,b,c) in enumerate(zip(*rows,strict=True)):
                if 20<=i<=25:
                    print(i,int(a[0]),a[2:],b[2:],c[2:])
            assert control[k][1][4]==0 and before[k][1][4]==(2560 if k[1]==8 else 1536)
        assert after[k][1][4]<=control[k][1][4]
        assert after[k][1][5]<0 or control[k][1][5]>=0


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    check(Path(sys.argv[1]))
