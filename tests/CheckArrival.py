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
    print("Arrival source",sha256((h+"\0"+cpp).encode()).hexdigest())
    return h,cpp


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host, suite = Path(sys.argv[1]),sys.argv[2]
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
            sys.exit(0)
    print("Passed:",suite)
