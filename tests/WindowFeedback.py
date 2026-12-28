"""Use the period and shutdown expressions from the exact host sources."""
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from AccountingProgress import progress
from DeviceDepth import paired, at_step


def decisions(host, separate=False):
    source = (host/"window.cpp").read_text()
    mixer = (host/"stretch.cpp").read_text()
    if separate:
        assert source.count("g_pipe->pacing_ms()")==6
        assert source.count("g_pipe->queued_ms()")==1
        assert "return g_pipe ? g_pipe->queued_ms() : 0.0;" in source
        assert "queued_ms()" not in mixer and mixer.count("pacing_ms()")==1
        source=source.replace("pacing_ms()", "queued_ms()")
        mixer=mixer.replace("pacing_ms()", "queued_ms()")
    steer, = re.findall(r"^ +const double steer = (std::clamp\(.+\));$",source,re.M)
    period, = re.findall(r"^ +const auto period = (.+\(1\.0 \+ steer\)\));$",source,re.M)
    fade, = re.findall(r"shutdown_fade \|\| (g_pipe->queued_ms\(\) <= [^)]*)\)\)",source)
    assert "constexpr double kSteerMs = 90.0;" in source
    assert 'ps2::os::env("PS2_GS") == "cpu" ? 135.0 : 3.0 * kSteerMs' in source
    assert "while (g_pipe->queued_ms() > ceiling" in source
    assert "queued_ms() >= std::min(config_.pace_ms, 80.0)" in mixer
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
        work = Path(name)/"host"
        work.mkdir()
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
        flags=["clang++","-ffp-contract=off","-std=c++20","-O2","-DNDEBUG","-pthread",
               "-fsanitize=address,undefined","-fno-sanitize-recover=all","-I",work,
               work/"stretch.cpp","-o",exe]
        def run(*options):
            subprocess.run([*flags,*options],check=True)
            subprocess.run([exe],check=True,timeout=240)
        test = Path(__file__).with_suffix(".cpp")
        run(work/"baseline.cpp",test)
        if "--separate" not in sys.argv[2:]:
            return
        commit = "55c9f296016e9aa469567ad216823b7995f6500a"
        def read(path):
            return subprocess.check_output(["git","show",commit+":"+path])
        patch=read("patches/audio-pacing.patch")
        assert sha256(patch).hexdigest()=="7a04fc46346ca4391ca72ac8fc540a5bb17a76e374c71096d9f2a115127d3192"
        assert read("patches/order.txt").splitlines()[78:]==[b"audio-progress.patch",b"audio-pacing.patch"]
        (work/"window.cpp").write_bytes((host/"window.cpp").read_bytes())
        files=[work/f for f in ("stretch.hpp","stretch.cpp","window.cpp")]
        before=[p.read_bytes() for p in files]
        subprocess.run(["git","apply","--no-index"],input=patch,cwd=work.parent,check=True)
        assert decisions(work,True)==decisions(host)
        print("Pacing pair",sha256(b"\0".join(p.read_bytes() for p in files[:2])).hexdigest())
        print("Pacing window",sha256(files[2].read_bytes()).hexdigest())
        run("-DPRESERVE_PACING",work/"baseline.cpp",test)
        resume=work/"Test-AudioResume.cpp"
        resume.write_bytes(read("tests/Test-AudioResume.cpp"))
        run(resume)
        # Compare the unclamped pacing position with the 77th patch at every step.
        for ext,text in zip(("hpp","cpp"),paired(*original),strict=True):
            (work/f"baseline.{ext}").write_text(
                text.replace("ps2sound","baseline").replace('"stretch.hpp"','"baseline.hpp"'))
        run("-DCUMULATIVE_USAGE","-DPRESERVE_PACING",work/"baseline.cpp",test.with_name("DeviceDepth.cpp"))
        subprocess.run(["git","apply","--reverse","--no-index"],input=patch,cwd=work.parent,check=True)
        assert [p.read_bytes() for p in files]==before
        print("All three sources restored byte for byte",commit)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    main(Path(sys.argv[1]))
