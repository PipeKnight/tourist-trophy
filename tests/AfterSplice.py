"""Can stable input cadence justify less reserve after playback has already slipped?"""
from hashlib import sha256
from pathlib import Path
import sys
from unittest.mock import patch

import DeadlineMatrix
import FieldCycle
import PacedField
from PalTiming import replace


def candidate(h,cpp,startup=False):
    h,cpp = FieldCycle.candidate(h,cpp,startup)
    assert sha256((h+"\0"+cpp).encode()).hexdigest()==(
        "7ac0c35f532a9c0d589d85435ffa319a677b41b40b675d6ccd2284fba2e2da28")
    # Remember a non-contiguous jump for the same duration as the gap
    # estimate. Exclude provisional copies (which did not play the jump).
    h = replace(h,"    bool preview = false;", """    std::uint64_t spliced_at = 0;
    bool preview = false;""")
    cpp = replace(cpp,"    requested_head = quiet_head = delayed_head = 0;",
                  "    spliced_at = requested_head = quiet_head = delayed_head = 0;")
    cpp = replace(cpp,"    if (best == cont_) {","""    if (best != cont_) spliced_at = head;
    if (best == cont_) {""")
    cpp = replace(cpp,"age < dt && head && recent_head_.load(std::memory_order_acquire) == head",
                  """age < dt && head && recent_head_.load(std::memory_order_acquire) == head &&
                 (!stretcher_.spliced_at || head >= stretcher_.spliced_at + kRate*kGapWindow)""")
    print("After splice",sha256((h+"\0"+cpp).encode()).hexdigest())
    return h,cpp


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host,suite = Path(sys.argv[1]),sys.argv[2]
    if suite=="transition":
        PacedField.check(host,candidate,periods=tuple((1024,n) for n in (17,15,16,18,19,20,21,22,23)))
    else:
        assert suite not in ("thread","state")
        with patch.object(DeadlineMatrix,"pinned",candidate):
            DeadlineMatrix.check(host,suite)
