"""Use a real setup.lock in another process. Accelerate only the waiter's clock."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import ModuleType, SimpleNamespace

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, os.environ.get("TT_LOCK_TOOLS", str(root / "tools")))
import desktop


def owner(path):
    with desktop.locked(path):
        slot = path / ("1a" * 10)
        slot.mkdir()
        (slot / "warm.log").write_bytes(b"old")
        print("locked", flush=True)
        for line in sys.stdin:
            action = line.strip()
            if action == "release":
                return
            if action == "publish":
                (slot / "ready.json").write_bytes(b"{}")
                print(action, flush=True)
                continue
            target = {"object": "vu/work-1/unit.o", "library": "vu/12345678-batch.dll",
                      "other": "build/runner.o"}.get(action)
            if target is None:
                assert action in ("warm", "motegi", "reload", "play")
                target = action + ".log"
            (slot / target).parent.mkdir(parents=True, exist_ok=True)
            with (slot / target).open("ab") as log:
                log.write(b"more\n")
            print(action, flush=True)


def compete(module, events, expected):
    published = any(event == "publish" for _, event in events)
    with tempfile.TemporaryDirectory(prefix="TT [lock] ") as folder:
        base = Path(folder)
        with subprocess.Popen([sys.executable, "-uB", __file__, folder], text=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
            try:
                assert child.stdout.readline().strip() == "locked"
                clock = 0

                def advance(delay):
                    nonlocal clock
                    assert delay == 0.5 and events and child.poll() is None
                    clock, action = events.pop(0)
                    if action == "interrupt":
                        child.kill()
                        assert child.wait(timeout=10) != 0
                    elif action:
                        print(action, file=child.stdin, flush=True)
                        if action == "release":
                            assert child.wait(timeout=10) == 0
                        else:
                            assert child.stdout.readline().strip() == action

                real = module.time
                module.time = SimpleNamespace(monotonic=lambda: clock, sleep=advance)
                try:
                    with module.locked(base):
                        assert child.poll() is not None
                        outcome = "entered"
                except TimeoutError:
                    assert child.poll() is None
                    outcome = "timeout"
                finally:
                    module.time = real
                print(module.__name__, outcome, clock, "virtual seconds; owner", child.pid)
                assert (outcome, clock) == expected
            finally:
                if child.poll() is None:
                    child.kill()
                child.wait(timeout=10)
        with module.locked(base):
            assert len(list(base.rglob("ready.json"))) == int(published) and not list(base.rglob("*.ps2"))


def packaged():
    digest = hashlib.sha256(Path(desktop.__file__).read_bytes()).hexdigest()
    previous = digest == "c34235fbb15595d984155e2fa2877c8bfb35cba66d1682612f1ecf3ba65c7a85"
    assert previous or digest == "d77c1e29e7093277d0c14ed2075217b153615905b3d95a8b432c0d87dc973fd0"
    assert Path(desktop.__file__).parent == Path(os.environ["TT_LOCK_TOOLS"])
    print("Embedded desktop.py", digest)
    for action in ("object", "library"):
        print("VU activity:", action)
        compete(desktop, [(1800, action), (1801, "release")],
                ("timeout", 1800) if previous else ("entered", 1801))
        compete(desktop, [(600, "publish"), (1800, action)], ("timeout", 1800))
    compete(desktop, [(1800, "other")], ("timeout", 1800))
    compete(desktop, [(1800, "play")], ("timeout", 1800))
    if not previous:
        compete(desktop, [(1800, "object"), (5400, None)], ("timeout", 5400))
        compete(desktop, [(1800, "object"), (5400, "object"), (9000, "library"),
                          (10800, "library")], ("timeout", 10800))
        compete(desktop, [(1800, "object"), (1801, "interrupt")], ("entered", 1801))
    print("Packaged lock cases passed:", 6 if previous else 9)


def main():
    # Both versions use the current imports, real msvcrt and the same owner.
    baseline = ModuleType("baseline")
    baseline.__file__ = desktop.__file__
    old = "60aed528f9996455a41713e55b9884684697ebfb"
    new = "6cbf91bd756eb8de6d4e83645fbccb729dc8ad5d"
    for version in (old, new):
        code = subprocess.check_output(["git", "show", version + ":tools/desktop.py"], cwd=root)
        print(version, "desktop.py", hashlib.sha256(code).hexdigest())
        if version == old:
            exec(compile(code, "baseline/desktop.py", "exec"), baseline.__dict__)
        else:
            assert Path(desktop.__file__).read_text(encoding="utf-8") == code.decode("utf-8")
    slow = [(1204, "motegi"), (1800, None), (3304, "reload"), (3305, "release")]
    compete(baseline, slow.copy(), ("timeout", 1800))
    compete(desktop, slow.copy(), ("entered", 3305))
    compete(desktop, [(1800, "play")], ("timeout", 1800))
    compete(desktop, [(1800, "warm"), (5400, None)], ("timeout", 5400))
    compete(desktop, [(1800, "warm"), (5400, "motegi"), (9000, "reload"), (10800, "reload")], ("timeout", 10800))
    compete(desktop, [(1800, "warm"), (1801, "interrupt")], ("entered", 1801))
    print("Six real byte locks reacquired after owner exit. Only waiter clocks accelerated.")


if __name__ == "__main__":
    if not __debug__ or os.name != "nt":
        raise SystemExit("Require Windows Python with assertions")
    if len(sys.argv) == 2:
        owner(Path(sys.argv[1]))
    elif "TT_LOCK_TOOLS" in os.environ:
        packaged()
    else:
        main()
