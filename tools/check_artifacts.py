"""Verify an unpacked Actions run against its source checkout, without game files."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import plistlib
import re
import struct
import subprocess
import tarfile
import zipfile

import ps2nr_sdk
from launcher_zip import open_zip
from package import PROFILE, ROOT, TOOLS, VERSION, source_bytes
from translate import fingerprint


EXE = "TouristTrophy-Windows-x64.exe"
EASY = "TouristTrophy-Easy-Setup-Windows-x64.zip"
TAR = "TouristTrophy-Linux-x64.tar.gz"
MAC = "TouristTrophy-macOS-arm64.zip"
EXPECTED = {"Windows-X64": {EXE, EASY}, "Linux-X64": {TAR, "TouristTrophy-Linux-x64.AppImage"},
            "macOS-ARM64": {"TouristTrophy-macOS-arm64.dmg", MAC}}
# The support files of all three systems. tests/test_package.py compares them with what package.py packs.
COMMON = {*TOOLS, "LICENSE", "patches/LICENSE", "gt4/LICENSE", "VERSION", "runtime.zip",
          "gt4/scripts/ee_entry_ledger.py", "gt4/scripts/ee_symbols.py", "gt4/scripts/spec2_entry_seeds.py"}


def sources(payload):
    with zipfile.ZipFile(io.BytesIO(payload)) as runtime:
        names = runtime.namelist()
        for name, digest in ps2nr_sdk.SOUND_SOURCES.items():
            if hashlib.sha256(runtime.read(name)).hexdigest() != digest:
                raise RuntimeError(f"Wrong v13 sound state implementation: {name}")
        if len(set(names)) != len(names) or not {"CMakeLists.txt", "LICENSE", "runtime/src/ipu/ipu.cpp",
                                                "PIPEKNIGHT", "host/rcheevos-LICENSE.txt",
                                                "host/main.cpp", "host/window.cpp"} <= set(names):
            raise RuntimeError("Incomplete or duplicate runtime inputs")
        # This SDK exports its own MIT IPU implementation. Check the game
        # marker and both license texts against the verified SDK archive.
        source = ps2nr_sdk.obtain(ROOT / "local/downloads" / (ps2nr_sdk.NAME + ".zip"))
        with zipfile.ZipFile(source) as sdk:
            for name in ("PIPEKNIGHT", "LICENSE", "host/rcheevos-LICENSE.txt"):
                expected = sdk.read(f"{ps2nr_sdk.NAME}/{name}").replace(b"\r\n", b"\n")
                if runtime.read(name) != expected:
                    raise RuntimeError(f"Unexpected SDK input: {name}")
        for name in names:
            path = Path(name)
            if (path.anchor or ".." in path.parts or "\\" in name or
                    (name not in ("CMakeLists.txt", "LICENSE", "PIPEKNIGHT", "host/rcheevos-LICENSE.txt") and
                     (path.parts[0] not in ("host", "runtime", "recomp", "tests", "cmake") or
                      (path.suffix not in (".hpp", ".cpp", ".inc", ".wgsl", ".cmake") and
                       path.name not in ("LICENSE", "NOTICE"))))):
                raise RuntimeError(f"Unexpected runtime file: {name}")
        return {name: hashlib.sha256(runtime.read(name)).digest() for name in names}


def check_windows_icon(executable):
    # C# stores each ICO image as an individual RT_ICON resource.
    ico = (ROOT / "store-art/icon.ico").read_bytes()
    reserved, kind, count = struct.unpack_from("<HHH", ico)
    if reserved or kind != 1 or not count:
        raise RuntimeError("Invalid source ICO")
    for i in range(count):
        size, offset = struct.unpack_from("<II", ico, 6 + 16 * i + 8)
        if not size or offset + size > len(ico) or ico[offset:offset+size] not in executable:
            raise RuntimeError(f"Missing Windows icon image {i+1} of {count}")


def verify(root):
    files = {}
    for platform, expected in EXPECTED.items():
        folder = root / ("TouristTrophy-" + platform)
        lines = (folder / "SHA256SUMS").read_text().splitlines()
        if (len(lines) != len(expected) or {p.name for p in folder.iterdir()} != expected | {"SHA256SUMS"} or
                set(lines) != {f"{fingerprint(folder / name)}  {name}" for name in expected}):
            raise RuntimeError(f"Unexpected files or checksums in {folder}")
        for line in lines:
            print(line)
        files.update({name: folder / name for name in expected})
    with zipfile.ZipFile(files[EASY]) as archive:
        if (sorted(archive.namelist()) != sorted((EXE, PROFILE.name)) or
                archive.read(EXE) != files[EXE].read_bytes() or archive.read(PROFILE.name) != PROFILE.read_bytes()):
            raise RuntimeError("Easy Setup differs from portable EXE or profile")
    # .NET embeds the support ZIP as an assembly resource.
    check_windows_icon(files[EXE].read_bytes())
    with open_zip(files[EXE]) as archive:
        win = {p.filename: archive.read(p) for p in archive.infolist() if not p.is_dir()}
    with tarfile.open(files[TAR]) as archive:
        prefix = "TouristTrophy/support/"
        if (archive.getmember("TouristTrophy/.DirIcon").linkname != "tt.png" or
                archive.extractfile("TouristTrophy/tt.png").read() != (ROOT / "store-art/icon.png").read_bytes()):
            raise RuntimeError("Missing or invalid AppDir PNG icon")
        if archive.extractfile("TouristTrophy/" + PROFILE.name).read() != PROFILE.read_bytes():
            raise RuntimeError("Wrong or missing RecompLauncher profile in the Linux package")
        linux = {p.name[len(prefix):]: archive.extractfile(p).read() for p in archive
                 if p.isfile() and p.name.startswith(prefix)}
        if archive.extractfile("TouristTrophy/AppRun").read() != (ROOT / "packaging/AppRun").read_bytes():
            raise RuntimeError("Wrong Linux entry point")
    common = COMMON
    for system, found, expected in (("Windows", set(win), common | {"portable.ps1", "tt-disc.exe"}), ("Linux", set(linux), common | {"tt-disc"})):
        if found != expected:
            raise RuntimeError(f"Unexpected package support files for {system}: {sorted(found ^ expected)}")
    for name in common - {"runtime.zip"}:
        if win[name] != linux[name] or (name in TOOLS and win[name] != source_bytes(ROOT / name)):
            raise RuntimeError(f"Different package input: {name}")
    if win["VERSION"].decode().strip() != VERSION or b"bypass" in win["portable.ps1"].lower():
        raise RuntimeError("Version or bootstrap mismatch")
    inputs = sources(win["runtime.zip"])
    if inputs != sources(linux["runtime.zip"]):
        raise RuntimeError("Embedded runtime source mismatch")
    with zipfile.ZipFile(files[MAC]) as archive:
        prefix = "TouristTrophy.app/Contents/"
        resources = prefix + "Resources/"
        entry = prefix + "MacOS/TouristTrophy"
        expected = {PROFILE.name, entry, prefix + "Info.plist", prefix + "_CodeSignature/CodeResources"}
        expected.update(resources + name for name in common | {"tt-disc", "AppRun", "AppIcon.icns"})
        if sorted(archive.namelist()) != sorted(expected) or archive.read(PROFILE.name) != PROFILE.read_bytes():
            raise RuntimeError("Unexpected Mac bundle contents or profile")
        info = plistlib.loads(archive.read(prefix + "Info.plist"))
        if (info["CFBundleExecutable"] != "TouristTrophy" or
                info.get("CFBundleIconFile") != "AppIcon" or
                archive.read(resources + "AppIcon.icns") != (ROOT / "store-art/icon.icns").read_bytes() or
                info["CFBundleShortVersionString"] != VERSION.split("-")[0] or
                archive.read(resources + "AppRun") != source_bytes(ROOT / "packaging/AppRun")):
            raise RuntimeError("Wrong Mac entry point or version")
        for name in (entry, resources + "tt-disc"):
            if not (archive.getinfo(name).external_attr >> 16) & 0o100:
                raise RuntimeError(f"Missing execute permission: {name}")
            # A script or x86 helper can launch in CI but fail native bundle resolution.
            magic, cpu, _, kind = struct.unpack_from("<4I", archive.read(name))
            if (magic, cpu, kind) != (0xfeedfacf, 0x0100000c, 2):
                raise RuntimeError(f"Expected an arm64 Mach-O executable: {name}")
        if (any(archive.read(resources + name) != win[name] for name in common - {"runtime.zip"}) or
                sources(archive.read(resources + "runtime.zip")) != inputs):
            raise RuntimeError("Mac support files differ from Windows/Linux")
    programs = json.loads(PROFILE.read_bytes())
    if programs["start"].get("opens") != "game":
        raise RuntimeError("Missing direct launch declaration")
    for task, flag in (("prepare", "--prepare"), ("start", "--direct")):
        if programs[task]["args"] != [flag, "--disc", "{input:game}", "--data-dir", "{data}",
                                      "--setup-dir", "{data}/cache/setup"]:
            raise RuntimeError(f"Unexpected launcher arguments for {task}")
        if set(programs[task]["program"]) != {EXE, "TouristTrophy-Linux-x64.AppImage", "TouristTrophy.app"}:
            raise RuntimeError(f"Missing or unexpected launcher target for {task}")
    print(f"Both ZIP profiles match; {len(inputs)} matching Windows/Linux/macOS runtime files")
    return files


def verify_provenance(files, commit):
    """Require public main provenance for every download, pinned to one source commit."""
    repo = "PipeKnight/tourist-trophy"
    if not re.fullmatch("[0-9a-f]{40}", commit):
        raise ValueError("Provide the full source commit SHA")
    runs = None
    for path in sorted(files.values()):
        results = json.loads(subprocess.check_output([
            "gh", "attestation", "verify", path, "--repo", repo, "--format", "json",
            "--source-digest", commit, "--source-ref", "refs/heads/main",
            "--signer-workflow", f"{repo}/.github/workflows/host-tools.yml",
            "--deny-self-hosted-runners"]))
        digest = fingerprint(path)
        matches = set()
        for result in results:
            statement = result["verificationResult"]["statement"]
            if any(s["name"] == path.name and s["digest"]["sha256"] == digest for s in statement["subject"]):
                invocation = statement["predicate"]["runDetails"]["metadata"]["invocationId"]
                if re.fullmatch(rf"https://github\.com/{repo}/actions/runs/\d+/attempts/\d+", invocation):
                    matches.add(invocation.split("/attempts/")[0])
        runs = matches if runs is None else runs & matches
        if not runs:
            raise RuntimeError(f"No matching common Actions run for {path.name}")
    print(f"Verified {len(files)} packages from {commit}: {', '.join(sorted(runs))}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="directory populated by gh run download RUN -D DIR")
    parser.add_argument("--commit", help="also check GitHub provenance against this full commit SHA")
    args = parser.parse_args()
    files = verify(args.root)
    if args.commit:
        verify_provenance(files, args.commit)
