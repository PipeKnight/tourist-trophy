"""Verify the recovery guard with the actual trial settings, including the 7x reserve."""
import hashlib
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

import CheckPairs
import CheckRefill
import CheckReserve
import LoadChange
import SlowPause
import UnevenLoad


def adjust(cpp, policy):
    source = CheckPairs.adjust(cpp, policy)
    return CheckRefill.recovered(source) if policy == "restart" else source


def candidate(h, cpp, startup=False):
    assert startup
    h, cpp = LoadChange.trial(h, cpp, startup=True)
    cpp = adjust(cpp, "restart")
    digest = hashlib.sha256((h+"\0"+cpp).encode()).hexdigest()
    print("Refill source", digest)
    assert digest == "95858d08a39309b0bbdfb2a50e842cf9bc72154fb4cc45189ecfd22e99c0aed1"
    return h, cpp


def run(host, suite):
    with patch.object(CheckReserve, "candidate", candidate):
        if suite == "clocks":
            CheckReserve.clocks(host)
        elif suite == "uneven":
            def paired(cpp):
                return CheckRefill.recovered(CheckPairs.paired(cpp))
            with patch.object(UnevenLoad, "paired", paired):
                CheckReserve.uneven(host)
        elif suite in ("SlowPause", "Steer7", "Fixed7"):
            candidate(*[(host/("stretch."+s)).read_text() for s in ("hpp","cpp")], startup=True)
            if suite == "SlowPause":
                with patch.object(SlowPause, "adjust", adjust):
                    stock = SlowPause.simulate(host, "stock", 5)
                    test = SlowPause.simulate(host, "restart", 7)
                    assert not SlowPause.compare("fresh vs stock", stock, test)
            else:
                with patch.object(LoadChange, "adjust", adjust):
                    CheckPairs.check_load(host, suite == "Steer7", 7)
        else:
            runpy.run_module("CheckSeven", run_name="__main__")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    run(Path(sys.argv[1]), sys.argv[2])
