"""Keep a provisional reserve for incomplete refills below the target queue."""
from hashlib import sha256
from pathlib import Path
import sys

import CheckArrival
import PacedField
from PalTiming import replace
import SupplyMatrix


def candidate(h, cpp, startup=False):
    h, cpp = SupplyMatrix.pinned(h, cpp, startup)
    cpp = replace(cpp, "pushed_ - back(6).pushed >= (now - back(6).wall) * kRate * kHealthy;",
                  "pushed_ - back(6).pushed + 1 >= (now - back(6).wall) * kRate;")
    cpp = replace(cpp, "actual >= Stretcher::lookahead() + Stretcher::kHop)))",
                  """actual + age*kRate >= 3*frames &&
                  actual >= Stretcher::lookahead() + Stretcher::kHop)))""")
    # A few new samples can make a delayed field look current. Preserve a
    # tenth of a block in the nominal cursor until the next request. The
    # ordinary preview path continues to play the original samples.
    h = replace(h, "    std::uint64_t quiet_head = 0;", """    std::uint64_t requested_head = 0;
    std::uint64_t quiet_head = 0;""")
    cpp = replace(cpp,"    quiet_head = delayed_head = 0;",
                  "    requested_head = quiet_head = delayed_head = 0;")
    cpp = replace(cpp,"            const bool start_copy =", """            const auto prior = stretcher_.requested_head;
            stretcher_.requested_head = head;
            if (prior && head > prior && head - prior < Stretcher::kHop && healthy &&
                config_.max_ratio > 5. && frames == 1024 && !stretcher_.stretching() &&
                tempo == 1. && age >= 0. && age < dt &&
                actual >= frames + Stretcher::lookahead() && actual < config_.target_ms * 48)
                tempo = .90;
            const bool start_copy =""")
    print("Partial reserve source",sha256((h+"\0"+cpp).encode()).hexdigest())
    return h,cpp


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host, suite = Path(sys.argv[1]), sys.argv[2]
    if suite=="paced":
        PacedField.check(host,candidate)
        print("Passed:",suite)
    else:
        CheckArrival.run(host,suite,candidate)
