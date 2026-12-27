"""Race the compiled EnsureTools methods in two unmodified package copies."""
from contextlib import ExitStack
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from launcher_zip import open_zip


def check(root, packages):
    standalone = packages / "TouristTrophy-Windows-x64.exe"
    easy = packages / "TouristTrophy-Easy-Setup-Windows-x64.zip"
    assert hashlib.sha256(standalone.read_bytes()).hexdigest() == "39d9c74c0ecd868f4bd90ca16d62a07f9402959a88001f80a367bd599c94cf46"
    assert hashlib.sha256(easy.read_bytes()).hexdigest() == "0eb3ddc1e722d854ff1fd1825b1840ce68da173c05535fbb7703c0c509fda437"
    with zipfile.ZipFile(easy) as archive:
        installed = Path(archive.extract(standalone.name, root))
    assert installed.read_bytes() == standalone.read_bytes()
    tools = root / "player [PAL]" / "cache" / "portable"
    keys = tools.parents[1] / "keys.ini"
    keys.parent.mkdir()
    keys.write_bytes(b"cross = P, Space\n")
    shells = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0"
    workers = []
    for i, exe in enumerate((standalone, installed)):
        support = root / f"support-{i}"
        with open_zip(exe) as archive:
            archive.extractall(support)
        workers.append([shells/"powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                        "RemoteSigned", "-File", Path(__file__).with_suffix(".ps1"), exe, support, tools])

    def race(expected):
        with tempfile.TemporaryDirectory(dir=root) as temp, ExitStack() as stack:
            marks = [Path(temp) / str(i) for i in range(2)]
            logs = [p.with_suffix(".log") for p in marks]
            jobs = []
            for worker, mark, log in zip(workers, marks, logs):
                out = stack.enter_context(log.open("wb"))
                jobs.append(stack.enter_context(subprocess.Popen([*worker, "race", mark],
                            stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT)))
            deadline = time.monotonic()+25
            while not all(p.is_file() for p in marks):
                if time.monotonic() > deadline or any(job.poll() is not None for job in jobs):
                    raise RuntimeError([log.read_bytes()[-2000:] for log in logs])
                time.sleep(.02)
            for p in marks:
                p.with_suffix(".go").touch()
            codes = [job.wait(timeout=600) for job in jobs]
            reports = [log.read_text(errors="replace") for log in logs]
            if any(codes):
                raise RuntimeError((codes, [r[-2500:] for r in reports]))
            intervals = []
            counts = []
            for text in reports:
                assert text.count("Checking that every tool starts:") == 1, text[-1500:]
                interval, = re.findall(r"Installer interval (\d+) (\d+)", text)
                intervals.append(tuple(map(int, interval)))
                counts.append((text.count("checksum ok"), text.count(": already there")))
            overlap = min(v[1] for v in intervals)-max(v[0] for v in intervals)
            print("Installer overlap ms", overlap/10000, "verified archives / reused tools", counts)
            assert overlap > 0 and sorted(counts) == [(0,4),(expected,4-expected)]
            assert not list(tools.rglob("*.part")) and not (tools/".unpack").exists()
            assert keys.read_bytes() == b"cross = P, Space\n"

    def direct(i, damaged=False):
        p = subprocess.run([*workers[i],"direct",root/"unused"], capture_output=True, timeout=120)
        if damaged:
            assert p.returncode == 1 and b"damaged ninja" in p.stderr and b"--prepare" in p.stderr, p
        else:
            assert not p.returncode and b"Installer interval " in p.stdout, p

    assert not tools.exists()
    race(4)
    direct(0)
    (tools/"ninja"/"extra.txt").write_bytes(b"unexpected tool file")
    direct(1, damaged=True)
    race(1)
    backup, = tools.glob("ninja.invalid-*")
    assert (backup/"extra.txt").read_bytes() == b"unexpected tool file"
    assert not (tools/"ninja"/"extra.txt").exists()
    direct(0)
    direct(1)
    print("Both EXEs verified the repaired tools. Damaged tree preserved, bindings intact.")


if __name__ == "__main__":
    if not __debug__ or os.name != "nt":
        raise SystemExit("Require Windows Python with assertions")
    with tempfile.TemporaryDirectory(prefix="TT bootstrap ") as folder:
        check(Path(folder).resolve(), Path(sys.argv[1]).resolve(strict=True))
