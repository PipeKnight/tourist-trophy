"""Use the same pinned one-hop reserve in every virtual playback test."""
import hashlib
from pathlib import Path
import runpy
import sys
import tempfile
from unittest.mock import patch

import CheckPairs
import CheckQuiet
import CheckRefill
import CheckReserve
import CheckSeven
import CheckUnity
import LoadChange
import RepeatedGap
import SlowPause
import UnevenLoad
from PalTiming import replace


def candidate(h, cpp, startup=False):
    assert startup
    with patch.object(CheckRefill, "recovered", CheckUnity.recovered):
        h, cpp = CheckUnity.candidate(h, cpp, startup=True)
    h = replace(CheckQuiet.extra(h), "    std::atomic<bool> fast_start_", """    std::atomic<bool> recent_ok_{false};
    std::atomic<bool> fast_start_""")
    h = replace(h, "        fast_start_.store(false,", """        recent_ok_.store(false, std::memory_order_relaxed);
        fast_start_.store(false,""")
    cpp = CheckQuiet.variant(cpp, "hop")
    digest = hashlib.sha256((h+"\0"+cpp).encode()).hexdigest()
    print("Hop source", digest)
    assert digest == "9fd06638fff1090b1a6c26af573faceb82f8a9300c64a2d3feb149420712a78e"
    return h, cpp


def load(host, suite):
    # These four suites normally construct the header and implementation in
    # separate steps. Supply both together, before the diagnostic probes.
    module = {"uneven": UnevenLoad, "SlowPause": SlowPause}.get(suite, LoadChange)
    stock = [(host/("stretch."+s)).read_text() for s in ("hpp", "cpp")]
    pair = candidate(*stock, startup=True)
    adjust = module.adjust
    seen = []

    def prepared(header, source, *, startup):
        # CheckUnity also uses LoadChange.trial. Re-entering the generator
        # inside the patched module would recursively call this same hook.
        assert startup and [header, source] == stock
        return pair

    def checked(source, policy):
        if policy == "stock":
            assert source == stock[1]
            return adjust(source, policy)
        assert policy == "restart" and source == pair[1]
        seen.append(policy)
        return source

    with patch.object(module, "trial", prepared), patch.object(module, "adjust", checked):
        if suite == "uneven":
            with patch.object(module, "paired", lambda source: source):
                CheckReserve.uneven(host)
        elif suite == "SlowPause":
            before = module.simulate(host, "stock", 5)
            after = module.simulate(host, "restart", 7)
            assert not module.compare("hop vs stock", before, after)
        else:
            CheckPairs.check_load(host, suite == "Steer7", 7)
    assert seen == ["restart"]


def jitter(host):
    stock = [(host/("stretch."+s)).read_text() for s in ("hpp", "cpp")]
    with patch.object(CheckRefill, "recovered", CheckUnity.recovered):
        unity = CheckUnity.candidate(*stock, startup=True)
    hop = candidate(*stock, startup=True)
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        CheckSeven.stage(Path(__file__).parent, work, "PalTiming")
        for warm in (32, 64):
            for nearby in (False, True):
                tables = []
                for label, (h, cpp) in (("stock", stock), ("unity", unity), ("hop", hop)):
                    (work/"stretch.hpp").write_text(("" if label == "stock" else "#define QA_PAIRED_PLAYBACK\n")+h)
                    (work/"stretch.cpp").write_text(cpp)
                    table = CheckQuiet.jitter(work, nearby=nearby, warm=warm)
                    print(label, warm, len(table), "exact", sum(v[0]<0 for v in table.values()),
                          "peak end queue", max(v[2] for v in table.values()))
                    tables.append(table)
                for control in tables[:2]:
                    assert control.keys() == table.keys()
                    failures = [(k, control[k], v) for k,v in table.items() if
                                (v[0]>=0 and control[k][0]<0) or v[1]<min(.999,control[k][1])]
                    assert not failures, (len(failures), failures[:5])


def run(host, suite):
    paired = CheckReserve.candidate
    with patch.object(CheckReserve, "candidate", candidate):
        if suite == "repeated":
            # Keep the older paired control separate from the new candidate.
            files = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
            after = RepeatedGap.simulate(candidate(*files, True), 7)
            with patch.object(CheckRefill, "recovered", CheckUnity.recovered):
                unity = CheckUnity.candidate(*files, True)
            for label, pair, limit in (("stock", files, 5), ("paired", paired(*files, True), 7),
                                       ("unity", unity, 7)):
                before = RepeatedGap.simulate(pair, limit)
                if label == "stock":
                    assert (sum(v[0] for v in before.values()),sum(v[1] for v in before.values())) == (16,41984)
                lost, slower = RepeatedGap.compare("hop vs "+label, before, after)
                assert not lost and not slower
            assert len(after) == 3456 and not any(v[0] or v[1] for v in after.values())
        elif suite == "clocks":
            CheckReserve.clocks(host)
        elif suite in ("uneven", "SlowPause", "Fixed7", "Steer7"):
            load(host, suite)
        elif suite == "jitter":
            jitter(host)
        else:
            runpy.run_module("CheckSeven", run_name="__main__")
    print("Passed:", suite)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    run(Path(sys.argv[1]),sys.argv[2])
