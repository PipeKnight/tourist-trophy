"""Use the intended 1x playback settings in the existing virtual device tests."""
from pathlib import Path
import runpy
import shutil
import sys
import tempfile
from unittest.mock import patch

import CheckReserve
import PalTiming
from PalTiming import replace


def seven(header, source, startup=False):
    header, source = CheckReserve.candidate(header, source, startup)
    # The candidate hash is checked before defining this test-only switch.
    # Stock and trial use the same test translation unit.
    return "#define QA_PAIRED_PLAYBACK\n"+header, source


def stage(tests, work, suite):
    fixture = (tests/"PalTiming.cpp").read_text()
    fixture = replace(fixture, "struct Test {", """#ifdef QA_PAIRED_PLAYBACK
constexpr double playback_limit = 7.;
#else
constexpr double playback_limit = 5.;
#endif
struct Test {""")
    fixture = replace(fixture, "double limit = 5)", "double limit = playback_limit)")
    (work/"PalTiming.cpp").write_text(fixture)
    if suite == "PalTiming":
        shutil.copyfile(tests/"Test-AudioResume.cpp", work/"Test-AudioResume.cpp")
        # Both refill suites originally hard-coded the stock 1/5 minimum.
        # FirstRefill is extracted from history inside compile_and_run.
        check = "s.slowest >= .2"
        bound = "s.slowest >= 1./playback_limit"
        (work/"PalRefill.cpp").write_text(replace((tests/"PalRefill.cpp").read_text(), check, bound))
        script = replace((tests/"PalTiming.py").read_text(), "    subprocess.run([\"clang++\",",
                         f"        src.write_text(replace(src.read_text(), {check!r}, {bound!r}))\n"
                         '    subprocess.run(["clang++",')
        (work/"PalTiming.py").write_text(script)
        return
    cpp = (tests/(suite+".cpp")).read_text()
    script = (tests/(suite+".py")).read_text()
    if suite == "RefillBoundary":
        cpp = replace(cpp, "s.slowest >= .2", "s.slowest >= 1./playback_limit")
    if suite in ("DoublePause", "AudioLimits"):
        # Compare the same set of explicit limits on both versions.
        cpp = replace(cpp, "{5.,5.25,5.5,6.,8.}", "{5.,5.25,5.5,7.,8.}")
    if suite == "AudioLimits":
        script = replace(script, "(5, 5.25, 5.5, 6, 8)", "(5, 5.25, 5.5, 7, 8)")
        assert cpp.count("    SoundPipe pipe;") == 2
        cpp = cpp.replace("    SoundPipe pipe;", """    SoundPipe pipe(PipeConfig{true,playback_limit});
    if (playback_limit > 5) pipe.enable_scale_recovery();""")
        # Keep the explicit zero, unity and 2x tests independent.
        cpp = replace(cpp, "limit ? double(limit) : 5.});",
                      """limit == 5 ? playback_limit : limit ? double(limit) : 5.});
    if (limit == 5 && playback_limit > 5) pipe.enable_scale_recovery();""")
    (work/(suite+".cpp")).write_text(cpp)
    (work/(suite+".py")).write_text(script)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host, suite = Path(sys.argv[1]), sys.argv[2]
    assert suite in {"PalTiming", "AudioLimits", "Transition", "RefillBoundary",
                     "DoublePause", "Feedback", "LongClock"}
    tests = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as directory, patch.object(PalTiming, "trial", seven):
        work = Path(directory)
        stage(tests, work, suite)
        print("Default virtual playback: stock 5, paired 7 with scale recovery")
        if suite == "PalTiming":
            run = runpy.run_path(str(work/"PalTiming.py"))["main"]
            run.__globals__["trial"] = seven
            for warm in (32, 64):
                run(host, warm)
        else:
            runpy.run_path(str(work/(suite+".py")), run_name="__main__")
