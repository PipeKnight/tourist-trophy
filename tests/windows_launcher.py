"""Windows only: does the program of the package hand on a usable standard input, however it is started itself? No game data.

The real packaging/Launcher.cs is compiled with an empty support archive and finds a made-up python.exe, which writes down whether its input can be
copied for another program, as Python's subprocess does it."""
import msvcrt
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSC = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
# stand in for the disc reader and the check of the downloaded tools
READER = "class Reader { static int Main() { return 0; } }"
INTEGRITY = "static class ToolIntegrity { public static void Verify(string folder) {} }"
REPORT = """using System; using System.IO; using System.Runtime.InteropServices;
class Report {
    [DllImport("kernel32.dll")] static extern IntPtr GetStdHandle(int which);
    [DllImport("kernel32.dll")] static extern IntPtr GetCurrentProcess();
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool DuplicateHandle(IntPtr from, IntPtr handle, IntPtr to, out IntPtr copy, uint access, bool inherit, uint options);
    static void Main() {
        IntPtr me = GetCurrentProcess(), input = GetStdHandle(-10), copy;
        string result = input == IntPtr.Zero ? "none" : DuplicateHandle(me, input, me, out copy, 0, true, 2) ? "usable" : "error " + Marshal.GetLastWin32Error();
        File.WriteAllText(Environment.GetEnvironmentVariable("INPUT_REPORT"), result + ", handle " + input);
    }
}"""


def main():
    results = {}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        temp = Path(temp)
        (temp / "Launcher.cs").write_bytes((ROOT / "packaging/Launcher.cs").read_bytes())
        (temp / "Integrity.cs").write_text(INTEGRITY)
        (temp / "Reader.cs").write_text(READER)
        subprocess.run([CSC, "/nologo", f"/out:{temp / 'tt-disc.exe'}", temp / "Reader.cs"], check=True)
        (temp / "Report.cs").write_text(REPORT)
        with zipfile.ZipFile(temp / "support.zip", "w") as archive:
            archive.writestr("portable.ps1", "param($Dir)\nexit 0\n")
            archive.write(temp / "tt-disc.exe", "tt-disc.exe")
        python, launcher = temp / "data/cache/portable/python/python.exe", temp / "launcher.exe"
        python.parent.mkdir(parents=True)
        (temp / "data/cache/portable/cmake/bin").mkdir(parents=True)
        subprocess.run([CSC, "/nologo", f"/out:{python}", temp / "Report.cs"], check=True)
        subprocess.run([CSC, "/nologo", "/r:System.Windows.Forms.dll", "/r:System.IO.Compression.dll", "/r:System.IO.Compression.FileSystem.dll",
                        f"/resource:{temp / 'support.zip'},Support", f"/out:{launcher}", temp / "Launcher.cs", temp / "Integrity.cs"], check=True)
        (temp / "disc.iso").write_bytes(b"")
        with (temp / "said.txt").open("wb") as said:
            out = msvcrt.get_osfhandle(said.fileno())
            os.set_handle_inheritable(out, True)
            for name, mode, unusable, flags in (("a number that belongs to nothing, start of the game", "--direct", True, subprocess.CREATE_NO_WINDOW),
                                                ("a number that belongs to nothing, setup", "--prepare", True, subprocess.CREATE_NO_WINDOW),
                                                ("nothing redirected, a console of its own, start of the game", "--direct", False, subprocess.CREATE_NEW_CONSOLE),
                                                ("nothing redirected, a console of its own, setup", "--prepare", False, subprocess.CREATE_NEW_CONSOLE)):
                report = temp / "report.txt"
                report.unlink(missing_ok=True)
                info = subprocess.STARTUPINFO()
                if unusable:
                    info.dwFlags, info.hStdInput, info.hStdOutput, info.hStdError = subprocess.STARTF_USESTDHANDLES, 0x7FF0, out, out
                code = subprocess.Popen([str(launcher), "--disc", str(temp / "disc.iso"), "--data-dir", str(temp / "data"), mode], startupinfo=info,
                                        close_fds=not unusable, creationflags=flags, env=dict(os.environ, INPUT_REPORT=str(report))).wait(120)
                results[name] = report.read_text() if report.is_file() else f"python was not started, exit {code}"
        print((temp / "said.txt").read_text(errors="replace"))
    for name, result in results.items():
        print(f"{name}: {result}")
    if not all(result.startswith("usable") for result in results.values()):
        sys.exit("The Windows program handed on an input that cannot be used")


if __name__ == "__main__":
    main()
