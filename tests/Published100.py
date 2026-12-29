"""Verify the public downloads against the attested main run and isolate the next GPU change."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from PublicationPackages import archives, verify
from VolumeSources import public


after = "9b699e4acefbe6deb9cc0db178023010581a45fd"
qa = "b725fd2c09cded42c9fae8b334cefe2d2819bb5d"
archives[after] = (52387261156, "main", {
    "Windows-X64": "b80b03f52a348299afa0c661933870296ca826bfd784b439a940195c61e77406",
    "Linux-X64": "3cd60c50422ce103666af6201471b6125eaac6c264777623cc1ab17c6e01dfea",
    "macOS-ARM64": "bd69f07942042c646570ceaf4d81a5aa9d713c90e7e3d7b1ea9bfb9ad9b5cde7",
})


def check(root):
    repo = "PipeKnight/tourist-trophy"
    info = json.loads(subprocess.check_output(["gh", "api", f"repos/{repo}/releases/tags/v1.0.0"]))
    assert (info["id"], info["tag_name"], info["target_commitish"]) == (501164935, "v1.0.0", public)
    assert not info["draft"] and not info["prerelease"]
    assert subprocess.check_output(["git", "rev-parse", "v1.0.0^{commit}"], text=True).strip() == public
    released = verify(root, public, inputs=247)
    main = verify(root, after, inputs=249)
    staged = root / qa
    subprocess.run(["git", "worktree", "add", "--detach", staged, qa], check=True)
    sys.path.insert(0, str(staged / "tools"))
    import backend
    import check_artifacts as ca
    import package

    files = {name:released / "local/artifacts" / ("TouristTrophy-"+platform) / name
             for platform, names in ca.EXPECTED.items() for name in names}
    expected = {name:sha256(p.read_bytes()).hexdigest() for name,p in files.items()}
    expected["SHA256SUMS"] = "4b833fb281591283cb570e3ac4b7b628d1a6e767d872d5cec9d2f75b3a1f6d50"
    assert len(info["assets"]) == len(expected) == 7
    assert {a["name"]:a["digest"] for a in info["assets"]} == {n:"sha256:"+h for n,h in expected.items()}
    for item in info["assets"]:
        data = subprocess.check_output(["gh", "api", "-H", "Accept: application/octet-stream",
                                        f"repos/{repo}/releases/assets/{item['id']}"])
        name = item["name"]
        assert sha256(data).hexdigest() == expected[name]
        if name == "SHA256SUMS":
            lines = data.decode("ascii").splitlines()
            assert len(lines) == 6 and set(lines) == {f"{expected[n]} *{n}" for n in files}
        else:
            assert data == files[name].read_bytes()
        print("Release bytes matched:", name, expected[name])

    def sources(source):
        with ca.open_zip(source / "local/artifacts/TouristTrophy-Windows-X64" / ca.EXE) as archive:
            return ca.sources(archive.read("runtime.zip"))

    before, current = sources(released), sources(main)
    assert current.keys() - before.keys() == {"runtime/src/gs/gpu/slow_uploads.hpp", "tests/slow_uploads.cpp"}
    assert {p for p in before if before[p] != current[p]} == {"CMakeLists.txt", "runtime/src/gs/gpu/gpu.cpp"}
    assert backend.ROOT == staged and len(backend.patches()) == 82 and not backend.BUNDLE.exists()
    package.runtime_bundle(root, root)
    backend.BUNDLE = root / "runtime.zip"
    assert ca.sources(backend.BUNDLE.read_bytes()) == current
    print("82 patches reproduced all 249 files, bundled revision", backend.revision())
    subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"],
                   cwd=staged, check=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    with tempfile.TemporaryDirectory() as name:
        check(Path(name))
