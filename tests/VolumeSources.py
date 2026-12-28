"""Verify the independently rewritten EE and SPU2 inputs and the staged launcher changes."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile

from PublicationPackages import archives, verify


public = "9ab1e10361d6d11a8b430e9db2f2821a30697bd3"
volume = "485a9dab1b0a8ebe9670911d0e7242a17626ee43"
waiter = "2ae608578b20c578bc538af73a1c4df1714a2a1f"
archives[public] = (52297527740, "main", {
    "Windows-X64": "ef9e12ae687b630d28273dae80dc5a3f8f0c8a7f6bb7f5bed4f2d97797178fbb",
    "Linux-X64": "17d1555e41aef40d5d46d72a000811c86c975b57a452428250173819526505e5",
    "macOS-ARM64": "f5795d4f0723c934570df58375ccecf5f8c947e08881871d121c9f5255b1ff11",
})
archives[volume] = (52291164676, "qa/disc-contents", {
    "Windows-X64": "8fc52dc7c8e44215478d4c589e5d271e33c32de231393beb0abc0f540a25f209",
    "Linux-X64": "dd33258860212796185acd7361108cb69e46e6fc2c34f00c86e27052e46cc2e5",
    "macOS-ARM64": "607032be6e6b8f0b644d67111f88597c15a01e3d11f9b41e39df26cd2db46f13",
})


def check(root):
    main = verify(root, public, inputs=247)
    trial = verify(root, volume, attempt=2, inputs=247)
    staged = root / waiter
    subprocess.run(["git", "worktree", "add", "--detach", staged, waiter], check=True)
    sys.path.insert(0, str(staged / "tools"))
    import backend
    import check_artifacts as ca
    import package

    assert backend.ROOT == staged and not backend.BUNDLE.exists()
    inputs = backend.patches()
    assert len(set(inputs)) == len(inputs) == 81
    assert backend.revision() == "0fe7c0ea81151bac90333e86294563346d63d685ad20a569da4e6cc4913a4a93"
    for name, digest in {
        "order.txt": "64b03f49ba0458d97382db92a67cd87c131c37a5b126809b75309fce7b84cc78",
        "ee-last-bits.patch": "fa69603ac855e3ea679b8ba887d13c0ece985badca4adeaed079f0bd61423084",
        "spu2-start-level.patch": "6b6b16b11779747b4ea55cb06f6b1f1d6161197d306ee0fba5b419bbae47363e",
    }.items():
        assert sha256((backend.PATCH / name).read_bytes()).hexdigest() == digest
    package.runtime_bundle(root, root)
    backend.BUNDLE = root / "runtime.zip"
    rebuilt = ca.sources(backend.BUNDLE.read_bytes())
    assert len(rebuilt) == 247
    assert backend.revision() == "01ed8e8c03548f6dc349e92e3c5699a6657a9deb6cb6505e315e8cbedd10fe06"
    print("Rebuilt 81 patches, 247 files:", backend.revision())
    for source, changed in ((main, {"desktop", "probe", "routes"}), (trial, {"desktop", "routes"})):
        for path in [*inputs, backend.PATCH / "order.txt", staged / "tools/backend.py",
                     staged / "tools/translate.py", staged / "recomplauncher.json"]:
            assert (source / path.relative_to(staged)).read_bytes() == path.read_bytes(), path
        with ca.open_zip(source / "local/artifacts/TouristTrophy-Windows-X64" / ca.EXE) as z:
            assert ca.sources(z.read("runtime.zip")) == rebuilt
            tools = {Path(p).stem for p in z.namelist() if p.startswith("tools/") and p.endswith(".py")}
            assert len(tools) == 6
            assert {name for name in tools if z.read(f"tools/{name}.py") !=
                    (staged / f"tools/{name}.py").read_bytes()} == changed
        print(source.name, "all runtime inputs match; staged tool differences:", sorted(changed))

    # Replay the new test against the previous installed launcher without
    # modifying that checkout. Only a change to an unpublished slot counts.
    subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"],
                   cwd=staged, check=True)
    probe = """import sys, unittest
from tools import desktop
sys.path.insert(0, sys.argv[1])
import test_setup
assert test_setup.app is desktop
suite = test_setup.Installation('test_windows_waiter_recognises_unpublished_compiler_output')
result = unittest.TextTestRunner().run(suite)
assert not result.failures and len(result.errors) == 2
assert all('ready=False' in str(test) and
           'TimeoutError: Another setup or game session is still running' in trace
           for test, trace in result.errors)
print('Previous launcher: both unpublished VU changes timed out; published controls passed.')
"""
    subprocess.run([sys.executable, "-B", "-c", probe, staged / "tests"], cwd=trial, check=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    with tempfile.TemporaryDirectory() as name:
        check(Path(name))
