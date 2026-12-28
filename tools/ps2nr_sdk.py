"""Reproduce the game SDK from a local checkout of PipeKnight/ps2nr."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

GAME = "tourist-trophy"
REV = "ead305f033643cf9d3239cf90acc2fb676a5052e"
SHA256 = "a67ea43d9ee7420034729e6e7a7cbd55240a98f84c107f3846daac7070e3aa74"
ROOT = Path(__file__).resolve().parents[1]
NAME = f"ps2-native-recomp-{REV}"
SOUND_PATCH = ROOT / "patches/ps2nr-v13-sound.patch"
# These four outputs were tested against the previous v13 reader.
SOUND_SOURCES = {
    "runtime/include/ps2/state.hpp": "a1bce2483e3d9a94c853673a43275ae5511ef2a8535bb78988052ecbc7b6db9a",
    "runtime/src/iop/spu2.hpp": "b3acda043012148afc2b14dae87dd30c419cbf36308fa179eb01ed502fca3a33",
    "runtime/src/iop/spu2.cpp": "0515e01726069055061d3cebc4d2c4d3d777e883151bd0ac8b5cd65f355816f2",
    "runtime/src/system.cpp": "c782c92b64a891b18e48652c5ec833c7eaf431c1e26581f5de176a6e598737c5",
}


def build_id():
    return REV + "-" + hashlib.sha256(SOUND_PATCH.read_bytes()).hexdigest()[:12]


def apply_sound(source):
    subprocess.run(["git", "-c", "core.autocrlf=false", "apply", "--no-index", SOUND_PATCH],
                   cwd=source, check=True)
    for name, digest in SOUND_SOURCES.items():
        if hashlib.sha256((source / name).read_bytes()).hexdigest() != digest:
            raise RuntimeError(f"Unexpected v13 sound patch result: {name}")


def obtain(path):
    path = Path(path).resolve()
    if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == SHA256:
        return path
    bundle = ROOT / "ps2nr-sdk.zip"
    if bundle.is_file():
        if hashlib.sha256(bundle.read_bytes()).hexdigest() != SHA256:
            raise RuntimeError("Bundled ps2nr SDK verification failed")
        return bundle
    src = Path(os.environ.get("PIPEKNIGHT_PS2_SOURCE", ROOT.parent / "ps2nr")).resolve()
    if not (src / ".git").exists():
        raise RuntimeError("Clone PipeKnight/ps2nr beside the game or set PIPEKNIGHT_PS2_SOURCE")
    # Execute the pinned exporter even when the working tree is ahead.
    code = subprocess.check_output(["git", "-C", src, "show", REV + ":scripts/export_backend.py"])
    subprocess.run([sys.executable, "-I", "-c",
                    "__file__='scripts/export_backend.py';exec(compile(" + repr(code) +
                    ",__file__,'exec'))", GAME, REV, path, "--sha256", SHA256], cwd=src, check=True)
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise RuntimeError("ps2nr archive verification failed")
    return path


def prepare(folder):
    folder = Path(folder)
    destination = folder / NAME
    marker = destination / "PIPEKNIGHT"
    if destination.exists():
        if marker.read_text().splitlines() != [GAME, REV]:
            raise RuntimeError(f"Unexpected backend in {destination}")
        return destination
    folder.mkdir(parents=True, exist_ok=True)
    archive = obtain(folder / (NAME + ".zip"))
    with tempfile.TemporaryDirectory(dir=folder) as temp, zipfile.ZipFile(archive) as z:
        z.extractall(temp)
        source = Path(temp) / NAME
        apply_sound(source)
        for script in source.rglob("*.sh"):
            script.chmod(0o755)
        source.rename(destination)
    return destination


if __name__ == "__main__":
    print(obtain(sys.argv[1] if len(sys.argv) > 1 else ROOT / "local/setup" / (NAME + ".zip")))
