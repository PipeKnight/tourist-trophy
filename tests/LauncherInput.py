"""Use the two actual packages to isolate the translator key change and the Windows input fix."""
from contextlib import contextmanager
import ctypes
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from types import SimpleNamespace


@contextmanager
def bad_input():
    # Use the same handle selection as the main-branch regression test.
    from ctypes import wintypes
    test = Path(__file__).resolve().parents[1] / "local/test_stale_input.py"
    assert sha256(test.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == (
        "1cb81f2d42347a507354bd2b67dd9510b7c8272d3e2636492a158ddab69f5dd7")
    handle = runpy.run_path(str(test))["stale_handle"]()
    kernel = ctypes.WinDLL("kernel32")
    kernel.GetStdHandle.argtypes, kernel.GetStdHandle.restype = [wintypes.DWORD], wintypes.HANDLE
    kernel.SetStdHandle.argtypes = [wintypes.DWORD, wintypes.HANDLE]
    previous = kernel.GetStdHandle(0xfffffff6)
    assert kernel.SetStdHandle(0xfffffff6, handle)
    try:
        yield
    finally:
        assert kernel.SetStdHandle(0xfffffff6, previous)


def versioned_slot(script):
    digest = sha256()
    for data in ((game / program).read_bytes(), (game / app.DEPENDENCIES).read_bytes(),
                 app.backend.revision().encode(), str(compiler).encode(), version, script):
        digest.update(data)
    for name in ("ee_entry_ledger.py", "ee_symbols.py", "spec2_entry_seeds.py"):
        digest.update((support / "gt4/scripts" / name).read_bytes())
    return original.parent / digest.hexdigest()[:20]


def check_windows(work):
    command = [sys.executable, "-IB", "-c", "print('guest started')"]
    log = work / "boot.log"
    def launch(preparing):
        result = app.run_guest(work, command, log, "software", dict(os.environ), work, preparing)
        assert result.returncode == 0 and log.read_text() == "guest started\n"

    def setup():
        slot, used = app.setup_locked(args)
        assert slot == original and used == compiler

    def compiler_identity():
        # This is the command used in the slot key before compiler_version was extracted.
        actual = (app.compiler_version(compiler) if fixed else
                  subprocess.check_output([compiler, "--version"]))
        assert actual == version

    def translate():
        # Run the actual translator on the sprite in a throwaway directory.
        with tempfile.TemporaryDirectory(dir=work) as folder:
            dest = Path(folder) / "generated"
            translator.translate(original / "build/eerecomp.exe", game / program, dest, game / "entries.txt")
            assert {p.name: app.fingerprint(p) for p in dest.iterdir()} == inventory["units"]

    for name, operation in (("prepare", lambda: launch(True)), ("play", lambda: launch(False)),
                            ("translate", translate), ("compiler", compiler_identity), ("direct", setup)):
        operation()
        with bad_input():
            try:
                subprocess.run(command, stdout=subprocess.PIPE, check=True)
            except OSError as err:
                assert err.winerror == 50, err
            else:
                raise AssertionError("The invalid standard input was not reproduced")
            try:
                operation()
            except OSError as err:
                assert not fixed and err.winerror == 50, err
                print(build, program, name, "reproduced WinError 50")
            else:
                assert fixed
                print(build, program, name, "passed with unusable input")
        operation()


if __name__ == "__main__":
    assert __debug__ and sys.flags.isolated
    build = sys.argv[1]
    assert build in ("released", "prior", "regional")
    fixed = build == "regional"
    support, original, disc, compiler = (Path(arg).absolute() for arg in sys.argv[2:])
    sys.path.insert(0, str(support / "tools"))
    import desktop as app
    import translate as translator
    assert app.ROOT == support and Path(translator.__file__) == support / "tools/translate.py"
    assert app.fingerprint(Path(app.__file__)) == {
        "regional": "0e37cd7f21902c6b6d0350515704fcc9f3e2bd434e684ce7ab3323744738dbe1",
        "prior": "4f34243346af271e1cae2a04f5e39ee851319ec233c06324a5cf9d04ee70ba95",
        "released": "16cb0ea62953902e5d6ffd7fcab0759460c3d803bf1027602a681c60bb8e191a",
    }[build]
    current = Path(translator.__file__).read_bytes()
    before = b"subprocess.check_output(command, text=True)"
    after = b"subprocess.check_output(command, stdin=subprocess.DEVNULL, text=True)"
    old, new = (current.replace(after, before), current) if fixed else (current, current.replace(before, after))
    assert sha256(old).hexdigest() == "d77dea28edd0228a6e296b8dbeb402ec6f4070ec95807593a3afed4934dde8ba"
    assert sha256(new).hexdigest() == "936bdf566cd26aae08e05e9980e5d78f96e3a4a8839302c8d159599ea5de8e7d"
    game = original / "game"
    program = app.program_in(game)
    inventory = json.loads((game / "translation.json").read_bytes())
    assert inventory["inputs"]["translate.py"] == sha256(current).hexdigest()
    assert app.valid(original)
    os.environ["CXX"] = str(compiler)
    version = subprocess.check_output([compiler, "--version"], stdin=subprocess.DEVNULL)
    assert versioned_slot(current) == original
    other = versioned_slot(old if fixed else new)
    assert other != original
    pair = os.environ.get("TEST_TRANSLATOR_PAIR") == "true"
    if pair:
        assert app.valid(other) and app.program_in(other / "game") == program
        previous = json.loads((other / "game/translation.json").read_bytes())
        assert previous["units"] == inventory["units"]
        assert previous["inputs"]["translate.py"] == sha256(old if fixed else new).hexdigest()
        for name in (program, app.DEPENDENCIES, "entries.txt"):
            assert (game / name).read_bytes() == (other / "game" / name).read_bytes()
        for name in (program, "ee_entry_ledger.py", "ee_symbols.py", "spec2_entry_seeds.py"):
            assert previous["inputs"][name] == inventory["inputs"][name]
        print(build, program, "identical ELF, dependencies, entry seeds, GT4 scripts and generated units")
    else:
        assert not other.exists()
    print(build, program, "actual slot", original.name, "changing only translate.py gives", other.name)
    args = SimpleNamespace(setup_dir=original.parent, gt4=support / "gt4", disc_tool=support / app.TOOL,
                           disc=disc, direct=True, jobs=1, api="software")
    if os.name == "nt":
        with tempfile.TemporaryDirectory(prefix="input [test] ") as folder:
            check_windows(Path(folder))
    assert app.valid(original) and (app.valid(other) if pair else not other.exists())
