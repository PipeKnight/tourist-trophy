"""Compare the reserve at the last complete field and at the device request."""
from hashlib import sha256
from pathlib import Path
import sys
from unittest.mock import patch

import DeadlineMatrix
import InspectDeadline
import PacedField
from PalTiming import replace

base = DeadlineMatrix.pinned


def candidate(h, cpp, startup=False):
    h, cpp = base(h, cpp, startup)
    # Project back to the last producer mark only until another PAL field
    # is due. At the mark leave a block and a hop beyond the search window.
    # At the request itself the search window and hop must already exist.
    cpp = replace(cpp, "actual + age*kRate >= 3*frames &&",
                  """now < request_stamp_ + 1./50 &&
                  now >= request_stamp_ + (frames + Stretcher::lookahead() + Stretcher::kHop - actual)/kRate &&""")
    print("Field reserve", sha256((h+"\0"+cpp).encode()).hexdigest())
    return h, cpp


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host, suite = Path(sys.argv[1]), sys.argv[2]
    if suite == "focus":
        with patch.object(InspectDeadline, "guarded", candidate):
            InspectDeadline.check(host)
    elif suite == "transition":
        PacedField.check(host, candidate, periods=tuple((1024,n) for n in (17,15,16,18,19)))
    else:
        assert suite not in ("thread","state")
        with patch.object(DeadlineMatrix, "pinned", candidate):
            DeadlineMatrix.check(host, suite)
