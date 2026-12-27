"""Rebuild the 76-patch source bundle and compare two packaged runtimes."""
import hashlib
import io
from pathlib import Path
import sys
import tempfile
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import backend
import check_artifacts
import package
from launcher_zip import open_zip


def sha(data):
    return hashlib.sha256(data).hexdigest()


def packaged(folder, expected):
    exe = folder / check_artifacts.EXE
    assert sha(exe.read_bytes()) == expected
    with open_zip(exe) as z:
        assert z.read("tools/backend.py") == package.source_bytes(Path(backend.__file__))
        return z.read("runtime.zip")


def check(previous, candidate):
    assert not backend.BUNDLE.exists()
    patches = backend.patches()
    assert len(patches) == len(set(patches)) == 76
    assert backend.revision() == "d389fee4726a75439876d7e451184b87ebbcb878ff0dd91343e980982ec84ac8"
    print("Source revision", backend.revision())
    old = packaged(previous, "054406b342cfca54c52e504644065643d4294420a17bc10afbacaac9c5de6a8d")
    new = packaged(candidate, "39d9c74c0ecd868f4bd90ca16d62a07f9402959a88001f80a367bd599c94cf46")
    before, after = map(check_artifacts.sources, (old,new))
    assert before.keys() == after.keys() and len(after) == 242
    changed = sorted(name for name, value in after.items() if value != before[name])
    assert changed == ["host/window.cpp", "runtime/src/gs/gpu/gpu.cpp", "runtime/src/system.cpp"]
    for name in changed:
        print(after[name].hex(),name)
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        package.runtime_bundle(root, root)
        rebuilt = (root / "runtime.zip").read_bytes()
        assert check_artifacts.sources(rebuilt) == after
        with zipfile.ZipFile(io.BytesIO(rebuilt)) as z:
            assert z.read("LICENSE") == package.source_bytes(backend.PATCH / "LICENSE")
            assert z.read("runtime/src/system.cpp").count(b"[capture] frame %llu us since main:") == 1
            assert z.read("runtime/src/gs/gpu/gpu.cpp").count(b"[readback] display frame %llu: prepare") == 1
            assert b'== "cpu" ? 135.0 : 3.0 * kSteerMs' in z.read("host/window.cpp")
        versions = []
        for label, blob in (("previous",old), ("candidate",new), ("rebuilt",rebuilt)):
            backend.BUNDLE = root / (label + ".zip")
            backend.BUNDLE.write_bytes(blob)
            versions.append(backend.revision())
            print(label, "bundled revision", versions[-1])
        assert versions[0] == "6813fccd6e5612c3405d82ffd3028660bd957eed1c83a39da65a3618ebe2161e"
        assert versions[0] != versions[1] == versions[2]
    print("All 242 inputs matched a clean 76-patch build. 239 unchanged from 99b1466.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    check(*map(Path,sys.argv[1:]))
