"""Use the same temporary mixer in each pre-existing PAL regression suite."""
import hashlib
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

import LoadChange
import PalTiming
import RecoveryClock


def candidate(header, source, startup=False):
    assert startup
    h, cpp = LoadChange.trial(header, source, startup=True)
    cpp = LoadChange.adjust(cpp, "restart")
    assert cpp.count("if (recent > 1.1) observed = 1.;") == 1
    assert cpp.count("gap - (now - last)") == 1
    print("Restart source", hashlib.sha256((h+"\0"+cpp).encode()).hexdigest())
    return h, cpp


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host = Path(sys.argv[1])
    suite = sys.argv[2]
    with patch.object(PalTiming, "trial", candidate), patch.object(RecoveryClock, "trial", candidate):
        if suite == "RecoveryClock":
            data = RecoveryClock.simulate(host, "trial")
            for limit in (500,600,800):
                group = [v for k,v in data.items() if k[5] == limit]
                assert len(group) == 384
                print("Limit",limit,"clean",sum(not v[0] and not v[3] for v in group),
                      "worst",max(v[2] for v in group))
                if limit == 600:
                    assert not any(v[0] or v[1] or v[3] for v in group)
        elif suite == "PalTiming":
            for warm in (32,64):
                PalTiming.main(host,warm)
        else:
            assert suite in {"AudioLimits","DoublePause","Feedback","RefillBoundary","Transition","LongClock"}
            runpy.run_module(suite,run_name="__main__")
