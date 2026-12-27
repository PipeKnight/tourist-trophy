"""Recheck the three-pair estimator and isolate low-depth pauses on a virtual device."""
from collections import Counter
import hashlib
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

import LoadChange
import SlowPause
from UnevenLoad import paired

original = LoadChange.adjust


def adjust(source, policy):
    cpp = original(source, policy)
    if policy == "restart":
        cpp = paired(cpp)
    return cpp


def check_load(host, steer):
    stock = LoadChange.simulate(host, "stock", 5, steer)
    data = LoadChange.simulate(host, "restart", 6, steer)
    worse = LoadChange.compare("pairs 6 vs stock 5", stock, data)
    dry = {k:v[:4] for k,v in data.items() if v[2]}
    print("Dry: phase, depth, pause, paired, missing", Counter((*k[2:6],v[3]) for k,v in dry.items()))
    print("Over 120 ms at end: hz, speed, pause, paired",
          Counter((*k[:2],*k[4:6]) for k,v in data.items() if v[9] > 120))
    for k in sorted(dry)[:4]:
        print("dry", k, dry[k])
    assert not worse
    # For 3712 input frames, the first two requests play 2048 at unity.
    # A WSOLA step needs floor(nom)-640 <= head-1024, i.e. at most
    # 1280 further frames of nominal progress before starting that step.
    # Count the steps and the subsequent requests waiting for restart.
    predicted = {}
    for k in data:
        hz, speed, phase, depth, pause, paired_pause, anti = k
        if paired_pause or depth != 3712 or pause != 225:
            continue
        ticks = list(range(phase, 225*48, 1024))
        assert ticks[1] < 1920 <= ticks[2]
        cursor = 128*1024 + 2048.
        head = 128*1024 + depth
        hops = 0
        while int(cursor)-640 <= head-1024:
            hops += 1
            cursor += 512/6
        assert hops == 16
        if 2 + hops//2 >= len(ticks):
            continue
        missing = 1024*(len(ticks)-2)-hops*512
        t = ticks[-1]+1024
        interval = round(48000/speed)
        while head-cursor + (1+(t-225*48)//interval)*(48000//hz) < 2400:
            missing += 1024
            t += 1024
        predicted[k] = (1, missing, 1, missing)
    print("Predicted",len(predicted),"dry events,",sum(v[3] for v in predicted.values()),"missing frames")
    print("Unexplained", [(k, v, predicted.get(k)) for k,v in dry.items() if predicted.get(k) != v][:8])
    assert predicted == dry


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host = Path(sys.argv[1])
    suite = sys.argv[2]
    h, cpp = LoadChange.trial(*[(host/("stretch."+s)).read_text() for s in ("hpp","cpp")], startup=True)
    source = adjust(cpp, "restart")
    assert source.count("const double dt2 = back(i).alive - back(i+2).alive;") == 1
    print("Pairs source", hashlib.sha256((h+"\0"+source).encode()).hexdigest())
    with patch.object(LoadChange,"adjust",adjust), patch.object(SlowPause,"adjust",adjust):
        if suite in ("Steer","Fixed"):
            check_load(host, suite == "Steer")
        elif suite == "SlowPause":
            before = SlowPause.simulate(host, "stock", 5)
            after = SlowPause.simulate(host, "restart", 6)
            assert not SlowPause.compare("pairs vs stock", before, after)
        else:
            runpy.run_module("CheckRestart", run_name="__main__")
