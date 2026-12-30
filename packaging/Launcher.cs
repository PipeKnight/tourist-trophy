using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.IO.Pipes;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

[assembly: AssemblyTitle("Tourist Trophy Recomp")]
[assembly: AssemblyProduct("Tourist Trophy Recomp")]
[assembly: AssemblyVersion("1.0.2.0")]
[assembly: AssemblyInformationalVersion("1.0.2")]

class Launcher {
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
    static extern uint GetShortPathName(string path, StringBuilder result, uint size);

    [DllImport("kernel32.dll")]
    static extern uint GetConsoleProcessList(uint[] list, uint size);

    [DllImport("kernel32.dll")]
    static extern bool FreeConsole();

    [DllImport("kernel32.dll")]
    static extern bool SetStdHandle(int which, IntPtr handle);

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
    static extern IntPtr CreateJobObject(IntPtr security, string name);

    [DllImport("kernel32.dll")]
    static extern bool SetInformationJobObject(IntPtr job, int kind, byte[] limits, uint size);

    [DllImport("kernel32.dll")]
    static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);

    // Whoever ends this program, for example in the Task Manager, ends only this one process. Windows then ends the installer, the setup or the game
    // with it, because nobody else holds the job. From my ports of the first WRC and R: Racing Evolution.
    static IntPtr together;

    static bool EndTogether(bool wanted) {
        var limits = new byte[144];  // JOBOBJECT_EXTENDED_LIMIT_INFORMATION of a 64-bit program
        if (wanted) limits[17] = 0x20;  // LimitFlags at 16: JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE, 0x2000
        return SetInformationJobObject(together, 9, limits, (uint)limits.Length);
    }

    static void TieTogether() {
        together = CreateJobObject(IntPtr.Zero, null);
        if (together == IntPtr.Zero || !EndTogether(true) || !AssignProcessToJobObject(together, Process.GetCurrentProcess().Handle))
            Console.Error.WriteLine("The parts of the setup are not tied together");
    }

    static AnonymousPipeServerStream input;  // stays open as long as this program runs

    // Once FreeConsole has closed the console, the number of its input means nothing, and whoever started this program can leave such a number too.
    // Python then fails with "[WinError 50] The request is not supported". No program behind this one reads its input, so all get an empty one.
    static void EmptyInput() {
        input = new AnonymousPipeServerStream(PipeDirection.Out, HandleInheritability.Inheritable);
        if (SetStdHandle(-10, input.ClientSafePipeHandle.DangerousGetHandle())) input.SafePipeHandle.Close();
    }

    static string CMakeBin(string portable, string tmp) {
        string root = Path.Combine(portable, "cmake");
        // CMake 4.4 uses an unescaped glob under CMAKE_ROOT to identify Clang.
        // Keep the actual data, build and generated source paths intact.
        if (root.Contains("[")) {
            var alias = new StringBuilder(32768);
            uint length = GetShortPathName(root, alias, (uint)alias.Capacity);
            if (length > 0 && length < alias.Capacity && !alias.ToString().Contains("[")) {
                root = alias.ToString();
            } else {
                // Volumes without DOS names: stage just CMake for this invocation.
                string copy = Path.Combine(tmp, "cmake");
                if (copy.Contains("[")) throw new IOException("CMake needs a TEMP folder without square brackets.");
                foreach (string file in Directory.EnumerateFiles(root, "*", SearchOption.AllDirectories)) {
                    string target = Path.Combine(copy, file.Substring(root.Length + 1));
                    Directory.CreateDirectory(Path.GetDirectoryName(target));
                    File.Copy(file, target);
                }
                root = copy;
            }
        }
        return Path.Combine(root, "bin");
    }

    static string Quote(string value) {
        return "\"" + Regex.Replace(value, "(\\\\*)(\"|$)", m =>
            m.Groups[1].Value + m.Groups[1].Value + (m.Groups[2].Length == 0 ? "" : "\\\"")) + "\"";
    }

    static int Run(string file, List<string> args, bool quiet = false) {
        var start = new ProcessStartInfo(file, String.Join(" ", args.ConvertAll(Quote)));
        start.UseShellExecute = false;
        start.CreateNoWindow = start.RedirectStandardOutput = start.RedirectStandardError = quiet;
        using (var child = Process.Start(start)) {
            if (quiet) {
                // Without a console, pass messages on to the program that started this one.
                var said = new[] {child.StandardOutput.BaseStream.CopyToAsync(Console.OpenStandardOutput()),
                    child.StandardError.BaseStream.CopyToAsync(Console.OpenStandardError())};
                try { Task.WaitAll(said); } catch (AggregateException) {}
            }
            child.WaitForExit();
            return child.ExitCode;
        }
    }

    static int EnsureTools(string powershell, string tmp, string portable, bool direct) {
        string key;
        using (var hash = SHA256.Create()) {
            key = BitConverter.ToString(hash.ComputeHash(Encoding.UTF8.GetBytes(
                Path.GetFullPath(portable).ToUpperInvariant())));
        }
        // The Python setup lock is not available until Python is installed.
        // Protect shared download parts and the unpack directory on first run.
        using (var gate = new Mutex(false, @"Local\TouristTrophy.Tools." + key)) {
            try {
                if (!gate.WaitOne(TimeSpan.FromMinutes(30)))
                    throw new TimeoutException("Another tool installation is still running.");
            } catch (AbandonedMutexException) {
                // This process owns the mutex now. Recheck the installed files.
            }
            try {
                if (direct) {
                    ToolIntegrity.Verify(portable);
                    return 0;
                }
                return Run(powershell, new List<string> {"-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                    "RemoteSigned", "-File", Path.Combine(tmp, "portable.ps1"), "-Dir", portable,
                    "-Launcher", Assembly.GetExecutingAssembly().Location});
            } finally {
                gate.ReleaseMutex();
            }
        }
    }

    [STAThread]
    static int Main(string[] command) {
        var args = new List<string>(command);
        if (args.Contains("--version")) {
            Console.WriteLine("Tourist Trophy Recomp " +
                Assembly.GetExecutingAssembly().GetCustomAttribute<AssemblyInformationalVersionAttribute>().InformationalVersion);
            return 0;
        }
        if (args.Contains("--help") || args.Contains("-h")) {
            Console.WriteLine("Tourist Trophy Recomp --disc IMAGE.iso [--inspect-disc | --prepare | --direct]");
            Console.WriteLine("  [--data-dir DIR] [--setup-dir DIR] [--jobs N] [--frames N] [--no-card]");
            Console.WriteLine("  [--controls classic|racing-triggers|wheel] [--api auto|dx12|vulkan|software]");
            Console.WriteLine("  [--fullscreen] [--size WIDTHxHEIGHT] [--widescreen]");
            Console.WriteLine("  [--scale auto|1|2|3|4|6|8|low-spec|low-spec-single]");
            Console.WriteLine("  [--presentation standard|sdl] [--vsync on|off] [--quick-start]");
            return 0;
        }
        bool interactive = args.Count == 0;
        // A launcher starts the finished game: leave no empty console window beside it.
        // Keep a console that another program uses, such as a terminal.
        bool quiet = args.Contains("--direct") && GetConsoleProcessList(new uint[2], 2) < 2;
        if (quiet) FreeConsole();
        EmptyInput();
        if (interactive) {
            using (var dialog = new OpenFileDialog()) {
                dialog.Title = "Select your Tourist Trophy disc image (USA or Europe)";
                dialog.Filter = "PS2 DVD image|*.iso";
                if (dialog.ShowDialog() != DialogResult.OK) return 0;
                args.AddRange(new[] {"--disc", dialog.FileName});
            }
        }
        string tmp = Path.Combine(Path.GetTempPath(), "tt-" + Guid.NewGuid().ToString("N"));
        try {
            TieTogether();
            Directory.CreateDirectory(tmp);
            using (var resource = Assembly.GetExecutingAssembly().GetManifestResourceStream("Support"))
            using (var archive = new ZipArchive(resource)) {
                archive.ExtractToDirectory(tmp);
            }
            int discIndex = args.IndexOf("--disc") + 1;
            if (discIndex == 0 || discIndex >= args.Count) throw new ArgumentException("Expected --disc IMAGE.iso");
            string tool = Path.Combine(tmp, "tt-disc.exe");
            int status = Run(tool, new List<string> { args[discIndex], Path.Combine(tmp, "check") }, quiet);
            if (status != 0 || args.Contains("--inspect-disc")) return status;
            string data = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                                       "TouristTrophyRecomp");
            int overrideIndex = args.IndexOf("--data-dir") + 1;
            if (overrideIndex > 0) data = Path.GetFullPath(args[overrideIndex]);
            Environment.SetEnvironmentVariable("TT_DATA", data);
            string portable = Path.Combine(data, "cache", "portable");
            string powershell = Path.Combine(Environment.SystemDirectory, @"WindowsPowerShell\v1.0\powershell.exe");
            if (!args.Contains("--direct")) {
                // PowerShell 7's Utility module is incompatible with Windows PowerShell.
                Environment.SetEnvironmentVariable("PSModulePath",
                    Path.Combine(Path.GetDirectoryName(powershell), "Modules"));
            }
            status = EnsureTools(powershell, tmp, portable, args.Contains("--direct"));
            if (status != 0) return status;
            var path = new List<string>();
            if (!args.Contains("--direct")) path.Add(CMakeBin(portable, tmp));
            foreach (string sub in new[] {@"llvm-mingw\bin", "ninja", "python"})
                path.Add(Path.Combine(portable, sub));
            path.Add(Environment.SystemDirectory);
            Environment.SetEnvironmentVariable("PATH", String.Join(";", path));
            Environment.SetEnvironmentVariable("CXX", Path.Combine(portable, @"llvm-mingw\bin\clang++.exe"));
            string python = Path.Combine(portable, @"python\python.exe");
            if (!File.Exists(python))
                throw new InvalidOperationException("Setup missing or incomplete; run --prepare to install the toolchain");
            // UTF-8 for all that Python reads and prints. In the old code page of Windows some letters of a folder's name stop the setup.
            args.InsertRange(0, new[] {"-I", "-X", "utf8", "-B", Path.Combine(tmp, @"tools\desktop.py"),
                "--gt4", Path.Combine(tmp, "gt4"), "--disc-tool", tool});
            int code = Run(python, args, quiet);
            EndTogether(false);  // an editor that the player opened from the game with keys.ini belongs to the job too; it stays open
            if (code == 3 && interactive) MessageBox.Show("The game is already running. Close it before you start it again.", "Tourist Trophy Recomp");
            return code;
        } catch (Exception e) {
            Console.Error.WriteLine(e.Message);
            if (interactive) MessageBox.Show(e.Message, "Tourist Trophy Recomp");
            return 1;
        } finally {
            try { Directory.Delete(tmp, true); } catch (IOException) {}
        }
    }
}
