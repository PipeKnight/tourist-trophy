"""Build developer installers from a strict list of non-game inputs."""
import argparse
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

import backend
from build import EXE, GT4, ROOT, build_disc_tool, dependency, run
from translate import fingerprint


VERSION = "1.0.2"
NAME = "TouristTrophy"
PROFILE = ROOT / "recomplauncher.json"
LAUNCH = ROOT / "packaging"
ART = ROOT / "store-art"
# The tools that run on the player's computer: desktop.py and everything it imports or starts.
TOOLS = tuple(f"tools/{name}.py" for name in
              ("desktop", "together", "backend", "build", "picture_format", "vectors", "routes", "field_audio", "probe", "translate"))


# The setup script takes its check of the build tools out of the EXE, as bytes: .NET refuses to load a file by its path when
# Windows marked it as downloaded from the internet. As in my WRC: Rally Evolved port, 4436a1b, like the patience in Move-ToolFolder.
VERIFIER = """# A virus scanner can hold the files of a folder for a moment. Windows does not move the folder then.
function Move-ToolFolder([string]$From, [string]$To) {
    for ($try = 1; ; $try++) {
        try { [IO.Directory]::Move($From, $To); return }
        catch [IO.IOException] { if ($try -ge 20) { throw } }
        catch [UnauthorizedAccessException] { if ($try -ge 20) { throw } }
        Start-Sleep -Milliseconds 500
    }
}

[void][Reflection.Assembly]::Load([IO.File]::ReadAllBytes([IO.Path]::GetFullPath($Launcher)))
[ToolIntegrity]::CheckRoot($Dir)
[ToolIntegrity]::CheckRoot($archives)
function Is-Installed($tool) {
    [ToolIntegrity]::Matches((Join-Path $Dir $tool.Name), $tool.Name)
}

"""


