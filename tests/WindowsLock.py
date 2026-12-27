"""Use a real setup.lock in another process. Accelerate only the waiter's clock."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import ModuleType, SimpleNamespace

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "tools"))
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
            assert action in ("warm", "motegi", "reload", "play")
            with (slot / (action + ".log")).open("ab") as log:
                log.write(b"more\n")
            print(action, flush=True)


def compete(module, events, expected):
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
            assert not list(base.rglob("ready.json")) and not list(base.rglob("*.ps2"))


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
    else:
        main()
