"""Reproduce the loss on changing from 1024 to 960 ticks, for both prelude lengths."""
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

import CheckRefill
import CheckUnity
import FieldCycle
import FieldReserve
import InspectSupply


cases = (
    (1024,17,60,10,4736,959,960,224),
    (1024,17,42,21,3712,959,960,224),
    (1024,17,60,10,3712,959,128,150),
    (1024,17,60,10,3712,959,480,224),
    (1024,15,24,21,4096,1,128,224),
    (1024,15,24,23,4096,1,128,224),
)


def age(k, tick):
    interval,last,fields,_,_,_,batch,pause = k
    change = interval*(fields-last)
    start = change + last*960
    resume = start + 48*pause + (960 if batch == 960 else 0)
    if tick < change:
        return tick % interval
    if tick < start:
        return (tick-change) % 960
    if tick < resume:
        return tick-start
    return (tick-resume) % 960


def check(host):
    stock = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    with patch.object(CheckRefill,"recovered",CheckUnity.recovered):
        unity = CheckUnity.candidate(*stock, True)
    cycle = FieldCycle.candidate(*stock, True)
    reserve = FieldReserve.candidate(*stock, True)
    for warm in (32,64):
        with tempfile.TemporaryDirectory() as name, patch.object(InspectSupply,"cases",cases):
            def trace(pair, label="supply"):
                return InspectSupply.inspect(Path(name),label,pair,warm=warm)
            control = trace(unity,"unity")
            trials = {"cycle":trace(cycle),"reserve":trace(reserve)}
        for label,table in trials.items():
            for j,k in enumerate(cases):
                left, before = control[k]
                right, after = table[k]
                if label == "cycle" and j == (0 if warm==32 else 1):
                    assert (before[4],after[4]) == ((5120,5632) if warm==32 else (0,2560))
                if label == "reserve" and j == 4:
                    assert (before[4],after[4]) == (0,3072)
                assert [v[:2] for v in left] == [v[:2] for v in right]
                if after[4] <= before[4]:
                    continue
                first = next(i for i,(a,b) in enumerate(zip(left,right)) if a[7]!=b[7])
                print("case",label,warm,k,"first difference",first,"silence",before[4],after[4])
                print("index, tick, age; each: queue, audible, rate, gap, request, tempo, regular, silence, mismatch")
                for i,(a,b) in enumerate(zip(left,right)):
                    if first-1 <= i <= first+3 or b[9] != right[i-1][9] and not right[i-1][9]:
                        print(i,int(a[0]),age(k,int(a[0])),a[2:],b[2:])


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    check(Path(sys.argv[1]))
