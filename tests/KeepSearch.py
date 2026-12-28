"""Use recent field timing to permit a direct copy without cancelling a slowdown."""
from hashlib import sha256
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

import CheckRefill
import CheckUnity
import DeadlineMatrix
import InspectDeadline
import PacedField
from PalTiming import replace
import PlainPlayback
import PreviewTrace
import PushBoundary
import ThreadBoundary


def unpaired(h, cpp, startup=False):
    h, cpp = PlainPlayback.unpaired(h, cpp, startup)
    assert sha256("\0".join(PushBoundary.paired(h, cpp)).encode()).hexdigest() == (
        "2be7981620789fd7b16e55fa20166ca006fbac78dbd1a6f791c005261cf3225a")
    # Allow a contiguous block when the recent input permits it. Leave the
    # search speed alone until the physical refill reaches the target.
    cpp = replace(cpp, """            if (frames == 1024 && !stretcher_.stretching() && (refilled ||
                (regular_copy && actual >= frames + Stretcher::lookahead())))""",
                  "            if (frames == 1024 && !stretcher_.stretching() && refilled)")
    return h, cpp


def candidate(h, cpp, startup=False):
    pair = PushBoundary.paired(*unpaired(h, cpp, startup))
    print("Retained search", sha256("\0".join(pair).encode()).hexdigest())
    return pair


def reproduce(host):
    stock = [(host/f"stretch.{s}").read_text() for s in ("hpp","cpp")]
    with patch.object(CheckRefill, "recovered", CheckUnity.recovered):
        unity = CheckUnity.candidate(*stock, True)
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        # Both copy variants have the saved-speed member exposed by the plain probe.
        def trace(label, pair):
            return PreviewTrace.simulate(work, label, pair, interruption=True)
        control, a = trace("unity", unity)
        old, b = trace("plain", PlainPlayback.candidate(*stock, True))
        revised = candidate(*stock, True)
        new, c = trace("plain", revised)
        assert a[:8] == b[:8] == c[:8]
        assert a[12] == 0 and b[12] == 3072 and old[39][5] == 1.
        assert [x[:2] for x in control] == [x[:2] for x in old] == [x[:2] for x in new]
        for i in (39,40,41,42,51,52,53,54):
            print(i, "unity, plain, revised: choice, speed, nominal reserve, parked speed, silence",
                  *[row[4:6]+row[14:17] for row in (control[i],old[i],new[i])])
        assert new[39][4] == control[39][4] == .954365
        assert abs(new[42][14]-control[42][14]) < 1e-6
        assert c[11:13] == (0,0) and c[14] == 1.
        before = PreviewTrace.simulate(work, "plain", PlainPlayback.candidate(*stock, True))
        after = PreviewTrace.simulate(work, "retained", revised)
        for i,(left,right) in enumerate(zip(before,after,strict=True)):
            assert [v[:2] for v in left] == [v[:2] for v in right]
            assert (work/f"plain-{i}.pcm").read_bytes() == (work/f"retained-{i}.pcm").read_bytes()
            assert right[-17][5] == right[-1][5] == 1.
            print("Exact short trace", i, right[-17][5], right[-1][5])


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host, suite = Path(sys.argv[1]), sys.argv[2]
    if suite == "reproduce":
        reproduce(host)
    elif suite == "focus":
        with patch.object(InspectDeadline, "guarded", candidate):
            InspectDeadline.check(host)
    elif suite in ("early","late"):
        start = 15 if suite == "early" else 29
        PacedField.check(host, candidate, periods=tuple((1024,n) for n in range(start,start+9)))
    elif suite == "thread":
        stock = [(host/f"stretch.{s}").read_text() for s in ("hpp","cpp")]
        digest = sha256("\0".join(candidate(*stock, True)).encode()).hexdigest()
        with tempfile.TemporaryDirectory() as name, patch.dict(ThreadBoundary.hashes, retained=digest):
            work = Path(name)
            ThreadBoundary.stage(work)
            ThreadBoundary.build(work, "retained", unpaired(*stock, True), 7)
    else:
        with patch.object(DeadlineMatrix, "pinned", candidate):
            DeadlineMatrix.check(host, suite)
