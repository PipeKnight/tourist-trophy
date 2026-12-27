"""Use the smaller reserve only once WSOLA has stopped."""
import hashlib
from pathlib import Path
import sys
from unittest.mock import patch

import CheckFresh
import CheckRefill
import CheckReserve
import CheckSettled
import LoadChange
import RepeatedGap


def recovered(source):
    return CheckSettled.settled(source,"unity")


def candidate(h, cpp, startup=False):
    assert startup
    h, cpp = LoadChange.trial(h, cpp, startup=True)
    cpp = CheckFresh.adjust(cpp,"restart")
    digest = hashlib.sha256((h+"\0"+cpp).encode()).hexdigest()
    print("Unity source", digest)
    assert digest == "d2589191e52c6dba8d39acf5436f63aeaabf80de4623dc49ffb85ee3bd6c576f"
    return h, cpp


def repeated(host):
    files = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    stock = RepeatedGap.simulate(files,5)
    before = RepeatedGap.simulate(CheckReserve.candidate(*files,True),7)
    after = RepeatedGap.simulate(candidate(*files,True),7)
    assert (sum(v[0] for v in stock.values()),sum(v[1] for v in stock.values())) == (16,41984)
    for label,table in (("stock",stock), ("paired",before)):
        lost,slower = RepeatedGap.compare("unity vs "+label,table,after)
        assert not lost and not slower
    assert not any(v[0] or v[1] for v in after.values())
    print("All 3456 repeated interruptions passed")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host, suite = Path(sys.argv[1]), sys.argv[2]
    with patch.object(CheckRefill,"recovered",recovered), patch.object(CheckFresh,"candidate",candidate):
        if suite == "repeated":
            repeated(host)
        else:
            CheckFresh.run(host,suite)
