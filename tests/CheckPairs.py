"""Recheck the three-pair estimator and isolate low-depth pauses on a virtual device."""
from collections import Counter
import hashlib
import math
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


def starvation(k, limit):
    """Test the queue prediction only for the phase with a second full-speed block."""
    hz, speed, phase, depth, pause, paired_pause, anti = k
    if phase != 1 or depth != 3712 or pause != 225:
        return 0
    # At tick 1025 the 22 ms late-push threshold has not yet been reached.
    # Other tested phases already cross it and can enter WSOLA sooner.
    assert 1024+phase < 22*48 < 2048+phase
    head = 128*1024 + depth
    cursor = float(128*1024 + 2048)
    end = pause*48 + (5526 if paired_pause else 0)
    tempo = 1./limit
    missing = 0
    for t in range(2048+phase,end,1024):
        if paired_pause and t == 6145:
            head += 48000//hz
        # A fresh field at 5526 restores the normal 5x floor for two
        # requests. The target rises with the existing 150 ms smoothing.
        if paired_pause and 5526 < t < 5526+1920:
            tempo += (.2-tempo)*(1-math.exp(-1024/7200))
        else:
            tempo = 1./limit
        for _ in range(2):
            if math.floor(cursor)-640 > head-1024:
                missing += 512
            else:
                cursor += 512*tempo
    if missing:
        t += 1024
        interval = round(48000/speed)
        while head-cursor + (1+(t-end)//interval)*(48000//hz) < 2400:
            missing += 1024
            t += 1024
    return missing


def check_load(host, steer, limit):
    stock = LoadChange.simulate(host, "stock", 5, steer)
    data = LoadChange.simulate(host, "restart", limit, steer)
    worse = LoadChange.compare(f"pairs {limit} vs stock 5", stock, data)
    dry = {k:v[:4] for k,v in data.items() if v[2]}
    print("Dry: phase, depth, pause, paired, missing", Counter((*k[2:6],v[3]) for k,v in dry.items()))
    print("Over 120 ms at end: hz, speed, pause, paired",
          Counter((*k[:2],*k[4:6]) for k,v in data.items() if v[9] > 120))
    for k in sorted(dry)[:4]:
        print("dry", k, dry[k])
    predicted = {}
    for k in data:
        missing = starvation(k, limit)
        if missing:
            predicted[k] = (1, missing, 1, missing)
    print("Predicted",len(predicted),"dry events,",sum(v[3] for v in predicted.values()),"missing frames")
    print("Unexplained", [(k, v, predicted.get(k)) for k,v in dry.items() if predicted.get(k) != v][:8])
    assert predicted == dry
    assert (len(dry), sum(v[3] for v in dry.values())) == ((32,118784) if limit == 6 else (0,0))
    assert not worse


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
        if suite in ("Steer","Fixed","Steer7","Fixed7"):
            check_load(host, suite.startswith("Steer"), 7 if suite.endswith("7") else 6)
        elif suite == "SlowPause":
            before = SlowPause.simulate(host, "stock", 5)
            after = SlowPause.simulate(host, "restart", 7)
            assert not SlowPause.compare("pairs vs stock", before, after)
        else:
            runpy.run_module("CheckRestart", run_name="__main__")
