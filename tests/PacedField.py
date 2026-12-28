"""Use a fixed device clock across a rate change, then interrupt the producer."""
from pathlib import Path
import sys
from unittest.mock import patch

import CheckRefill
import CheckUnity
import PartialField
import SupplyMatrix


def check(host, candidate, *, periods=((979,0),(980,0),(1024,5),(1024,6),(1024,7))):
    stock = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    with patch.object(CheckRefill,"recovered",CheckUnity.recovered):
        unity = CheckUnity.candidate(*stock, True)
    trial = candidate(*stock, True)
    failures = {}
    for paced in periods:
        print("Producer interval and number of final real-time fields",paced)
        controls = {"stock":PartialField.simulate("stock",stock,5,paced=paced),
                    "unity":PartialField.simulate("unity",unity,7,paced=paced)}
        after = PartialField.simulate("trial",trial,7,paced=paced)
        failures[paced] = PartialField.compare(after,controls)
    print("Regression counts",failures)
    assert not any(failures.values())


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    check(Path(sys.argv[1]),SupplyMatrix.pinned)
