"""Windows marks a program that a browser saved. .NET then refuses to load it by its path, and the first setup, which takes its check of the build tools out
of the EXE, ended with "An attempt was made to load an assembly from a network location". No game data.

The real packaging/Launcher.cs and ToolIntegrity.cs are compiled, marked and started with --prepare. The setup script holds the real lines of
tools/package.py, without the downloads; the disc reader and Python are made up."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import package

SAYS = 'class Says { static int Main() { System.Console.WriteLine("%s"); return 0; } }'


def shell(folder, script, *arguments):
    system = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0"
    env = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}  # the one of PowerShell 7 is of no use to 5.1
    path = folder / "part.ps1"
    path.write_text(script)
    return subprocess.Popen([system / "powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "RemoteSigned", "-File", path, *map(str, arguments)],
                            cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


class MarkedExe(unittest.TestCase):
    def test_the_exe_is_taken_as_bytes(self):
        text = (ROOT / "tools/package.py").read_text(encoding="utf-8")
        self.assertNotRegex(text, r"\]::(Unsafe)?Load(File|From)\(")
        self.assertIn("[Reflection.Assembly]::Load([IO.File]::ReadAllBytes(", package.VERIFIER)

    @unittest.skipUnless(os.name == "nt", "the mark of downloaded files is one of Windows")
    def test_a_downloaded_exe_sets_up_the_game(self):
        compiler = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
        with tempfile.TemporaryDirectory(prefix="marked ", ignore_cleanup_errors=True) as folder:
            folder = Path(folder)
            python = folder / "data/cache/portable/python/python.exe"
            python.parent.mkdir(parents=True)
            (folder / "data/cache/portable/cmake/bin").mkdir(parents=True)
            for target, words in ((folder / "tt-disc.exe", "disc read"), (python, "python started")):
                (folder / "says.cs").write_text(SAYS % words)
                subprocess.run([compiler, "/nologo", f"/out:{target}", folder / "says.cs"], check=True, stdin=subprocess.DEVNULL)
            with zipfile.ZipFile(folder / "support.zip", "w") as archive:
                archive.writestr("portable.ps1", "param([string]$Dir, [string]$Launcher)\n$ErrorActionPreference = 'Stop'\n$archives = Join-Path $Dir 'downloads'\n" +
                                 package.VERIFIER + "\"tools checked: $(Is-Installed @{ Name = 'ninja' })\"\nexit 0\n")
                archive.write(folder / "tt-disc.exe", "tt-disc.exe")
            game = folder / "game.exe"
            subprocess.run([compiler, "/nologo", "/r:System.Windows.Forms.dll", "/r:System.IO.Compression.dll", "/r:System.IO.Compression.FileSystem.dll",
                            f"/resource:{folder / 'support.zip'},Support", f"/out:{game}", ROOT / "packaging/Launcher.cs", ROOT / "packaging/ToolIntegrity.cs"],
                           check=True, stdin=subprocess.DEVNULL)
            with open(f"{game}:Zone.Identifier", "w") as mark:
                mark.write("[ZoneTransfer]\nZoneId=3\n")
            # so Windows does look at the mark
            old = shell(folder, "param($Launcher)\ntry { [void][Reflection.Assembly]::LoadFile($Launcher); 'loaded' } catch { $_.Exception.GetBaseException().Message }", game)
            self.assertIn("network location", " ".join(old.communicate(timeout=60)[0].split()))
            (folder / "disc.iso").write_bytes(b"")
            said = subprocess.run([game, "--prepare", "--disc", folder / "disc.iso", "--data-dir", folder / "data"], cwd=folder, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120)
            self.assertEqual((said.returncode, said.stdout.split("\n")[:3]), (0, ["disc read", "tools checked: False", "python started"]), said.stdout)

    @unittest.skipUnless(os.name == "nt", "Windows does not move a folder with an open file")
    def test_a_tool_folder_that_is_held_for_a_moment_is_moved(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            folder = Path(folder)
            (folder / "new").mkdir()
            (folder / "new/clang.exe").write_text("x")
            patience = package.VERIFIER[:package.VERIFIER.index("[void]")]
            with open(folder / "new/clang.exe"):
                process = shell(folder, "$ErrorActionPreference = 'Stop'\n" + patience + f"'ready'\nMove-ToolFolder '{folder / 'new'}' '{folder / 'old'}'\n'moved'\n")
                self.assertEqual(process.stdout.readline().strip(), "ready")
                time.sleep(2)
                self.assertTrue((folder / "new").exists())
            self.assertIn("moved", process.communicate(timeout=60)[0])
            self.assertTrue((folder / "old/clang.exe").is_file())


if __name__ == "__main__":
    unittest.main()
