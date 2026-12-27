"""Vary the next request around each guard after a complete field."""
from pathlib import Path
import sys
from unittest.mock import patch

import CheckField
import CheckRefill
import CheckUnity
import PartialField


def check(host, candidate, *, arriving=False):
    stock = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    with patch.object(CheckRefill,"recovered",CheckUnity.recovered):
        unity = CheckUnity.candidate(*stock, True)
    options = dict(complete=not arriving, arriving=arriving)
    controls = {"stock":PartialField.simulate("stock",stock,5,**options),
                "unity":PartialField.simulate("unity",unity,7,**options)}
    after = PartialField.simulate("trial",candidate(*stock,True),7,**options)
    assert not PartialField.compare(after, controls)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    check(Path(sys.argv[1]), CheckField.candidate)
