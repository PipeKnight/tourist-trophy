"""Every start names its standard input. A launcher without a console can leave an unusable one, and Windows then refuses the start (WinError 50)."""
import ast
import ctypes
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import desktop
import probe
import routes

HELLO = [sys.executable, "-I", "-c", "print('hello')"]


def stale_handle():
    """A handle of this process that Windows refuses to duplicate, as a stale number from a launcher can be one."""
    import _winapi
    me = _winapi.GetCurrentProcess()
    for handle in range(4, 4000, 4):
        try:
            _winapi.CloseHandle(_winapi.DuplicateHandle(me, handle, me, 0, 1, _winapi.DUPLICATE_SAME_ACCESS))
        except OSError as error:
            if error.winerror == 50:
                return handle
    raise unittest.SkipTest("Windows has no such handle in this process")


class Source(unittest.TestCase):
    def test_every_redirected_start_names_its_input(self):
        for name in ("desktop.py", "translate.py", "build.py", "probe.py", "routes.py",
                     "check_install.py", "check_regions.py", "check_upgrade.py", "check_quick_saves.py",
                     "check_resume_input.py", "check_hardware.py", "check_timing.py", "check_video.py"):
            for call in ast.walk(ast.parse((TOOLS / name).read_text(encoding="utf-8"))):
                if isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) and ast.unparse(call.func.value) == "subprocess":
                    given = {word.arg for word in call.keywords}
                    if call.func.attr == "check_output" or given & {"stdout", "stderr", "capture_output", None}:
                        self.assertTrue(given & {"stdin", "input"}, f"{name}:{call.lineno}")


@unittest.skipUnless(sys.platform == "win32", "Windows only")
class StaleInput(unittest.TestCase):
    def setUp(self):
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32")
        kernel.GetStdHandle.argtypes, kernel.GetStdHandle.restype = [wintypes.DWORD], wintypes.HANDLE
        kernel.SetStdHandle.argtypes = [wintypes.DWORD, wintypes.HANDLE]
        self.addCleanup(kernel.SetStdHandle, 0xfffffff6, kernel.GetStdHandle(0xfffffff6))
        kernel.SetStdHandle(0xfffffff6, stale_handle())
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.log = Path(folder.name) / "log"

    def test_the_handle_is_unusable(self):
        with self.assertRaises(OSError):
            subprocess.run(HELLO, stdout=subprocess.PIPE)

    def test_game_and_preparation(self):
        for preparing in (False, True):
            result = desktop.run_guest(self.log.parent, HELLO, self.log, "vulkan", dict(os.environ), self.log.parent, preparing)
            self.assertEqual(result.returncode, 0)
            self.assertIn(b"hello", self.log.read_bytes())

    def test_compiler_version(self):
        self.assertIn(b"Python", desktop.compiler_version(sys.executable))

    def test_redirected_probe_and_route_with_stale_input(self):
        # Substitute a Python program for the guest, keeping the CLI, redirection,
        # child process, boot log and image verification paths intact.
        game = self.log.parent
        image = game / "test.iso"
        image.touch()
        (game / desktop.USA).write_text(
            "import pathlib, sys\n"
            "assert sys.stdin.buffer.read(1) == b''\n"
            "out = pathlib.Path(sys.argv[sys.argv.index('--frames-dir') + 1])\n"
            "(out / 'frame_00001.ppm').write_bytes(b'P6\\n2 1\\n255\\n' + bytes(range(6)))\n"
            "print('[ee] stopped after 1 frames, 42 cycles: frame limit reached')\n")
        real_run = subprocess.run

        def launch(command, **options):
            if Path(command[0]).name == "tt-disc.exe":
                self.assertEqual(command[1:], [image.resolve(), game.resolve()])
                return subprocess.CompletedProcess(command, 0)
            return real_run(command, **options)

        for tool, extra, prefix in ((probe, [], "probe"), (routes, ["--route", "idle"], "idle")):
            argv = [tool.__file__, sys.executable, str(image), str(game), "--frames", "1", "--every", "1", *extra]
            with self.subTest(tool=prefix), patch.object(sys, "argv", argv), patch.object(subprocess, "run", launch):
                with self.assertRaises(OSError) as failure:
                    real_run(HELLO, stdout=subprocess.PIPE)
                self.assertEqual(failure.exception.winerror, 50)
                tool.main()
                folder, = game.glob(prefix + "-*")
                self.assertIn("frame_00001.ppm", (folder / "SHA256SUMS").read_text())


if __name__ == "__main__":
    unittest.main()
