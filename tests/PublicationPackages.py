"""Rebuild the candidate's source archive and account for every change from main."""
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile


main = "68677cd2c11b312fb7f641f12452f0352f5c650c"
trial = "9220804f908c9dfb429906f60333a0106d635d4b"
accounting = "9a3fffbbd1013ace149d1a70e279e73d439d9ac2"
progress = "3851fd533b3775fcbad083d37fde821f7264b434"
pacing = "55c9f296016e9aa469567ad216823b7995f6500a"
archives = {
    main: (52195210354, "main", {
        "Windows-X64": "6e6cd508e7daf8962dc58993d7193fc6120e248d28b73dcd297450b4f9ee4861",
        "Linux-X64": "2a54240f20dbede404e4cabd226f5566aa60f02a707312ea0d585d7292e3c5fb",
        "macOS-ARM64": "8480bbdc2941f8f72568f1615fc1f5f73d18ede7c4ad2f5cc619ef72288f6dd6",
    }),
    trial: (52201088074, "qa/audio-publication", {
        "Windows-X64": "b074c2f3f78d90a096ccb04cffff84ed2da8f587aab5fe2c4bfd7ad5bad119e8",
        "Linux-X64": "fceca76517b11df6d54f707ba3a370cf7d0e96784adef13693829efbf88d2761",
        "macOS-ARM64": "f41bfe66ca2b24c6d39318bfa2d9ab3a87c2134ed2dd6692bfd1b50918f34992",
    }),
    accounting: (52232652341, "qa/audio-accounting", {
        "Windows-X64": "599a8caa813fbceabc99568875b10a300c322835bbb95586c981880d2ba5e03b",
        "Linux-X64": "5eb1f7714970fea75da2547b2e1425aa5edad43c15e95e442bdfb3795631c433",
        "macOS-ARM64": "611b06f414ceeb74a13385b1539b370a0e34d1a876a463083834c20fe344bbcf",
    }),
    progress: (52240601198, "qa/audio-accounting", {
        "Windows-X64": "5682b5e0f5d8141a03d608d97b9251efc6a7ddf446a71ea24921a69239eaeb8a",
        "Linux-X64": "d2a436361fe7b6020fb37b7010768a492e611f40e173afaa47b7d9e1e1ccfa6b",
        "macOS-ARM64": "b74330a26e8458d24cd3e76edd2bb91d242e93a82c7c8e310cb1b8742dc53b7f",
    }),
    pacing: (52243641183, "qa/audio-accounting", {
        "Windows-X64": "bd61349bd35c451675f628ee3df3ed99de665044924e025031dc3c0946b3ca23",
        "Linux-X64": "6520516e1a45a7a7aff4c5ed1aca9c30da1b4b3db6b3e7b996e84802b9968cac",
        "macOS-ARM64": "3ac17ecd22780be69ef2e5e6329b66d0ab1a941487e2807d896b63a6070f6bdb",
    }),
}


def api(path):
    return subprocess.check_output(["gh", "api", "repos/PipeKnight/tourist-trophy/actions/"+path])


def verify(root, rev, *, attempt=1, inputs=242):
    run, branch, pins = archives[rev]
    meta = json.loads(api(f"runs/{run}"))
    assert (meta["head_sha"], meta["head_branch"], meta["conclusion"], meta["run_attempt"]) == (
        rev, branch, "success", attempt)
    items = json.loads(api(f"runs/{run}/artifacts"))
    assert items["total_count"] == 3
    source = root/rev
    subprocess.run(["git", "worktree", "add", "--detach", source, rev], check=True)
    folder = source/"local/artifacts"
    for platform, digest in pins.items():
        name = "TouristTrophy-"+platform
        item, = [a for a in items["artifacts"] if a["name"] == name]
        assert not item["expired"] and item["digest"] == "sha256:"+digest
        data = api(f"artifacts/{item['id']}/zip")
        assert sha256(data).hexdigest() == digest
        print(run, name, digest)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            assert len(set(archive.namelist())) == len(archive.namelist()) == 3
            archive.extractall(folder/name)
    # Only public main has attestations. Keep its verification in the pinned checkout.
    command = [sys.executable, "-uB", "tools/check_artifacts.py", folder]
    if branch == "main":
        command.extend(["--commit", rev])
    log = subprocess.check_output(command, cwd=source, text=True)
    print(log)
    assert f"Both ZIP profiles match; {inputs} matching Windows/Linux/macOS runtime files" in log
    if branch == "main":
        assert f"Verified 6 packages from {rev}: https://github.com/PipeKnight/tourist-trophy/actions/runs/{run}\n" in log
    return source


