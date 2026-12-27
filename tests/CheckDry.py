"""Predict every failed first refill using the nominal cursor and search bounds."""
from collections import Counter
import math
from pathlib import Path
import runpy
import sys
import tempfile
from unittest.mock import patch

import CheckRefill
import CheckSeven
import CheckUnity
from PalTiming import replace


def predict(key, warm, limit):
    _,gap,depth,partial,pause,spacing = key
    head = warm*1024+depth
    cursor = float(warm*1024)
    last, speed = 0,1.
    end = (49+pause)*48
    next_field = end
    dry = None
    missing = 0
    t = 48
    while True:
        if t >= 49*48 and not last:
            head += partial
            last = 49*48
        while next_field <= t:
            head += 960-partial if next_field == end and partial < 960 else 960
            last = next_field
            next_field += 960
            gap = max(gap,pause+int(partial < 960))
        q = head-cursor
        if dry is not None:
            if q >= 2400:
                return missing,dry,t-end
            missing += 1024
        elif t >= end+2048:
            # Two device blocks after production resumes. The actual mixer
            # continues for a full second and must report no later losses.
            return 0,None,None
        else:
            age = t-last
            overdue = age > min(1920,max(1056,gap*48+96)) and q < 3840
            stall = overdue and age >= 1536
            available = q-1856
            request = min(1.,available/min(1920,gap*48))
            if overdue:
                request = min(request,available/(14400 if stall else 4800))
            request = max(request,1./limit if stall else .2)
            if gap <= 20 and speed == 1 and age < 1920 and q > 2688:
                request = 1.
            if speed < request:
                tau = 1440 if request == 1. and q >= 2880 else 7200
                speed += (request-speed)*(1-math.exp(-(spacing if t < end+1024 else 1024)/tau))
            else:
                speed = request
            if speed > .995:
                speed = 1.
            for hop in range(2):
                if math.floor(cursor)-640 > head-1024:
                    dry = (t-end,hop)
                    missing += (2-hop)*512
                    break
                cursor += 512*speed
        t += spacing if t < end else 1024
        assert t < end+48000


def instrument(work):
    # Read the public counters immediately after each request. Preserve the
    # original one-second run, tap checks and final totals.
    runner = work/"PalTiming.py"
    script = runner.read_text()
    hook = '''        body = replace(src.read_text(), "    Test x(", """
    int start = -99999, first_hop = -1, resumed = -99999;
    Test x(""")
        body = replace(body, "        x.render(t);", """
        const auto before = x.pipe.stats().silence;
        x.render(t);
        const auto silent = x.pipe.stats().silence - before;
        if (silent) {
            require(resumed == -99999, "second outage");
            if (first_hop == -1) {
                require(silent == 512 || silent == 1024, "incomplete hop");
                start = t-second;
                first_hop = silent == 512;
            } else require(silent == 1024, "incomplete restart");
        } else if (first_hop != -1 && resumed == -99999) {
            resumed = t-second;
        }""")
        body = replace(body, "%.3f %.3f", "%.3f %.3f %d %d %d")
        src.write_text(replace(body, "x.pipe.queued_ms());", "x.pipe.queued_ms(), start, first_hop, resumed);"))
'''
    marker = '    subprocess.run(["clang++",'
    script = replace(script,marker,hook+marker)
    script = replace(script, "float(r[9])) for r in rows}",
                     "float(r[9]), tuple(map(int,r[10:]))) for r in rows}")
    runner.write_text(script)
    return runpy.run_path(str(runner))["compile_and_run"]


def verify(host):
    pair = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    with patch.object(CheckRefill,"recovered",CheckUnity.recovered):
        trial = CheckUnity.candidate(*pair,True)
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        CheckSeven.stage(Path(__file__).parent,work,"PalTiming")
        compile_test = instrument(work)
        for warm in (32,64):
            for limit,inputs in ((5,pair),(7,trial)):
                folder = work/f"{warm}-{limit}"
                folder.mkdir()
                h,cpp = inputs
                if limit == 7:
                    h = "#define QA_PAIRED_PLAYBACK\n"+h
                (folder/"stretch.hpp").write_text(h)
                (folder/"stretch.cpp").write_text(cpp)
                actual = compile_test(folder,str(limit),"FirstRefill",warm)
                guessed = {k:predict(k,warm,limit) for k in actual}
                errors = []
                for k,(lost,at,restart) in guessed.items():
                    times = (*at,restart) if at else (-99999,-1,-99999)
                    if actual[k][:2] != (int(at is not None),lost) or actual[k][4] != times:
                        errors.append(k)
                dry = {k:at[0] for k,(lost,at,_) in guessed.items() if lost}
                print(warm,limit,"by pause",Counter(k[4] for k in dry),
                      "by depth",Counter(k[2] for k in dry),
                      "starting at or after producer resumes",sum(t >= 0 for t in dry.values()))
                print("Disagreements",len(errors),[(k,guessed[k],actual[k]) for k in errors[:5]])
                assert not errors
                expected = (244,1148928) if limit == 5 else (56,244736)
                assert (len(dry),sum(v[0] for v in guessed.values())) == expected
                if limit == 7:
                    assert {k[4] for k in dry} == {224}
                    assert Counter(k[2] for k in dry) == {3712:34,4096:12,5120:10}
    print("Dry counts, exact silence, first missing hop and restart matched for all 7200 cases")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    verify(Path(sys.argv[1]))