def portable_installer(source):
    # Keep the pinned downloader and archive verification. The game doesn't
    # need the donor's developer shell, Bash, BusyBox or Unix build scripts.
    script = (source / "scripts/portable.ps1").read_text(encoding="utf-8-sig")
    script = script[script.index("param("):]
    # The launcher's private support folder is removed after each invocation.
    # Keep manual downloads in the persistent player cache instead.
    script = script.replace("$repo = Split-Path -Parent $PSScriptRoot", "$repo = Split-Path -Parent $Dir")
    script = script[:script.index("    @{ Name = 'mingit'")].rstrip().removesuffix(",") + "\n)\n" + \
        script[script.index("# Space to have free"):]
    script = script[:script.index("    if ($tool.Name -eq 'mingit')")] + \
        script[script.index("    Set-Content -LiteralPath (Marker $tool)"):]
    script = script[:script.index("function Write-EnvFiles")] + script[script.index("function Show-Version"):]
    # Load the same pinned verifier as --direct, before any cached tool runs.
    # Verify a replacement in staging before the original is removed. Keep
    # .installed for old launchers only. Never count it as evidence of integrity.
    script = script.replace("param(", "param(\n    [Parameter(Mandatory=$true)][string]$Launcher,", 1)
    start = script.index("function Is-Installed(")
    script = script[:start] + VERIFIER + script[script.index("function Download-File(", start):]
    replace = script.index("    if (Test-Path -LiteralPath $target)")
    end = script.index("    Set-Content -LiteralPath (Marker $tool)", replace)
    script = script[:replace] + """    if (![ToolIntegrity]::Matches($root, $tool.Name)) {
        Fail "Integrity check failed after unpacking $($tool.Name). Original tools preserved."
    }
    $backup = $null
    if (Test-Path -LiteralPath $target) {
        $backup = "$target.invalid-$([Guid]::NewGuid().ToString('N'))"
        Move-ToolFolder $target $backup
        Say "  kept previous tool folder at $backup"
    }
    try { Move-ToolFolder $root $target }
    catch {
        if ($backup) { Move-ToolFolder $backup $target }
        throw
    }
    if (Test-Path -LiteralPath $scratch) { Remove-Item -LiteralPath $scratch -Recurse -Force }
""" + script[end:]
    script = script.replace("$scratch = Join-Path $Dir '.unpack'",
                            "$scratch = Join-Path $Dir ([IO.Path]::GetRandomFileName())")
    # Avoid hashing the same 18k files twice in Main.
    script = script.replace("if (-not $Force -and (Is-Installed $tool))", "if ($todo -notcontains $tool)")
    if script.count("[ToolIntegrity]::Matches") != 2 or "$todo -notcontains" not in script:
        raise RuntimeError("Unexpected portable integrity checks")
    script = "\n".join(line for line in script.splitlines() if not line.strip().startswith(
        ("Write-EnvFiles", "Show-Version 'bash'", "Show-Version 'busybox'", "Say 'Next:", "Say '  bash ")))
    # Progress for the launcher: Python is not there yet, and the download takes minutes on a slow line. As in my Initial D port.
    report = script[script.index("                if ($ForApp -and"):script.index("                if ($total -gt 5MB")]
    script = script.replace(report, """                if ($done -ge $lastBytes + 5000000 -or $done -eq $total) {
                    $lastBytes = $done
                    Show-Progress $tool $done 'Downloading'
                }
""")
    script = script.replace("            $lastBytes = -1000\n", "            $lastBytes = $done\n")
    script = script.replace("        Say '  unpacking'\n", "        Say '  unpacking'\n        Show-Progress $tool $tool.Size 'Unpacking'\n")
    script = script.replace("function Marker(", """function Show-Progress($tool, [int64]$bytes, [string]$what) {
    $before = [int64]0; $all = [int64]0
    foreach ($one in $tools) { if ($one.Name -eq $tool.Name) { $before = $all }; $all += $one.Size }
    Say ([string]::Format([Globalization.CultureInfo]::InvariantCulture, 'progress {0:0.00} {1} build tools, {2} of {3} MB',
        0.02 * ($before + $bytes) / $all, $what, [Math]::Floor(($before + $bytes) / 1000000), [Math]::Floor($all / 1000000)))
}

function Marker(""", 1)
    if script.count("Show-Progress $tool") != 2:
        raise RuntimeError("Unexpected portable download report")
    if "bypass" in script.lower() or script.count("    @{ Name = '") != 4:
        raise RuntimeError("Unexpected portable bootstrap")
    return script + "\n"


def source_bytes(path):
    # git apply and checkout can inherit core.autocrlf on the build host.
    # Normalize only the allowlisted text inputs, before hashing or shipping.
    return path.read_bytes().replace(b"\r\n", b"\n")


def runtime_bundle(dest, work):
    # Export the pinned game profile once at package time. Ship only build inputs.
    # Fixed ZIP metadata keeps the player's cache key stable across repacks.
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        src = Path(tmp) / "native"
        backend.prepare(src, work / "downloads", source_only=True)
        paths = [src / "CMakeLists.txt", src / "LICENSE", src / "PIPEKNIGHT", src / "host/rcheevos-LICENSE.txt"]
        for folder in ("cmake", "runtime", "recomp", "host", "tests"):
            paths.extend(p for p in (src / folder).rglob("*") if p.is_file() and
                         (p.suffix in (".cmake", ".cpp", ".hpp", ".wgsl", ".inc") or
                          p.name in ("LICENSE", "NOTICE")))
        with zipfile.ZipFile(dest / backend.BUNDLE.name, "w") as archive:
            for path in sorted(paths, key=lambda p: p.relative_to(src).as_posix()):
                archive.writestr(zipfile.ZipInfo(path.relative_to(src).as_posix()),
                                 source_bytes(path), compress_type=zipfile.ZIP_DEFLATED)
        if os.name == "nt":
            (dest / "portable.ps1").write_text(portable_installer(src), encoding="utf-8-sig")


