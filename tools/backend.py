"""Prepare the pinned desktop runtime and SDKs without any game data."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import together


ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches"
BUNDLE = ROOT / "runtime.zip"
REV = "157e1781de61c1b338986a8f6350024838c048f1"
ARCHIVE = f"ps2-native-recomp-{REV}.zip"
ORIGIN = f"https://codeload.github.com/exoteric33/ps2-native-recomp/zip/{REV}"
SHA256 = "4548f2b3354bb7cd10a42e93b1769ac4d21f69a1f22037f41a8b12a3c146dc4e"
GPU = {
    "win32": ("windows-x86_64-gnu", "d471e3614733c1d4ddd61bfd19868356477d0d37bf531bf8c6cb64a7f579bd2a"),
    "linux": ("linux-x86_64", "95a4d90c071005a98d03eab348beaa6b07e16eb00d1dcdb9f8348f75eb97ec5a"),
    "darwin": ("macos-aarch64", "a5797a37b1adf720bcd5dcffb291edbbd5b7b14be0a3874c28e6393a655a7a3e"),
}


def fetch(cache, name, url, expected):
    cache.mkdir(parents=True, exist_ok=True)
    target = cache / name
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == expected:
            return target
        # A truncated SDK cache must not poison every subsequent --prepare.
        source = Path(tmp) / name
        together.run(["curl", "-fLsS", "--retry", "3", "-o", source, url])
        if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            raise RuntimeError(f"Incorrect SHA-256 for {source}")
        source.replace(target)
    return target


def sdks(cache, out):
    platform, sha = GPU[sys.platform]
    name = f"wgpu-{platform}-release.zip"
    base = "https://github.com/gfx-rs/wgpu-native/releases/download/v29.0.1.1/"
    with zipfile.ZipFile(fetch(cache, name, base + name, sha)) as archive:
        archive.extractall(out / "wgpu-native")
    if sys.platform == "win32":
        name = "SDL2-devel-2.32.10-mingw.zip"
        url = "https://github.com/libsdl-org/SDL/releases/download/release-2.32.10/"
        sha = "f15cff5fca62ec9381a016ef1d42a95c638cd72d2f226ba5781c76fe43dbd1ac"
        with zipfile.ZipFile(fetch(cache, name, url + name, sha)) as archive:
            archive.extractall(out)
        (out / "SDL2-2.32.10/x86_64-w64-mingw32").rename(out / "sdl2")
        shutil.rmtree(out / "SDL2-2.32.10")
        name = "dxc_2026_09_29.zip"
        url = "https://github.com/microsoft/DirectXShaderCompiler/releases/download/v1.9.2609/"
        sha = "ad31b1fc8443175d204f77a611fdb3ef2ec42759bdc2f1167368de24a4a7e7f1"
        with zipfile.ZipFile(fetch(cache, name, url + name, sha)) as archive:
            dxc = out / "dxc"
            dxc.mkdir()
            for entry in archive.namelist():
                relative = Path(entry.replace("\\", "/"))
                if (relative.as_posix() in ("bin/x64/dxcompiler.dll", "bin/x64/dxil.dll")
                        or relative.name.startswith(("LICENSE", "LICENCE"))):
                    (dxc / relative.name).write_bytes(archive.read(entry))


def patches():
    return [PATCH / name for name in (PATCH / "order.txt").read_text().splitlines()]


def revision():
    digest = hashlib.sha256(SHA256.encode())
    digest.update(hashlib.sha256(Path(__file__).read_bytes()).digest())
    if BUNDLE.is_file():
        # A change in the packager's compression library can change every
        # archive byte without changing any source used to compile the game.
        with zipfile.ZipFile(BUNDLE) as archive:
            for entry in sorted(archive.infolist(), key=lambda e: e.filename):
                digest.update(entry.filename.encode() + b"\0")
                digest.update(hashlib.sha256(archive.read(entry)).digest())
    else:
        for path in patches():
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def prepare(dest, cache, source_only=False):
    version = revision() + ("-source" if source_only else "-" + sys.platform)
    marker = dest / ".tt-backend"
    if dest.exists():
        if marker.is_file() and marker.read_text() == version:
            return
        raise RuntimeError(f"Use a new directory for the changed backend: {dest}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        source = Path(tmp) / ARCHIVE[:-4]
        if BUNDLE.is_file():
            with zipfile.ZipFile(BUNDLE) as archive:
                archive.extractall(source)
        else:
            with zipfile.ZipFile(fetch(cache, ARCHIVE, ORIGIN, SHA256)) as archive:
                archive.extractall(tmp)
            # A parent checkout can otherwise make git skip patches silently.
            env = dict(os.environ, GIT_CEILING_DIRECTORIES=str(Path(tmp).resolve()))
            for path in patches():
                subprocess.run(["git", "apply", "--no-index", "--whitespace=nowarn", path],
                               cwd=source, env=env, check=True)
        if not (source / "host/auto_scale.hpp").is_file() or not (source / "host/wheel.hpp").is_file():
            raise RuntimeError("Desktop patches were skipped")
        if not source_only:
            sdks(cache, source / "third_party")
        (source / marker.name).write_text(version)
        source.rename(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--downloads", type=Path, default=ROOT / "local/downloads")
    parser.add_argument("--source-only", action="store_true")
    args = parser.parse_args()
    prepare(args.destination.resolve(), args.downloads.resolve(), args.source_only)
