using System;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;

// Compiled into the launcher. The installer and direct entry point share the
// same trust root, independent of all writable files in the portable folder.
public static class ToolIntegrity {
    // See tools/check_tool_pins.py for the archive-to-tree conversion.
    static readonly Dictionary<string, string> Pins = new Dictionary<string, string> {
        {"llvm-mingw", "308725e99ff80c326acb8785a0ebef33aaeccd54e1445fb9641beefbd5f79939"},
        {"cmake", "b9ec85ee82cb8fc85a20defeb54febcf4caec38c7ce879a5235bf6fc68c7af22"},
        {"ninja", "1a2401bba7ed68a72c39803d3d7c43cdfcb55ceb8df94a76910a99c653de1eaf"},
        {"python", "312b5c5fed435f852ddb62aa917562357a5c660b7d0064d4df9770952f029219"}
    };

    static void CheckLink(FileSystemInfo item) {
        if ((item.Attributes & FileAttributes.ReparsePoint) != 0)
            throw new IOException("Refusing a link in the tool cache: " + item.FullName);
    }

    static void Collect(DirectoryInfo dir, int prefix, SortedDictionary<string, FileInfo> files) {
        CheckLink(dir);
        foreach (var item in dir.EnumerateFileSystemInfos()) {
            CheckLink(item);
            if (item is DirectoryInfo) {
                Collect((DirectoryInfo)item, prefix, files);
            } else {
                string path = item.FullName.Substring(prefix).Replace('\\', '/');
                if (path != ".installed") files.Add(path, (FileInfo)item);
            }
        }
    }

    public static bool Matches(string root, string name) {
        string expected = Pins[name];
        var dir = new DirectoryInfo(root);
        if (!dir.Exists) return false;
        var files = new SortedDictionary<string, FileInfo>(StringComparer.Ordinal);
        Collect(dir, dir.FullName.Length + 1, files);
        // Hash large trees concurrently, then combine in the same order as
        // the pinned ZIP. Limit concurrent reads on a cold desktop cache.
        var items = new List<KeyValuePair<string, FileInfo>>(files);
        var digests = new byte[items.Count][];
        Parallel.For(0, items.Count, new ParallelOptions { MaxDegreeOfParallelism = 4 },
            () => new SHA256CryptoServiceProvider(),
            (i, state, hash) => {
                using (var input = items[i].Value.OpenRead())
                    digests[i] = hash.ComputeHash(input);
                return hash;
            }, hash => hash.Dispose());
        using (var sha = SHA256.Create())
        using (var tree = new MemoryStream()) {
            for (int i = 0; i < items.Count; i++) {
                byte[] path = Encoding.UTF8.GetBytes(items[i].Key);
                tree.Write(path, 0, path.Length);
                tree.WriteByte(0);
                tree.Write(digests[i], 0, digests[i].Length);
            }
            tree.Position = 0;
            string actual = BitConverter.ToString(sha.ComputeHash(tree)).Replace("-", "");
            return String.Equals(expected, actual, StringComparison.OrdinalIgnoreCase);
        }
    }

    public static void CheckRoot(string portable) {
        var dir = new DirectoryInfo(portable);
        if (dir.Exists) CheckLink(dir);
    }

    public static void Verify(string portable) {
        CheckRoot(portable);
        foreach (string name in Pins.Keys)
            if (!Matches(Path.Combine(portable, name), name))
                throw new IOException("Missing or damaged " + name + " tools. Please run --prepare to repair the cache.");
    }
}