def support(dest, work, gt4, tool):
    dest.mkdir(parents=True)
    if not gt4:
        gt4 = dependency(work / "gt4", "AlexWooz/gt4-staticrecomp", GT4)
    if not tool:
        tool = build_disc_tool(gt4, work)
    shutil.copy2(tool, dest / ("tt-disc" + EXE))
    runtime_bundle(dest, work)
    for path in [ROOT / "LICENSE", backend.PATCH / "LICENSE",
                 *(ROOT / name for name in TOOLS)]:
        target = dest / path.relative_to(ROOT)
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(source_bytes(path))
    (dest / "gt4/scripts").mkdir(parents=True)
    for name in ("LICENSE", "scripts/spec2_entry_seeds.py", "scripts/ee_entry_ledger.py", "scripts/ee_symbols.py"):
        (dest / "gt4" / name).write_bytes(source_bytes(gt4 / name))
    (dest / "VERSION").write_text(VERSION + "\n", newline="\n")


def smoke(program, temp):
    version = subprocess.check_output([program, "--version"], text=True).strip()
    if version != "Tourist Trophy Recomp " + VERSION:
        raise RuntimeError(f"Unexpected version: {version}")
    help_text = subprocess.check_output([program, "--help"])
    for flag in (b"--prepare", b"--direct", b"--controls", b"--quick-start", b"--vsync"):
        if flag not in help_text:
            raise RuntimeError(f"Missing player option {flag!r} in {program.name}")
    wrong = temp / "not a DVD [test].iso"
    wrong.write_bytes(b"invalid")
    check = subprocess.run([program, "--inspect-disc", "--disc", wrong], capture_output=True)
    if not check.returncode or b"Error:" not in check.stderr:
        raise RuntimeError(f"Expected a disc inspection error, got {check}")
    print(f"{version}: {program.name} started and rejected the invalid disc")


