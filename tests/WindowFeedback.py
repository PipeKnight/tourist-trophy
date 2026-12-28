"""Use the period and shutdown expressions from the exact host sources."""
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from AccountingProgress import progress
from DeviceDepth import paired, at_step


def decisions(host):
    source = (host/"window.cpp").read_text()
    steer, = re.findall(r"^ +const double steer = (std::clamp\(.+\));$",source,re.M)
    period, = re.findall(r"^ +const auto period = (.+\(1\.0 \+ steer\)\));$",source,re.M)
    fade, = re.findall(r"shutdown_fade \|\| (g_pipe->queued_ms\(\) <= [^)]*)\)\)",source)
    assert "constexpr double kSteerMs = 90.0;" in source
    assert 'ps2::os::env("PS2_GS") == "cpu" ? 135.0 : 3.0 * kSteerMs' in source
    assert "while (g_pipe->queued_ms() > ceiling" in source
    assert "queued_ms() >= std::min(config_.pace_ms, 80.0)" in (host/"stretch.cpp").read_text()
    period = period.replace("(ps2::g_options.pal ? 50.0 : 60.0)", "rate")
    return f"""int period(double queue, double rate) {{
    constexpr double frequency=10000000., kSteerMs=90.;
    const double steer={steer};
    return {period};
}}
bool fade(double queue) {{
    constexpr int length=4096;
    return {fade};
}}
""".replace("g_pipe->queued_ms()", "queue")


def main(host):
    original = [(host/f"stretch.{s}").read_text() for s in ("hpp","cpp")]
    pair = at_step(*paired(*original))
    trial = progress(*pair)
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        for label,inputs,pin in (
                ("baseline",pair,"80245eadf918947337a304cd8fd73760b1634bf45881c8daf6c3625f99ddbfb0"),
                ("stretch",trial,"e5e8589b40a8f8294b131a08c73de0f060839151fda4b69c164b0efd29561a62")):
            assert sha256("\0".join(inputs).encode()).hexdigest()==pin
            for ext,text in zip(("hpp","cpp"),inputs,strict=True):
                if label=="baseline":
                    text=text.replace("ps2sound","baseline").replace('"stretch.hpp"','"baseline.hpp"')
                (work/f"{label}.{ext}").write_text(text)
        (work/"decisions.hpp").write_text(decisions(host))
        exe=work/"feedback"
        subprocess.run(["clang++","-ffp-contract=off","-std=c++20","-O2","-DNDEBUG","-pthread",
                        "-fsanitize=address,undefined","-fno-sanitize-recover=all","-I",work,
                        work/"baseline.cpp",work/"stretch.cpp",Path(__file__).with_suffix(".cpp"),
                        "-o",exe],check=True)
        subprocess.run([exe],check=True,timeout=30)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    main(Path(sys.argv[1]))
