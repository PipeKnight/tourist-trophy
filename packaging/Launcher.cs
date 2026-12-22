using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Text.RegularExpressions;
using System.Windows.Forms;

[assembly: AssemblyTitle("Tourist Trophy Recomp")]
[assembly: AssemblyProduct("Tourist Trophy Recomp")]
[assembly: AssemblyVersion("0.1.0.0")]
[assembly: AssemblyInformationalVersion("0.1.0-dev")]

class Launcher {
    static string Quote(string value) {
        return "\"" + Regex.Replace(value, "(\\\\*)(\"|$)", m =>
            m.Groups[1].Value + m.Groups[1].Value + (m.Groups[2].Length == 0 ? "" : "\\\"")) + "\"";
    }

    static int Run(string file, List<string> args) {
        var start = new ProcessStartInfo(file, String.Join(" ", args.ConvertAll(Quote)));
        start.UseShellExecute = false;
        using (var child = Process.Start(start)) {
            child.WaitForExit();
            return child.ExitCode;
        }
    }

    [STAThread]
    static int Main(string[] command) {
        var args = new List<string>(command);
        if (args.Contains("--version")) {
            Console.WriteLine("Tourist Trophy Recomp 0.1.0-dev");
            return 0;
        }
        bool interactive = args.Count == 0;
        if (interactive) {
            using (var dialog = new OpenFileDialog()) {
                dialog.Title = "Select your Tourist Trophy USA disc image";
                dialog.Filter = "PS2 DVD image|*.iso";
                if (dialog.ShowDialog() != DialogResult.OK) return 0;
                args.AddRange(new[] {"--disc", dialog.FileName});
            }
        }
        string tmp = Path.Combine(Path.GetTempPath(), "tt-" + Guid.NewGuid().ToString("N"));
        try {
            Directory.CreateDirectory(tmp);
            using (var resource = Assembly.GetExecutingAssembly().GetManifestResourceStream("Support"))
            using (var archive = new ZipArchive(resource)) {
                archive.ExtractToDirectory(tmp);
            }
            int discIndex = args.IndexOf("--disc") + 1;
            if (discIndex == 0 || discIndex >= args.Count) throw new ArgumentException("Expected --disc IMAGE.iso");
            string tool = Path.Combine(tmp, "tt-disc.exe");
            int status = Run(tool, new List<string> { args[discIndex], Path.Combine(tmp, "check") });
            if (status != 0 || args.Contains("--inspect-disc")) return status;
            string data = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                                       "TouristTrophyRecomp");
            int overrideIndex = args.IndexOf("--data-dir") + 1;
            if (overrideIndex > 0) data = Path.GetFullPath(args[overrideIndex]);
            Environment.SetEnvironmentVariable("TT_DATA", data);
            string portable = Path.Combine(data, "cache", "portable");
            string powershell = Path.Combine(Environment.SystemDirectory, @"WindowsPowerShell\v1.0\powershell.exe");
            if (!args.Contains("--direct")) {
                status = Run(powershell, new List<string> {"-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                    "RemoteSigned", "-File", Path.Combine(tmp, "portable.ps1"), "-Dir", portable});
                if (status != 0) return status;
            }
            var path = new List<string>();
            foreach (string sub in new[] {@"llvm-mingw\bin", @"cmake\bin", "ninja", "python", @"mingit\cmd"})
                path.Add(Path.Combine(portable, sub));
            path.Add(Environment.SystemDirectory);
            Environment.SetEnvironmentVariable("PATH", String.Join(";", path));
            Environment.SetEnvironmentVariable("CXX", "clang++");
            args.InsertRange(0, new[] {"-I", "-B", Path.Combine(tmp, @"tools\desktop.py"),
                "--gt4", Path.Combine(tmp, "gt4"), "--disc-tool", tool});
            return Run(Path.Combine(portable, @"python\python.exe"), args);
        } catch (Exception e) {
            Console.Error.WriteLine(e.Message);
            if (interactive) MessageBox.Show(e.Message, "Tourist Trophy Recomp");
            return 1;
        } finally {
            try { Directory.Delete(tmp, true); } catch (IOException) {}
        }
    }
}
