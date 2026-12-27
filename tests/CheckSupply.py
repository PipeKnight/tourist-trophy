"""Include pacing waits when checking how much audio actually arrived."""
from hashlib import sha256
from pathlib import Path
import sys

import CheckArrival
from PalTiming import replace


def candidate(h, cpp, startup=False):
    h, cpp = CheckArrival.candidate(h, cpp, startup)
    h = replace(h, "struct Mark {\n        double alive;", "struct Mark {\n        double alive, wall;")
    cpp = replace(cpp, "marks_[marks_next_] = {alive, pushed_};", "marks_[marks_next_] = {alive, now, pushed_};")
    # Keep the active-time estimator for normal playback. A producer which
    # waits after each field can look fast and still lose ground to the DAC.
    cpp = replace(cpp, "    bool regular = marks_count_ > 6;", """    bool regular = marks_count_ > 6 && now > back(6).wall &&
        pushed_ - back(6).pushed >= (now - back(6).wall) * kRate * kHealthy;""")
    print("Supply source",sha256((h+"\0"+cpp).encode()).hexdigest())
    return h,cpp


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    CheckArrival.run(Path(sys.argv[1]),sys.argv[2],candidate)
