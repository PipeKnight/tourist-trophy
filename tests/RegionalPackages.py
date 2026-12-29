"""Reproduce the two packaged regional runtimes and reverse the scripted unplug change."""
from hashlib import sha256
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from PublicationPackages import archives, verify


before = "b725fd2c09cded42c9fae8b334cefe2d2819bb5d"
after = "7846c3dc067607d39f9cf36078cd7d3b42231b93"
archives[before] = (52417897894, "qa/disc-contents", {
    "Linux-X64": "1f8666919a6bc0d49e07e790e121f2437e68147af347cdefe6d14b593c369698",
    "Windows-X64": "2ce449f71e05a54fb2e666c8bd612cd54a7a9ec1a6cedcae1d0706879e41e1de",
    "macOS-ARM64": "b96db1ebdec0a5d0ccb9c456cbabfdffa57c6c1afa1290f02766c0bcf91b6d05",
})
archives[after] = (52420564133, "qa/disc-contents", {
    "Linux-X64": "add03b85bc47d2416ef1fa88f10d959526eed463daeaf81874949b183aa4d011",
    "Windows-X64": "7d95692200013389a31fccc266350d841d7e306bdbb4ef7e2f1249bbdd0be063",
    "macOS-ARM64": "f80c5c6f80fc38c6cbce1b078f8ee2c8f7d8861fcb845b946a7fb921fe3329c7",
})


def check(root):
    old, new = (verify(root, rev, inputs=249) for rev in (before, after))
    sys.path.insert(0, str(new / "tools"))
    import backend
    import check_artifacts as ca
    import package

    def unpack(tree):
        exe = tree / "local/artifacts/TouristTrophy-Windows-X64" / ca.EXE
        with ca.open_zip(exe) as z:
            assert len(z.namelist()) == len(set(z.namelist()))
            return {k:z.read(k) for k in z.namelist() if k != "tt-disc.exe"}

    a, b = unpack(old), unpack(new)
    assert a.keys() == b.keys() and {k for k in a if a[k] != b[k]} == {"runtime.zip"}
    assert backend.ROOT == new and not backend.BUNDLE.exists()
    patches = backend.patches()
    assert len(set(patches)) == len(patches) == 83
    patch = patches[-1]
    assert patch.name == "virtual-unplug.patch"
    assert sha256(patch.read_bytes()).hexdigest() == "c07060e4b4f4244b0d3dd626ec819fb97f7583ff3a34816417db7f09dcd451a2"
    print("Source revision", backend.revision())
    package.runtime_bundle(root, root)
    rebuilt = root / "runtime.zip"
    prior, current = (ca.sources(x["runtime.zip"]) for x in (a,b))
    assert current == ca.sources(rebuilt.read_bytes())
    name = "host/window.cpp"
    assert len(current) == 249 and prior.keys() == current.keys()
    assert {k for k in current if prior[k] != current[k]} == {name}
    assert prior[name].hex() == "6f1a3646554e50cfb38dc579f48e527d989d00c09a2ed02ff5208d0768868cb5"
    reverse = root / "reverse"
    (reverse / "host").mkdir(parents=True)
    with zipfile.ZipFile(io.BytesIO(b["runtime.zip"])) as archive:
        (reverse / name).write_bytes(archive.read(name))
    subprocess.run(["git","apply","--no-index","--reverse",patch], cwd=reverse, check=True)
    assert sha256((reverse / name).read_bytes()).digest() == prior[name]
    print("Exact reversal; new window.cpp SHA-256", current[name].hex())
    revisions = []
    for label, blob in (("before",a["runtime.zip"]), ("after",b["runtime.zip"]), ("rebuilt",rebuilt.read_bytes())):
        backend.BUNDLE = root / (label+".zip")
        backend.BUNDLE.write_bytes(blob)
        revisions.append(backend.revision())
        print(label, "bundled revision", revisions[-1])
    assert revisions[0] == "6e4eff3a25d879f598bbb79441dd5f80e189bb1fdd9779445fabf12c41fc549c"
    assert revisions[0] != revisions[1] == revisions[2]


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    with tempfile.TemporaryDirectory() as name:
        check(Path(name))
