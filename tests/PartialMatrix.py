"""Extend the partial refill tests to reset, clock and production changes."""
from hashlib import sha256
from pathlib import Path
import sys

import CheckArrival
import CheckPartialReserve
import PacedField
import SupplyState


def pinned(h, cpp, startup=False):
    pair = CheckPartialReserve.candidate(h,cpp,startup)
    assert sha256("\0".join(pair).encode()).hexdigest()==(
        "f8cd8ffc18cd780711497326cb22ef1d14e68e97f42b249fa453c3535d9a5e5a")
    return pair


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host, suite = Path(sys.argv[1]), sys.argv[2]
    if suite=="state":
        SupplyState.check(host,pinned,partial_reserve=True)
        print("Passed:",suite)
    elif suite=="nearby":
        PacedField.check(host,pinned,periods=((960,0),(961,0),(962,0),(1024,8),(1024,9)))
        print("Passed:",suite)
    elif suite=="paced":
        PacedField.check(host,pinned)
        print("Passed:",suite)
    else:
        CheckArrival.run(host,suite,pinned)
