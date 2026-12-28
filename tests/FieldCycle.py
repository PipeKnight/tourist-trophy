"""Verify a full PAL/device phase cycle before releasing a low reserve."""
from hashlib import sha256
from pathlib import Path
import sys
from unittest.mock import patch

import DeadlineMatrix
import InspectDeadline
import PacedField
from PalTiming import replace

previous = DeadlineMatrix.pinned


def candidate(h,cpp,startup=False):
    h,cpp = previous(h,cpp,startup)
    # 16 PAL fields of 960 samples occupy exactly 15 device requests.
    # The last six still have to be regular in active and wall time.
    # Compare over the whole cycle to detect a recent rate transition.
    cpp = replace(cpp,"    bool regular = marks_count_ > 6 && now > back(6).wall &&",
                  """    bool regular = marks_count_ > 16 && now > back(16).wall &&
        now <= back(16).wall + (pushed_ - back(16).pushed + 1) / double(kRate) &&
        now > back(6).wall &&""")
    print("Field cycle",sha256((h+"\0"+cpp).encode()).hexdigest())
    return h,cpp


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host = Path(sys.argv[1])
    suite = sys.argv[2]
    if suite=="focus":
        with patch.object(InspectDeadline,"guarded",candidate):
            InspectDeadline.check(host)
    elif suite=="transition":
        PacedField.check(host,candidate,periods=tuple((1024,n) for n in (8,9,15,16,17)))
    else:
        assert suite not in ("state","thread")
        with patch.object(DeadlineMatrix,"pinned",candidate):
            DeadlineMatrix.check(host,suite)
