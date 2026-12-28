"""Use the same pinned supply deadline and request snapshot in every test."""
from hashlib import sha256
import inspect
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

import CheckArrival
import CheckHop
import CheckQuiet
import PacedField
import PushBoundary
import SupplyClock
import SupplyState
import ThreadBoundary

digest = "f4ef83a74b67876e4f8f2c3249205c8ec4a374d25fa1c961c14185bbf0644d89"


def pinned(h, cpp, startup=False):
    pair = PushBoundary.paired(*SupplyClock.candidate(h, cpp, startup))
    actual = sha256("\0".join(pair).encode()).hexdigest()
    print("Paired deadline",actual)
    assert actual==digest
    return pair


def check(host, suite):
    if suite=="thread":
        stock = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
        with tempfile.TemporaryDirectory() as name, patch.dict(ThreadBoundary.hashes,deadline=digest):
            work = Path(name)
            ThreadBoundary.stage(work)
            ThreadBoundary.build(work,"deadline",SupplyClock.candidate(*stock,True),7)
    elif suite=="state":
        assert not SupplyClock.run(host,pinned)
        SupplyState.check(host,pinned,partial_reserve=True)
    elif suite=="nearby":
        PacedField.check(host,pinned,periods=((960,0),(961,0),(962,0),(1024,8),(1024,9)))
    elif suite=="paced":
        PacedField.check(host,pinned)
    elif suite=="longer":
        # Preserve the frozen generator used by the private control builds.
        src = CheckQuiet.replace(inspect.getsource(CheckQuiet.jitter),
                                 "t < rate+delay;", "t < rate+delay+16*block;")
        ns = vars(CheckQuiet).copy()
        exec(compile(src,"extended jitter","exec"),ns)
        with patch.object(CheckHop,"candidate",pinned), patch.object(
                CheckQuiet,"jitter",ns["jitter"]):
            CheckHop.jitter(host)
    else:
        CheckArrival.run(host,suite,pinned)
        return
    print("Passed:",suite)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    check(Path(sys.argv[1]),sys.argv[2])
