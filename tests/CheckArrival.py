"""Spend the short reserve only once per completed input field."""
from hashlib import sha256
from pathlib import Path
import sys
from unittest.mock import patch

import CheckEdges
import CheckField
import CheckHop
import CompletedField
from PalTiming import replace


original = CheckField.candidate


def candidate(h, cpp, startup=False):
    h, cpp = original(h, cpp, startup)
    cpp = replace(cpp, "head && recent_head_.load(std::memory_order_acquire) == head",
                  "age < dt && head && recent_head_.load(std::memory_order_acquire) == head")
    digest = sha256((h+"\0"+cpp).encode()).hexdigest()
    print("Arrival source",digest)
    assert digest == "a5b63ea23d28955a17560d0d5f5ae093bde9d032de295628fc6e4aed6f00ebe1"
    return h,cpp


def run(host, suite, candidate):
    with patch.object(CheckHop,"candidate",candidate):
        if suite in ("complete","arriving"):
            CompletedField.check(host,candidate,arriving=suite=="arriving")
        elif suite == "partial":
            with patch.object(CheckField,"candidate",candidate):
                CheckField.partial(host)
        elif suite == "edges":
            CheckEdges.main(host)
        else:
            CheckHop.run(host,suite)
            return
    print("Passed:",suite)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    run(Path(sys.argv[1]),sys.argv[2],candidate)
