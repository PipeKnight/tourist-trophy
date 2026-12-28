"""Verify that wall-time production kept up over the gap history, including pacing waits."""
from hashlib import sha256
from pathlib import Path
import sys
from unittest.mock import patch

import DeadlineMatrix
import PacedField
from PalTiming import replace
import PushBoundary
import SupplyClock
import SupplyState


def unpaired(h,cpp,startup=False):
    h,cpp = SupplyClock.candidate(h,cpp,startup)
    # A recent run of even fields can hide a sustained deficit. Check
    # every longer interval still inside the gap window. Compare against
    # absolute deadlines, keeping the inclusive rounding allowance.
    cpp = replace(cpp,"    recent_head_.store(regular ? pushed_ : 0, std::memory_order_release);",
                  """    for (std::size_t k = 7; regular && k < marks_count_; ++k) {
        const auto& mark = back(k);
        if (now > mark.wall + kGapWindow) break;
        regular &= now > mark.wall &&
            now <= mark.wall + (pushed_ - mark.pushed + 1) / double(kRate);
    }
    recent_head_.store(regular ? pushed_ : 0, std::memory_order_release);""")
    return h,cpp


def candidate(h,cpp,startup=False):
    pair = PushBoundary.paired(*unpaired(h,cpp,startup))
    digest = sha256("\0".join(pair).encode()).hexdigest()
    print("Wall-time reserve",digest)
    return pair


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host,suite = Path(sys.argv[1]),sys.argv[2]
    if suite=="state":
        assert not SupplyClock.run(host,candidate)
        SupplyState.check(host,candidate,partial_reserve=True)
    elif suite=="transition":
        PacedField.check(host,candidate,periods=tuple((1024,n) for n in range(29,38)))
    elif suite=="earlier":
        PacedField.check(host,candidate,periods=tuple((1024,n) for n in range(15,24)))
    else:
        assert suite!="thread"
        with patch.object(DeadlineMatrix,"pinned",candidate):
            DeadlineMatrix.check(host,suite)
