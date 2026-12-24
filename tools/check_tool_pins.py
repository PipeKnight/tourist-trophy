"""Reproduce the Windows tool pins from four original ZIPs, with no installed tools."""
import argparse
import hashlib
from pathlib import Path
import re
import zipfile

from launcher_zip import open_zip


def digest(stream):
    h = hashlib.sha256()
    while chunk := stream.read(1024 * 1024):
        h.update(chunk)
    return h.digest()


def verify(launcher, folders):
    source = (Path(__file__).resolve().parents[1] / "packaging/ToolIntegrity.cs").read_text()
    pins = dict(re.findall(r'\{"([\w-]+)", "([0-9a-f]{64})"\}', source))
    with open_zip(launcher) as payload:
        script = payload.read("portable.ps1").decode("utf-8-sig")
    specs = re.findall(r"@\{ Name = '([^']+)'.*?File = '([^']+)'.*?Sha256 = '([a-f0-9]{64})'.*?Top = '([^']*)'",
                       script, re.S)
    if len(specs) != 4 or {s[0] for s in specs} != pins.keys():
        raise ValueError("Unexpected portable bootstrap inventory")
    archives = []
    for name, filename, expected, top in specs:
        path = next((p / filename for p in folders if (p / filename).is_file()), None)
        if not path:
            raise FileNotFoundError(filename)
        with path.open("rb") as stream:
            if digest(stream).hex() != expected:
                raise ValueError(f"Incorrect archive digest for {filename}")
        tree = hashlib.sha256()
        prefix = top + "/" if top else ""
        with zipfile.ZipFile(path) as archive:
            files = sorted(n for n in archive.namelist() if not n.endswith("/"))
            for entry in files:
                if not entry.startswith(prefix):
                    raise ValueError(entry)
                tree.update(entry.removeprefix(prefix).encode("ascii") + b"\0")
                with archive.open(entry) as stream:
                    tree.update(digest(stream))
        value = tree.hexdigest()
        print(name, len(files), value, flush=True)
        if value != pins[name]:
            raise ValueError(f"Unexpected tree digest for {filename}")
        archives.append(path)
    return archives


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("launcher", type=Path)
    parser.add_argument("folders", type=Path, nargs="+")
    args = parser.parse_args()
    verify(args.launcher, args.folders)
