"""Replay the three setup reports from a completed sprite installation through the packaged installer."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch


def check(base, original, disc, program, fixed):
    assert app.valid(original) and app.program_in(original / "game") == program
    inputs = json.loads((original / "ready.json").read_bytes())
    libraries = sorted(k for k in inputs if k.startswith("vu/"))
    stages = ("warm.log", "motegi.log", "reload.log")
    reports = {name: (original / name).read_bytes() for name in stages}
    for name, report in reports.items():
        assert report.count(b"[ee] stopped after ") == 1
        assert re.findall(rb"^\[ee\] halted: ([^\r\n]+)", report, re.M) == [b"frame limit reached"]
    assert libraries and not list(original.rglob("*.ps2"))
    for fault in ("none", "halt", "duplicate"):
        for target in (stages if fault != "none" else (None,)):
            with tempfile.TemporaryDirectory(dir=base) as folder:
                work = Path(folder)
                args = SimpleNamespace(setup_dir=work, gt4=app.ROOT / "gt4", disc_tool=app.ROOT / app.TOOL,
                                       disc=disc, direct=False, jobs=1, api="software")
                calls = []
                remaining = libraries.copy()

                def copy_input(slot, name):
                    dest = slot / name
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(original / name, dest)
                    assert app.fingerprint(dest) == inputs[name]

                def compiled(src, gt4, slot, compiler, jobs):
                    # The actual reader ran. Only compilation and guest execution
                    # are replaced; the key, checks and publication are original.
                    assert (slot / "game" / program).read_bytes() == (original / "game" / program).read_bytes()
                    assert (slot / "game" / app.DEPENDENCIES).read_bytes() == (
                        original / "game" / app.DEPENDENCIES).read_bytes()
                    for name in inputs:
                        if not name.startswith("vu/") and name not in ("game/" + program, "game/" + app.DEPENDENCIES):
                            copy_input(slot, name)

                def guest(slot, cmd, log, requested, env, cwd, preparing):
                    assert preparing and requested == "software" and "--memcard" not in cmd
                    assert log.name == stages[len(calls)]
                    calls.append(log.name)
                    report = reports[log.name]
                    frames = cmd[cmd.index("--frames") + 1]
                    assert f"[ee] stopped after {frames} frames,".encode() in report
                    for _ in range(report.count(b"new vector programs compiled")):
                        copy_input(slot, remaining.pop(0))
                    if log.name == target:
                        if fault == "halt":
                            report = report.replace(b"[ee] halted: frame limit reached",
                                                    b"[ee] halted: missing code at 0x00000000 (ra 0x005048B4)")
                        else:
                            stop, = [line for line in report.splitlines() if line.startswith(b"[ee] stopped after ")]
                            report += b"\n" + stop + b"\n"
                    log.write_bytes(report)
                    return subprocess.CompletedProcess(cmd, 0)

                reject = fixed and target is not None
                with (patch.object(app.backend, "prepare", return_value=None),
                      patch.object(app, "compile_runner", compiled), patch.object(app, "run_guest", guest),
                      patch.object(app, "remember_api", wraps=app.remember_api) as remember,
                      patch.object(app, "publish", wraps=app.publish) as publish):
                    try:
                        slot, _ = app.setup_locked(args)
                    except RuntimeError as err:
                        assert reject and "halt" in str(err), err
                        assert calls == list(stages[:stages.index(target)+1])
                        assert [c.args[1].name for c in remember.call_args_list] == calls[:-1]
                        publish.assert_not_called()
                        assert not list(work.rglob("ready.*"))
                        args.direct = True
                        try:
                            app.setup_locked(args)
                        except RuntimeError as refusal:
                            assert "Setup missing or incomplete" in str(refusal)
                        else:
                            raise AssertionError("Direct launch accepted an interrupted installation")
                        publish.assert_not_called()
                        assert not list(work.rglob("ready.*"))
                    else:
                        assert not reject and calls == list(stages) and not remaining
                        assert [c.args[1].name for c in remember.call_args_list] == calls
                        publish.assert_called_once_with(slot)
                        assert app.valid(slot) and json.loads((slot / "ready.json").read_bytes()) == inputs
                print(program, fault, target, "refused before publication" if reject else "published")
    assert app.valid(original) and reports == {name: (original / name).read_bytes() for name in stages}


if __name__ == "__main__":
    assert __debug__ and sys.flags.isolated
    build = sys.argv[1]
    assert build in ("regional", "prior", "released")
    support, slot, disc, compiler = (Path(arg).resolve(strict=True) for arg in sys.argv[2:])
    sys.path.insert(0, str(support / "tools"))
    import desktop as app
    import probe
    assert app.ROOT == support and app.verify is probe.verify
    fixed = build in ("regional", "prior")
    assert app.fingerprint(Path(probe.__file__)) == (
        "1c7e219fe01280761f0bcfdcd8c933b27d6d7550312a484a3cac54f0cca4080c" if fixed else
        "883bbfcd92725133eb156e1a146bf57c74d67c86daa25e09ba83d6420f265e5f")
    os.environ["CXX"] = str(compiler)
    with tempfile.TemporaryDirectory(prefix="setup reports [test] ") as base:
        check(Path(base), slot, disc, app.program_in(slot / "game"), fixed)
