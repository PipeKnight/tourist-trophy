"""Distinguish a late request from a shrinking supply in the temporary mixer."""
from hashlib import sha256
from pathlib import Path
import sys

import CheckArrival
import PacedField
from PalTiming import replace
import SupplyMatrix


def candidate(h, cpp, startup=False):
    h, cpp = SupplyMatrix.pinned(h, cpp, startup)
    # Six complete PAL fields can meet the 98% active estimator while
    # falling behind the device every time. Allow one tick of clock noise.
    h = replace(h, "    std::atomic<std::uint64_t> recent_head_", """    std::atomic<bool> falling_{false};
    std::atomic<std::uint64_t> recent_head_""")
    h = replace(h, "        recent_head_.store(0,", """        falling_.store(false, std::memory_order_relaxed);
        recent_head_.store(0,""")
    cpp = replace(cpp, """    bool regular = marks_count_ > 6 && now > back(6).wall &&
        pushed_ - back(6).pushed >= (now - back(6).wall) * kRate * kHealthy;""", """
    bool falling = marks_count_ > 6;
    for (int i = 0; falling && i < 6; ++i) {
        falling &= back(i).pushed - back(i+1).pushed + 1 <
                   (back(i).wall - back(i+1).wall) * kRate;
    }
    falling_.store(falling, std::memory_order_relaxed);
    bool regular = marks_count_ > 6 && now > back(6).wall &&
        pushed_ - back(6).pushed + 1 >= (now - back(6).wall) * kRate;""")
    # A full target at the end of one late request cannot establish
    # recovery if six successive fields have all lost ground.
    cpp = replace(cpp, "!stretcher_.stretching() && (refilled ||",
                  "!stretcher_.stretching() && ((refilled && !falling_.load(std::memory_order_relaxed)) ||")
    # Correct for the request's phase within a field, while still requiring
    # the complete search window and one hop to be present in the ring.
    cpp = replace(cpp, "actual >= Stretcher::lookahead() + Stretcher::kHop)))",
                  """actual + age*kRate >= 3*frames &&
                  actual >= Stretcher::lookahead() + Stretcher::kHop)))""")
    print("Phase source",sha256((h+"\0"+cpp).encode()).hexdigest())
    return h,cpp


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host, suite = Path(sys.argv[1]), sys.argv[2]
    if suite == "paced":
        PacedField.check(host,candidate)
        print("Passed:",suite)
    else:
        CheckArrival.run(host,suite,candidate)
