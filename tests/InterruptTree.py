"""Exercise the Windows interruption helper with an orphaned compiler and a sibling."""
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from interrupt_setup import interrupt


def check(root):
    with subprocess.Popen([sys.executable, "-I", "-S", "-c", "input()"], stdin=subprocess.PIPE) as sibling:
        try:
            worker = ("import time\n"
                      "lock = open('worker.lock','wb')\n"
                      "print('Building CXX object unit_001.cpp.obj',flush=True)\n"
                      "time.sleep(30)")
            # Exit the middle process before the application finishes. Its child
            # still holds the file and output pipe until the whole job exits.
            middle = ("import subprocess,sys\n"
                      "subprocess.Popen([sys.executable,'-I','-S','-c',sys.argv[1]])")
            parent = ("import subprocess,sys,time\n"
                      "print('Building CXX object unrelated.cpp.obj',flush=True)\n"
                      "p=subprocess.Popen([sys.executable,'-I','-S','-c',*sys.argv[1:]],stdout=subprocess.PIPE)\n"
                      "if p.wait(timeout=10): sys.exit(2)\n"
                      "sys.stdout.buffer.write(p.stdout.readline()); sys.stdout.flush()\n"
                      "time.sleep(30)")
            for _ in range(5):
                interrupt([sys.executable, "-I", "-S", "-c", parent, middle, worker], root)
                assert (root / "interrupted.log").read_text().splitlines() == [
                    "Building CXX object unrelated.cpp.obj", "Building CXX object unit_001.cpp.obj"]
                (root / "worker.lock").unlink()
                assert sibling.poll() is None
            try:
                interrupt([sys.executable, "-I", "-S", "-c", "print('unit_001.cpp')"], root)
            except RuntimeError as err:
                assert "Did not reach compilation" in str(err)
            else:
                raise AssertionError("Missing EE build accepted")
        finally:
            sibling.communicate(b"\n", timeout=10)
        assert sibling.returncode == 0
    print("Five compiler locks released, unrelated process intact, missing build rejected")


if __name__ == "__main__":
    if not __debug__ or sys.platform != "win32":
        raise SystemExit("Require Windows with assertions")
    with tempfile.TemporaryDirectory(prefix="setup [QA] ") as name:
        check(Path(name))
