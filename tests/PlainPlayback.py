"""Use the contiguous read cursor for pacing; keep a separate emergency search position."""
from hashlib import sha256
from pathlib import Path
import sys
from unittest.mock import patch

import DeadlineMatrix
import InspectDeadline
import PacedField
from PalTiming import replace
import PreviewReserve
import PushBoundary


def unpaired(h, cpp, startup=False):
    h, cpp = PreviewReserve.unpaired(h, cpp, startup)
    # For a full block of plain sound the producer needs the actual queue
    # and normal pace limit. Retain the search window until the next request.
    h = replace(h, "    bool preview = false;", """    double reserve_speed = 1.;
    void park(double speed) {
        reserve_speed = speed;
        read_ = copied;
        preview = stretching_ = false;
    }
    double resume(double speed) {
        if (reserve_speed == 1.) return speed;
        preview = stretching_ = true;
        const double saved = reserve_speed;
        reserve_speed = 1.;
        return saved;
    }
    bool preview = false;""")
    cpp = replace(cpp, "    requested_head = quiet_head = delayed_head = 0;",
                  "    reserve_speed = 1.;\n    requested_head = quiet_head = delayed_head = 0;")
    cpp = replace(cpp, "    const double waiting_ms = stretcher_.waiting() / (kRate / 1000.0);",
                  """    const double prior_speed = stretcher_.resume(tempo_.load(std::memory_order_relaxed));
    const double waiting_ms = stretcher_.waiting() / (kRate / 1000.0);""")
    cpp = replace(cpp, "            const double before = tempo_.load(std::memory_order_relaxed);",
                  "            const double before = prior_speed;")
    cpp = replace(cpp, "            made = stretcher_.pull(out, frames, tempo);",
                  """            const auto plain_start = double(head) - actual;
            made = stretcher_.pull(out, frames, tempo);
            if (regular_copy && stretcher_.preview && made == frames &&
                stretcher_.copied == plain_start + frames) {
                stretcher_.park(tempo);
                tempo = 1.;
                capped = false;
            }""")
    return h,cpp


def candidate(h, cpp, startup=False):
    pair = PushBoundary.paired(*unpaired(h, cpp, startup))
    print("Plain playback",sha256("\0".join(pair).encode()).hexdigest())
    return pair


if __name__=="__main__":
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
