"""Play contiguous samples at low depth while retaining the WSOLA fallback cursor."""
from hashlib import sha256
from pathlib import Path
import sys
from unittest.mock import patch

import DeadlineMatrix
import InspectDeadline
import PacedField
from PalTiming import replace
import PushBoundary
import SupplyClock


def unpaired(h, cpp, startup=False):
    h, cpp = SupplyClock.candidate(h, cpp, startup)
    # Do not let a wall-clock estimate discard part of the backup search
    # window. We can still copy a block if a whole hop remains for a splice.
    cpp = replace(cpp, """            if (frames == 1024 && !stretcher_.stretching() && (refilled ||
                (config_.max_ratio > 5. && age < dt && head && recent_head_.load(std::memory_order_acquire) == head &&
                 rate_.load(std::memory_order_relaxed) >= kHealthy && age >= 0. && age < .022 &&
                 actual + age*kRate >= 3*frames &&
                  actual >= Stretcher::lookahead() + Stretcher::kHop)))""",
                  """            const bool regular_copy = config_.max_ratio > 5. && age < dt && head &&
                recent_head_.load(std::memory_order_acquire) == head &&
                rate_.load(std::memory_order_relaxed) >= kHealthy && age >= 0. && age < .022 &&
                actual + age*kRate >= 3*frames &&
                actual >= Stretcher::lookahead() + Stretcher::kHop;
            if (frames == 1024 && !stretcher_.stretching() && (refilled ||
                (regular_copy && actual >= frames + Stretcher::lookahead())))""")
    cpp = replace(cpp, "(pending || start_copy) && actual >= frames + Stretcher::lookahead();",
                  "(pending || start_copy) && (regular_copy || actual >= frames + Stretcher::lookahead());")
    return h, cpp


def candidate(h, cpp, startup=False):
    pair = PushBoundary.paired(*unpaired(h, cpp, startup))
    print("Preview reserve", sha256("\0".join(pair).encode()).hexdigest())
    return pair


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host, suite = Path(sys.argv[1]), sys.argv[2]
    if suite == "focus":
        with patch.object(InspectDeadline, "guarded", candidate):
            InspectDeadline.check(host)
    elif suite in ("early", "late"):
        start = 15 if suite == "early" else 29
        PacedField.check(host, candidate, periods=tuple((1024,n) for n in range(start,start+9)))
    else:
        assert suite != "thread"
        with patch.object(DeadlineMatrix, "pinned", candidate):
            DeadlineMatrix.check(host, suite)
