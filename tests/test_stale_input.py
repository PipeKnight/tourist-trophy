"""Every start names its standard input. A launcher without a console can leave an unusable one, and Windows then refuses the start (WinError 50)."""
import ast
import ctypes
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import desktop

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
        for name in ("desktop.py", "translate.py", "build.py"):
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


if __name__ == "__main__":
    unittest.main()