def check(root):
    old, paired, counted, measured, new = (verify(root, rev) for rev in (main, trial, accounting, progress, pacing))
    sys.path.insert(0, str(new/"tools"))
    import backend
    import check_artifacts as ca
    import package

    def unpack(source):
        exe = source/"local/artifacts/TouristTrophy-Windows-X64"/ca.EXE
        with ca.open_zip(exe) as z:
            assert len(set(z.namelist())) == len(z.namelist())
            return {k:z.read(k) for k in z.namelist() if k != "tt-disc.exe"}

    previous, published, step, tracked, current = map(unpack, (old, paired, counted, measured, new))
    assert previous.keys() == published.keys() == step.keys() == tracked.keys() == current.keys()
    for data in (published, step, tracked):
        assert {k for k in data if data[k] != current[k]} == {"runtime.zip"}
    assert {k for k in previous if previous[k] != current[k]} == {"tools/routes.py", "runtime.zip"}
    assert backend.ROOT == new and not backend.BUNDLE.exists()
    assert len(set(backend.patches())) == len(backend.patches()) == 80
    assert [p.name for p in backend.patches()[-4:]] == [
        "audio-publication.patch", "audio-accounting.patch", "audio-progress.patch", "audio-pacing.patch"]
    assert backend.patches()[-3].read_bytes() == Path(__file__).with_name("audio-accounting.patch").read_bytes()
    assert sha256(backend.patches()[-2].read_bytes()).hexdigest() == "5cb26ad1918f388561613cbf0550607274b9aba5145c79525832c8928fbb0bd7"
    assert sha256(backend.patches()[-1].read_bytes()).hexdigest() == "7a04fc46346ca4391ca72ac8fc540a5bb17a76e374c71096d9f2a115127d3192"
    print("Source revision", backend.revision())
    package.runtime_bundle(root, root)
    before, after = previous["runtime.zip"], current["runtime.zip"]
    rebuilt = (root/"runtime.zip").read_bytes()
    a, mid, prior, depth, b = map(ca.sources, (before, published["runtime.zip"], step["runtime.zip"],
                                             tracked["runtime.zip"], after))
    assert len(a) == 242 and a.keys() == mid.keys() == prior.keys() == depth.keys() == b.keys()
    assert ca.sources(rebuilt) == b
    mixer = ("host/stretch.hpp", "host/stretch.cpp")
    changed = (*mixer, "host/window.cpp")
    for data in (a, mid, prior):
        assert {name for name in data if data[name] != depth[name]} == set(mixer)
    assert {name for name in depth if depth[name] != b[name]} == set(changed)
    with zipfile.ZipFile(io.BytesIO(tracked["runtime.zip"])) as z:
        assert sha256(b"\0".join(z.read(k) for k in mixer)).hexdigest() == (
            "e5e8589b40a8f8294b131a08c73de0f060839151fda4b69c164b0efd29561a62")
    with zipfile.ZipFile(io.BytesIO(after)) as z:
        digest = sha256(b"\0".join(z.read(k) for k in mixer)).hexdigest()
        assert digest == "80a4f80ed03c100d2042bfa19ed36c9323e74205f1db06891f143c2a5db2338b"
        assert b["host/window.cpp"].hex() == "0df1fa26b37f657741c8d000943034eacfda063cd92949bfd8c793fc9bf3de59"
        print("Pacing mixer", digest, "window", b["host/window.cpp"].hex())
        for k in changed:
            path = root/"reverse"/k
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(z.read(k))
    for patch, expected in zip(reversed(backend.patches()[-4:]), (depth, prior, mid, a), strict=True):
        subprocess.run(["git","apply","--no-index","--reverse",patch], cwd=root/"reverse", check=True)
        assert all(sha256((root/"reverse"/k).read_bytes()).digest() == expected[k] for k in changed)
        print("Exact reversal", patch.name)
    versions = []
    for label, blob in (("main",before), ("trial",published["runtime.zip"]), ("accounting",step["runtime.zip"]),
                        ("progress",tracked["runtime.zip"]), ("pacing",after), ("rebuilt",rebuilt)):
        backend.BUNDLE = root/(label+".zip")
        backend.BUNDLE.write_bytes(blob)
        versions.append(backend.revision())
        print(label, "bundled revision", versions[-1])
    assert versions[0] == "6fb604a36f7d84c6ae360d99dcd046a6d6fd0504fcf5b654aaa03fb227cffb9e"
    assert versions[1] == "03114b1e87d5100f9b317f0ac40d4c47f052b3b16b382d6f4c290b1e4872cec2"
    assert versions[2] == "f7491aae1178cd039fd48ed6aad366e4b831d54b7eb34e868775d311a51f3a0c"
    assert versions[3] == "60a1a3fec34dc9b5bf17ef8e4849636cc73ecdc9fa0b70dbfef5e981face25f5"
    assert len(set(versions)) == 5 and versions[4] == versions[5]
    print("239 unchanged sources; exact mixer and window, four reverse patches; scripts unchanged since 9220804.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    with tempfile.TemporaryDirectory() as name:
        check(Path(name))
