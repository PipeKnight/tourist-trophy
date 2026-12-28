"""Compare the release runtime with both package builds and the staged sound patches."""
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
from unittest.mock import patch
import zipfile

from PublicationPackages import api, main, pacing


first = "9b309fedd61f31c14f4a7a40ca8c557492721593"
second = "63632302c10048b2b4b53d825b1697402eec37ce"


def package_pair(platform, artifact, digest):
    # The first run ended after Windows and Linux finished; no Mac or
    # provenance claim is made for this pair of archives.
    path = f"artifacts/{artifact}"
    meta = json.loads(api(path))
    run = meta["workflow_run"]
    assert (run["id"], run["head_sha"], meta["name"]) == (52280528756, first, "TouristTrophy-" + platform)
    data = api(path + "/zip")
    assert sha256(data).hexdigest() == digest and meta["digest"] == "sha256:" + digest
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names)) == 3
        files = {name: archive.read(name) for name in names}
    sums = files.pop("SHA256SUMS").decode().splitlines()
    assert len(sums) == len(files) == 2
    assert {s.split()[1]:s.split()[0] for s in sums} == {k:sha256(v).hexdigest() for k,v in files.items()}
    print(platform, digest, *sums, sep="\n")
    return files


def check(root):
    for rev in (main, pacing, first, second):
        subprocess.run(["git", "worktree", "add", "--detach", root/rev, rev], check=True)
    sys.path.insert(0, str(root/second/"tools"))
    import backend
    import check_artifacts as ca
    import package

    win = package_pair("Windows-X64", 18044950678, "7dc5b472131334feae2346a08f2cafbfc4778d071651d6759bd2aeb9063caed8")
    linux = package_pair("Linux-X64", 18043813282, "60e67719968206d70c5b3449a39c3fda0a4390e7353cc8ed2cd0312c99460f39")
    assert win.keys() == ca.EXPECTED["Windows-X64"] and linux.keys() == ca.EXPECTED["Linux-X64"]
    exe = root/ca.EXE
    exe.write_bytes(win[ca.EXE])
    with zipfile.ZipFile(io.BytesIO(win[ca.EASY])) as z:
        assert z.read(ca.EXE) == win[ca.EXE]
        assert z.read("recomplauncher.json") == (root/first/"recomplauncher.json").read_bytes()
    with ca.open_zip(exe) as z, tarfile.open(fileobj=io.BytesIO(linux[ca.TAR])) as tar:
        def support(name):
            return tar.extractfile("TouristTrophy/support/" + name).read()
        for name in ("tools/backend.py", "tools/desktop.py", "tools/build.py", "tools/routes.py",
                     "tools/probe.py", "tools/translate.py"):
            assert z.read(name) == support(name) == (root/first/name).read_bytes()
        assert z.read("VERSION") == support("VERSION") == b"1.0.0\n"
        packaged = z.read("runtime.zip")
        expected = ca.sources(packaged)
        assert ca.sources(support("runtime.zip")) == expected

    def patches(rev):
        directory = root/rev/"patches"
        return [directory/name for name in (directory/"order.txt").read_text().splitlines()]

    base = patches(main)
    current = patches(second)
    audio = patches(pacing)
    assert (len(base), len(current), len(audio)) == (76, 81, 80)
    for rev in (first, second, pacing):
        assert all(p.name == q.name and p.read_bytes() == q.read_bytes()
                   for p,q in zip(base, patches(rev)[:76], strict=True))
    assert all(p.name == q.name and p.read_bytes() == q.read_bytes()
               for p,q in zip(patches(first), current, strict=True))
    assert backend.patches() == current and not backend.BUNDLE.exists()
    print("Source revision", backend.revision())
    package.runtime_bundle(root, root)
    assert ca.sources((root/"runtime.zip").read_bytes()) == expected
    backend.BUNDLE = root/"runtime.zip"
    revision = backend.revision()
    print("Rebuilt both packaged runtimes:", len(expected), "inputs, bundled revision", revision)

    def tree(folder):
        return {f.relative_to(folder).as_posix():sha256(f.read_bytes()).digest()
                for f in folder.rglob("*") if f.is_file()}

    def apply(folder, changes):
        for change in changes:
            subprocess.run(["git", "apply", "--no-index", "--whitespace=nowarn", change], cwd=folder, check=True)

    with zipfile.ZipFile(io.BytesIO(packaged)) as z:
        z.extractall(root/"release")
    for label, sequence in (("base", base), ("audio", audio)):
        directory = root/label
        directory.mkdir()
        backend.BUNDLE = directory/"runtime.zip"
        assert not backend.BUNDLE.exists()
        with patch.object(backend, "patches", return_value=sequence):
            package.runtime_bundle(directory, root)
        with zipfile.ZipFile(backend.BUNDLE) as z:
            z.extractall(directory/"src")
        pin = ("6fb604a36f7d84c6ae360d99dcd046a6d6fd0504fcf5b654aaa03fb227cffb9e" if label=="base" else
               "8fe481aa9b04027c43480e641afd6293e7ce6dda7aac755eae2b18156291d160")
        assert backend.revision() == pin
        print(label, "matched", pin)
    apply(root/"base/src", current[76:])
    assert tree(root/"base/src") == expected
    apply(root/"release", audio[76:])
    apply(root/"audio/src", current[76:])
    combined = tree(root/"release")
    assert combined == tree(root/"audio/src") and combined.keys() == expected.keys()
    assert {k for k in expected if combined[k] != expected[k]} == {
        "host/stretch.hpp", "host/stretch.cpp", "host/window.cpp"}
    host = root/"release/host"
    pair = sha256(b"\0".join((host/name).read_bytes() for name in ("stretch.hpp","stretch.cpp"))).hexdigest()
    assert pair == "80a4f80ed03c100d2042bfa19ed36c9323e74205f1db06891f143c2a5db2338b"
    assert (host/"window.cpp").read_bytes().replace(b"pacing_ms()", b"queued_ms()") == (
        root/"base/src/host/window.cpp").read_bytes()
    print("Both orders of 85 patches matched all inputs. Mixer", pair, "window", combined["host/window.cpp"].hex())


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    with tempfile.TemporaryDirectory() as name:
        check(Path(name))
