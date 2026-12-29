"""Windows only: whoever ends only the EXE ends the setup or the game with it. A game that ends by itself leaves the player's editor open. No game data.

The real packaging/Launcher.cs is compiled with a made-up support archive and python.exe. After scripts/test_windows_end.py of my R: Racing Evolution port."""
import ctypes
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
READER = "class Reader { static int Main() { return 0; } }"
INTEGRITY = "static class ToolIntegrity { public static void Verify(string folder) {} }"
# Started as the setup or the game it starts a second program and waits, or it opens an editor as the game does with keys.ini and ends.
HELPER = r"""
using System; using System.Diagnostics; using System.IO; using System.Reflection; using System.Threading;
static class Helper {
    static void Main(string[] args) {
        string report = Environment.GetEnvironmentVariable("HOLD_REPORT");
        bool second = args.Length == 1 && args[0] == "second", editor = Environment.GetEnvironmentVariable("HOLD_EDITOR") != null;
        if (!second) Process.Start(new ProcessStartInfo(Assembly.GetExecutingAssembly().Location, "second") {UseShellExecute = editor});
        File.WriteAllText(report + (second ? ".2" : ".1"), Process.GetCurrentProcess().Id + "\n");
        if (second || !editor) Thread.Sleep(60000);
        for (int i = 0; i < 200 && !File.Exists(report + ".2"); i++) Thread.Sleep(50);
    }
}"""


@unittest.skipUnless(os.name == "nt", "Windows .NET Framework launcher")
class WindowsEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.addClassCleanup(folder.cleanup)
        root = cls.root = Path(folder.name)
        for name, text in (("Reader.cs", READER), ("Integrity.cs", INTEGRITY), ("Helper.cs", HELPER)):
            (root / name).write_text(text)
        cls.python = root / "data/cache/portable/python/python.exe"
        cls.python.parent.mkdir(parents=True)
        (root / "data/cache/portable/cmake/bin").mkdir(parents=True)
        (root / "disc.iso").write_bytes(b"")
        compiler = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
        subprocess.run([compiler, "/nologo", "/out:tt-disc.exe", "Reader.cs"], cwd=root, check=True)
        with zipfile.ZipFile(root / "support.zip", "w") as archive:
            archive.writestr("portable.ps1", "param($Dir)\nexit 0\n")
            archive.write(root / "tt-disc.exe", "tt-disc.exe")
        subprocess.run([compiler, "/nologo", f"/out:{cls.python}", "Helper.cs"], cwd=root, check=True)
        subprocess.run([compiler, "/nologo", "/platform:x64", "/r:System.Windows.Forms.dll", "/r:System.IO.Compression.dll", "/r:System.IO.Compression.FileSystem.dll",
                        "/resource:support.zip,Support", "/out:launcher.exe", ROOT / "packaging/Launcher.cs", "Integrity.cs"], cwd=root, check=True)
        kernel = cls.kernel = ctypes.WinDLL("kernel32")
        kernel.OpenProcess.restype = ctypes.c_void_p
        kernel.WaitForSingleObject.argtypes = kernel.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]

    def start(self, name, command, **more):
        """Starts a program and waits until both programs behind it have reported. Returns the program and the two."""
        report = self.root / f"report-{name}"
        program = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   creationflags=subprocess.CREATE_NO_WINDOW, env={**os.environ, "HOLD_REPORT": str(report), **more})
        self.addCleanup(program.wait)
        self.addCleanup(program.kill)
        others, end = {}, time.monotonic() + 60
        while len(others) < 2:
            for n in {1, 2} - set(others):
                file = Path(f"{report}.{n}")
                if file.is_file() and file.read_text().endswith("\n"):
                    others[n] = self.kernel.OpenProcess(0x100001, False, int(file.read_text()))  # to wait for it and to end it
                    self.addCleanup(self.kernel.CloseHandle, others[n])
                    self.addCleanup(self.kernel.TerminateProcess, others[n], 1)
            self.assertLess(time.monotonic(), end, f"{len(others)} of 2 programs were started")
            time.sleep(0.05)
        return program, others[1], others[2]

    def launcher(self, mode):
        return [self.root / "launcher.exe", "--disc", self.root / "disc.iso", "--data-dir", self.root / "data", mode]

    def gone(self, process, seconds=5):
        return not process or self.kernel.WaitForSingleObject(process, int(1000 * seconds)) == 0

    def test_nothing_outlives_an_ended_exe(self):
        for mode in ("--prepare", "--direct"):
            with self.subTest(mode=mode):
                program, first, second = self.start("ended" + mode, self.launcher(mode))
                program.kill()
                program.wait()
                self.assertEqual([self.gone(first), self.gone(second)], [True, True])

    def test_an_editor_stays_open_after_the_game(self):
        program, game, editor = self.start("editor", self.launcher("--direct"), HOLD_EDITOR="1")
        self.assertEqual(program.wait(60), 0)
        self.assertTrue(self.gone(game))
        self.assertFalse(self.gone(editor, 2))

    def test_an_editor_stays_open_after_the_start_tools(self):
        """tools/desktop.py reads the disc with a tied program before every game, so the game and the editor belong to its job as well."""
        for name, last, closed in (("kept", "together.let_go()", False), ("tied", "", True)):
            with self.subTest(name):
                tools = (f"import subprocess, sys; sys.path.insert(0, {str(ROOT / 'tools')!r}); import together\n"
                         f"together.run([sys.executable, '-c', '']); subprocess.run([{str(self.python)!r}], stdin=subprocess.DEVNULL); {last}")
                program, game, editor = self.start(name, [sys.executable, "-B", "-c", tools], HOLD_EDITOR="1")
                self.assertEqual(program.wait(60), 0)
                self.assertTrue(self.gone(game))
                self.assertEqual(self.gone(editor, 2), closed)


if __name__ == "__main__":
    unittest.main()
