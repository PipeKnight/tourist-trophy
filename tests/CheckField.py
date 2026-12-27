"""Use the last completed field's sample count when trusting the fast cadence."""
from hashlib import sha256
from pathlib import Path
import sys
from unittest.mock import patch

import CheckEdges
import CheckHop
import CheckRefill
import CheckUnity
import PartialField
from PalTiming import replace

original = CheckHop.candidate


def candidate(h, cpp, startup=False):
    h, cpp = original(h, cpp, startup)
    # This count is monotonic. A new batch invalidates the last marker
    # even when the device reads between the first push and the next frame.
    h = replace(h, "std::atomic<bool> recent_ok_{false};", "std::atomic<std::uint64_t> recent_head_{0};")
    h = replace(h, "recent_ok_.store(false,", "recent_head_.store(0,")
    cpp = replace(cpp, "recent_ok_.store(regular, std::memory_order_relaxed);",
                  "recent_head_.store(regular ? pushed_ : 0, std::memory_order_release);")
    cpp = replace(cpp, "recent_ok_.load(std::memory_order_relaxed)",
                  "head && recent_head_.load(std::memory_order_acquire) == head")
    cpp = replace(cpp, "    preview = false;\n    copied = -1;", """    quiet_head = delayed_head = 0;
    quiet_last = -1.;
    preview = false;
    copied = -1;""")
    digest = sha256((h+"\0"+cpp).encode()).hexdigest()
    print("Field source",digest)
    assert digest == "983dfd1c91503b4ed2d4b55992c3c1330d30a838523ee4855d304967c1fd426e"
    return h,cpp


def partial(host):
    stock = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    with patch.object(CheckRefill,"recovered",CheckUnity.recovered):
        unity = CheckUnity.candidate(*stock, True)
    hop = original(*stock, True)
    field = candidate(*stock, True)
    controls = {"stock":PartialField.simulate("stock",stock,5),
                "unity":PartialField.simulate("unity",unity,7)}
    before = PartialField.simulate("hop",hop,7)
    assert sum(v[3] for k,v in before.items() if k[-1]==150)==144
    assert PartialField.compare(before,controls) == 512
    after = PartialField.simulate("field",field,7)
    assert not PartialField.compare(after,controls)
    assert not any(v[3] for k,v in after.items() if k[-1]<=150)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host = Path(sys.argv[1])
    suite = sys.argv[2] if len(sys.argv)>2 else "partial"
    if suite == "partial":
        partial(host)
        print("Passed:",suite)
    else:
        with patch.object(CheckHop,"candidate",candidate):
            if suite == "edges":
                CheckEdges.main(host)
                print("Passed:",suite)
            else:
                CheckHop.run(host,suite)
