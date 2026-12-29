"""Check archived Apple binaries independently of hosted Mac availability."""
from hashlib import sha256
import io
import json
from pathlib import Path
import plistlib
import re
import struct
import subprocess
import tempfile
import zipfile

from PublicationPackages import api, archives
from Published100 import after as main
from RegionalPackages import after as unplug, before as regional
from VolumeSources import public


def package(revision):
    run, branch, pins = archives[revision]
    meta = json.loads(api(f"runs/{run}"))
    assert (meta["head_sha"], meta["head_branch"], meta["conclusion"]) == (revision, branch, "success")
    items = json.loads(api(f"runs/{run}/artifacts"))["artifacts"]
    item, = [a for a in items if a["name"] == "TouristTrophy-macOS-ARM64"]
    digest = pins["macOS-ARM64"]
    assert not item["expired"] and item["digest"] == "sha256:"+digest
    data = api(f"artifacts/{item['id']}/zip")
    assert sha256(data).hexdigest() == digest
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        name = "TouristTrophy-macOS-arm64"
        files = [name+".dmg", name+".zip"]
        assert sorted(archive.namelist()) == ["SHA256SUMS", *files]
        assert sorted(archive.read("SHA256SUMS").decode().splitlines()) == sorted(
            sha256(archive.read(p)).hexdigest()+"  "+p for p in files)
        bundle = archive.read(name+".zip")
    if revision == public:
        assert sha256(bundle).hexdigest() == "73af9cbab710477bfe5480af9e3b650a868687a084df45b3b7eebcad73d7090c"
    print(revision, run, sha256(bundle).hexdigest())
    return zipfile.ZipFile(io.BytesIO(bundle))


def inspect(archive, directory):
    prefix = "TouristTrophy.app/Contents/"
    info = plistlib.loads(archive.read(prefix+"Info.plist"))
    assert (info["LSMinimumSystemVersion"], info["CFBundleExecutable"]) == ("15.0", "TouristTrophy")
    assert len(archive.namelist()) == len(set(archive.namelist()))
    assert archive.read(prefix+"Resources/AppRun") == Path("packaging/AppRun").read_bytes()
    for path in ("MacOS/TouristTrophy", "Resources/tt-disc"):
        member = archive.getinfo(prefix+path)
        assert member.external_attr >> 16 & 0o100
        binary = archive.read(member)
        magic, cpu, _, kind = struct.unpack_from("<4I", binary)
        assert (magic,cpu,kind) == (0xfeedfacf,0x0100000c,2)
        local = directory/Path(path).name
        local.write_bytes(binary)
        header = subprocess.check_output(["llvm-objdump-18", "--macho", "--private-headers", local], text=True)
        assert header.count("cmd LC_BUILD_VERSION") == 1 and header.count("cmd LC_CODE_SIGNATURE") == 1
        version, = re.findall(r"^\s*minos (\S+)$", header, re.M)
        platform, = re.findall(r"^\s*platform (\S+)$", header, re.M)
        links = subprocess.check_output(["llvm-objdump-18", "--macho", "--dylibs-used", local], text=True)
        libs = [s.strip().split(" (compatibility")[0] for s in links.splitlines()[1:] if s.strip()]
        print(path, sha256(binary).hexdigest(), platform, version, libs)
        assert platform.lower() == "macos" and version in ("15.0", "15.0.0")
        assert libs and all(s.startswith(("/usr/lib/", "/System/Library/")) for s in libs)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    with tempfile.TemporaryDirectory() as name:
        for revision in (public, main, regional, unplug):
            with package(revision) as archive:
                inspect(archive, Path(name))
    print("Four bundles, eight arm64 executables; metadata only, no signature or gameplay verdict")
