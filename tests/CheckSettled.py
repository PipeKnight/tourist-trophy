"""Verify when playback can stop reserving two fields for an old gap."""
import hashlib
from pathlib import Path
import runpy
import sys
import tempfile
from unittest.mock import patch

import CheckFresh
import CheckRefill
import CheckReserve
import CheckSeven
from PalTiming import replace

original = CheckRefill.recovered


def settled(cpp, rule):
    guard = {"unity":"!stretcher_.stretching()", "near":"tempo() >= .90"}[rule]
    return replace(original(cpp), "const bool fresh = rate >= kHealthy",
                   f"const bool fresh = {guard} && rate >= kHealthy")


def compare(host, rule):
    pair = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    h, cpp = CheckReserve.candidate(*pair,True)
    revised = settled(cpp, rule)
    print(rule,"digest",hashlib.sha256((h+"\0"+revised).encode()).hexdigest())
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        tests = Path(__file__).parent
        CheckSeven.stage(tests,work,"DoublePause")
        # Record the first difference without discarding the failed fit.
        path = work/"DoublePause.cpp"
        path.write_text(replace(path.read_text(),"        matched +=", """
        if (!anti && !phase && ratio == 5)
            std::fprintf(stderr,"marker %d queue %.6f tempo %.6f expected %.1f\\n",
                         i,p.queued_ms(),p.tempo(),depths[i]/10.);
        matched +="""))
        verify = runpy.run_path(str(work/"DoublePause.py"))["verify"]
        baseline = verify(host,False)
        verify.__globals__["trial"] = lambda *_a,**_k: (h,revised)
        assert baseline == verify(host,True)
        print(rule,"70 identical paired-pause outcomes")
        CheckSeven.stage(tests,work,"PalTiming")
        compile_test = runpy.run_path(str(work/"PalTiming.py"))["compile_and_run"]
        failed = 0
        for warm in (32,64):
            for test in ("FirstRefill","PalRefill"):
                tables = []
                for label, inputs in (("stock",pair),(rule,("#define QA_PAIRED_PLAYBACK\n"+h,revised))):
                    folder = work/label
                    folder.mkdir(exist_ok=True)
                    for ext,text in zip(("hpp","cpp"),inputs):
                        (folder/("stretch."+ext)).write_text(text)
                    tables.append(compile_test(folder,label,test,warm))
                stock, after = tables
                assert stock.keys() == after.keys()
                issues = [k for k,v in after.items() if v[0] > stock[k][0] or v[1] > stock[k][1]
                          or v[2] < min(.999,stock[k][2]) or
                          (test == "PalRefill" and k[4] == 12 and v[4] != -1)]
                print(rule,warm,test,"regressions",len(issues),issues[:4])
                failed += len(issues)
        return failed


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host = Path(sys.argv[1])
    if sys.argv[2] == "trace":
        def trace(h, source, startup):
            h, source = CheckFresh.candidate(h,source,startup)
            return h, "#include <cstdio>\n"+replace(source,"    const double need = fresh ?",r"""
    if (fresh && now < 2.53)
        std::fprintf(stderr,"t %.6f queue %.6f gap %.6f tempo %.6f age %.6f stretching %d\n",
                     now,waiting_ms,gap,tempo(),now-last,stretcher_.stretching());
    const double need = fresh ?""")
        with patch.object(CheckReserve,"candidate",trace):
            sys.argv[2] = "DoublePause"
            runpy.run_module("CheckSeven",run_name="__main__")
    else:
        assert not compare(host,sys.argv[2])
