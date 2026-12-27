"""Use the tested supply source on all three platforms, before adding probes."""
from hashlib import sha256
from pathlib import Path
import sys

import CheckArrival
import CheckSupply
import SupplyState


def pinned(h, cpp, startup=False):
    pair = CheckSupply.candidate(h, cpp, startup)
    assert sha256("\0".join(pair).encode()).hexdigest() == (
        "434c172ece4f8ee039c5553794aad07554f20e64fe6dde3cec25eb5a01826d71")
    return pair


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host, suite = Path(sys.argv[1]), sys.argv[2]
    if suite == "state":
        SupplyState.check(host,pinned)
        print("Passed:",suite)
    else:
        CheckArrival.run(host,suite,pinned)