def windows(stage, app, output):
    payload = shutil.make_archive(str(stage / "support"), "zip", app / "support")
    csc = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    binary = output / f"{NAME}-Windows-x64.exe"
    run(csc, "/nologo", "/target:exe", "/platform:x64", "/optimize+", "/r:System.Windows.Forms.dll",
        "/r:System.IO.Compression.dll", "/r:System.IO.Compression.FileSystem.dll",
        f"/win32icon:{ART / 'icon.ico'}", f"/resource:{payload},Support", f"/out:{binary}", LAUNCH / "Launcher.cs", LAUNCH / "ToolIntegrity.cs")
    bundle = output / f"{NAME}-Easy-Setup-Windows-x64.zip"
    with zipfile.ZipFile(bundle, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.write(binary, binary.name)
        z.write(PROFILE, PROFILE.name)
    with zipfile.ZipFile(bundle) as z:
        z.extractall(stage / "extracted")
    extracted = stage / "extracted" / binary.name
    if fingerprint(extracted) != fingerprint(binary):
        raise RuntimeError("The ZIP contains a different executable")
    smoke(extracted, stage)
    return [binary, bundle]


def linux(stage, app, output, cache):
    shutil.copyfile(LAUNCH / "AppRun", app / "AppRun")
    (app / "AppRun").chmod(0o755)
    app_id = "io.github.PipeKnight.TouristTrophy"
    desktop = app / "usr/share/applications" / (app_id + ".desktop")
    desktop.parent.mkdir(parents=True)
    desktop.write_text("[Desktop Entry]\nType=Application\nName=Tourist Trophy Recomp\n"
                       "Exec=AppRun\nIcon=tt\nCategories=Game;SportsGame;\nTerminal=true\n")
    (app / desktop.name).symlink_to(desktop.relative_to(app))
    shutil.copyfile(ART / "icon.png", app / "tt.png")
    (app / ".DirIcon").symlink_to("tt.png")
    shutil.copyfile(PROFILE, app / PROFILE.name)  # RecompLauncher reads it from the AppImage or the archive
    metainfo = app / "usr/share/metainfo"
    metainfo.mkdir(parents=True)
    shutil.copyfile(LAUNCH / "tt.appdata.xml", metainfo / (app_id + ".appdata.xml"))
    prefix = "https://github.com/AppImage/"
    tool = backend.fetch(cache, "appimagetool", prefix + "appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage",
                         "e8c1169c4af66c3184d7ee110713d4be04befe671fa358e2c1591ee840553b03")
    runtime = backend.fetch(cache, "runtime-x86_64", prefix + "type2-runtime/releases/download/continuous/runtime-x86_64",
                            "617aa77314d57c8b8e4fae9c3f0b35af7b30d5529cb69e98f64f92510ed98a46")
    tool.chmod(0o755)
    image = output / f"{NAME}-Linux-x64.AppImage"
    bundle = output / f"{NAME}-Linux-x64.tar.gz"
    os.environ.update(ARCH="x86_64", APPIMAGE_EXTRACT_AND_RUN="1")
    run(tool, "--runtime-file", runtime, app, image)
    with tarfile.open(bundle, "w:gz") as archive:
        archive.add(app, arcname=NAME)
    run("tar", "-xzf", bundle, "-C", stage)
    smoke(stage / NAME / "AppRun", stage)
    smoke(image, stage)
    return [image, bundle]


def macos(stage, app, output):
    contents = stage / "distribution" / f"{NAME}.app/Contents"
    folder = contents / "MacOS"
    folder.mkdir(parents=True)
    (app / "support").rename(contents / "Resources")
    shutil.copyfile(LAUNCH / "AppRun", contents / "Resources/AppRun")
    icon = contents / "Resources/AppIcon.icns"
    shutil.copyfile(ART / "icon.icns", icon)
    run("iconutil", "-c", "iconset", "-o", stage / "AppIcon.iconset", icon)  # fails if macOS cannot read the icon
    run("clang", "-arch", "arm64", "-mmacosx-version-min=15.0", "-Wall", "-Werror",
        LAUNCH / "MacLauncher.c", "-o", folder / NAME)
    (contents / "Info.plist").write_bytes(plistlib.dumps({
        "CFBundleName": "Tourist Trophy Recomp", "CFBundleExecutable": NAME,
        "CFBundleIdentifier": "io.github.pipeknight.tourist-trophy", "CFBundlePackageType": "APPL",
        "CFBundleIconFile": "AppIcon",
        "CFBundleShortVersionString": VERSION.split("-")[0], "CFBundleVersion": "1",
        "LSMinimumSystemVersion": "15.0",
    }))
    image = output / f"{NAME}-macOS-arm64.dmg"
    run("codesign", "--force", "--sign", "-", contents.parent)
    run("codesign", "--verify", "--strict", contents.parent)
    run("hdiutil", "create", "-quiet", "-ov", "-volname", NAME, "-srcfolder", stage / "distribution",
        "-format", "UDZO", image)
    mount = stage / "mount"
    run("hdiutil", "attach", "-readonly", "-nobrowse", "-mountpoint", mount, image)
    try:
        smoke(mount / f"{NAME}.app/Contents/MacOS" / NAME, stage)
    finally:
        run("hdiutil", "detach", "-quiet", mount)
    bundle = output / f"{NAME}-macOS-arm64.zip"
    with zipfile.ZipFile(bundle, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.write(PROFILE, PROFILE.name)
        for path in sorted(contents.rglob("*")):
            if path.is_file():
                z.write(path, path.relative_to(stage / "distribution"))
    extracted = stage / "unpacked"
    run("unzip", "-q", bundle, "-d", extracted)
    unpacked = extracted / f"{NAME}.app"
    run("codesign", "--verify", "--strict", unpacked)
    smoke(unpacked / "Contents/MacOS" / NAME, stage)
    return [image, bundle]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=ROOT / "local")
    parser.add_argument("--gt4", type=Path)
    parser.add_argument("--disc-tool", type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    output = work / "packages"
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work, prefix="install test [QA] ") as tmp:
        stage = Path(tmp)
        app = stage / "AppDir"
        support(app / "support", work, args.gt4, args.disc_tool)
        if sys.platform == "win32":
            files = windows(stage, app, output)
        elif sys.platform == "linux":
            files = linux(stage, app, output, work / "downloads")
        else:
            files = macos(stage, app, output)
    sums = "".join(f"{fingerprint(f)}  {f.name}\n" for f in files)
    (output / "SHA256SUMS").write_text(sums, newline="\n")
    print(sums)


if __name__ == "__main__":
    main()
