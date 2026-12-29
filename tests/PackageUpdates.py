"""Use the packaged POSIX launchers with a synthetic disc reader, EE and erased cards."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/"tools"))
import desktop as app
from check_install import check_launch_cache, check_setup_logs, player_hashes
from check_runtime import fixture, launcher_arguments, ntsc_cycles, PAL_FIELD
from probe import check_compiler

builds = {"previous":"6fb604a36f7d","candidate":"03114b1e87d5"}
# Only the two builds above participate in the upgrade/rollback fixture.
revisions = {**builds, "accounting":"f7491aae1178", "progress":"60a1a3fec34d", "pacing":"8fe481aa9b04"}
volume_revision = "01ed8e8c03548f6dc349e92e3c5699a6657a9deb6cb6505e315e8cbedd10fe06"
main_recovery = os.environ.get("MAIN_RECOVERY") == "true"
if main_recovery:
    assert os.environ["PUBLIC_RECOVERY"] == "true" and os.environ["TEST_BUILD"] == "regional"
    volume_revision = "d11c5363ba83cb61a5713f2e5b418a33588dda2abc4c435358004d2544794ada"
revisions["volume"] = volume_revision[:12]
regional_revision = "6e4eff3a25d879f598bbb79441dd5f80e189bb1fdd9779445fabf12c41fc549c"
unplug = os.environ.get("TEST_UNPLUG") == "true"
if unplug:
    assert os.environ["TEST_BUILD"] == "regional"
    regional_revision = "73d5c11de60f7204b046ee3f5c08247201d89ebd4d602e90b459a5b947928ee9"
revisions["regional"] = regional_revision[:12]
cards = {app.USA:"TouristTrophy.ps2",app.EUROPE:"TouristTrophy-PAL.ps2"}


def entries(build):
    base = root/"local"/build
    if sys.platform=="darwin":
        name = "TouristTrophy.app/Contents/MacOS/TouristTrophy"
        return base/"volume"/name,base/name
    return base/"TouristTrophy-Linux-x64.AppImage",base/"TouristTrophy/AppRun"


def verify_slot(slot, build, program):
    assert app.valid(slot) and app.program_in(slot/"game")==program
    marker = slot.parent/("src-"+revisions[build])/".tt-backend"
    assert marker.read_text().startswith(revisions[build])
    if build in ("volume", "regional"):
        expected = regional_revision if build == "regional" else volume_revision
        assert marker.read_text() == expected + "-" + sys.platform
        if build == "regional":
            expected_window = ("21decb0b7f96baea873576e6522cfa1c1331db6d319187cc7937f7cc1fe7ca96" if unplug else
                               "6f1a3646554e50cfb38dc579f48e527d989d00c09a2ed02ff5208d0768868cb5")
            assert app.fingerprint(marker.parent/"host/window.cpp") == expected_window
            print(program, "verified installed window.cpp", expected_window)
            assert (marker.parent/"runtime/src/gs/gpu/slow_uploads.hpp").is_file()
            assert (marker.parent/"tests/slow_uploads.cpp").is_file()
        assert all((marker.parent/name).is_file() for name in (
            "host/full_screen.hpp", "host/start_hint.hpp", "tests/full_screen.cpp",
            "tests/ee_last_bits.cpp", "tests/sound_level.cpp"))
        for obsolete in ("tests/ee_float_bits.cpp", "tests/sound_start.cpp"):
            assert not (marker.parent/obsolete).exists()
        for name, digest in {
            "runtime/include/ps2/fpu.hpp":"a7c8609918cfdd562f01d52828228dc17ee421b6000be9e9ae80ca2bdf26777f",
            "runtime/src/iop/spu2.cpp":"45835a83d62f3c58bb7c3e6a20cbbf9a411d2110741fb7a29092f04f8d93f4d3",
            "tests/ee_last_bits.cpp":"6dc458f64746370402d065e339f74be16b670341f13b06aa1c540486f2e97354",
            "tests/sound_level.cpp":"c4ed495e535b9408c9b13165141e85bbafb247bb4cb2fdccd8262e8d0b9d4225",
        }.items():
            assert app.fingerprint(marker.parent/name)==digest, name
        if main_recovery:
            for name,digest in {
                "host/window.cpp":"17630d8d3f90925716c7f52155463a612a8feae40e374bb0ef2bcf61d1f6e254",
                "host/start_sdl.hpp":"e3543d16abc396066dd3ece4fea25a68ea820834ce8c8c957ba4451cd5c7bfb6",
                "host/frame_clock.hpp":"814ded5323ca01516f2d1e1f8fd9e556bba2ac4615505ce3e937851374f107a4",
                "runtime/src/gs/gpu/gpu.cpp":"52304e55ef8e2ab9559dfd7491ab7424c2cac140e516ea912f851661f8a70393",
            }.items():
                assert app.fingerprint(marker.parent/name)==digest,name
        print(program, "verified runtime revision and installed sources",expected)
    if build == "pacing":
        from hashlib import sha256
        host = marker.parent/"host"
        assert marker.read_text() == "8fe481aa9b04027c43480e641afd6293e7ce6dda7aac755eae2b18156291d160-"+sys.platform
        assert app.fingerprint(host/"window.cpp") == "0df1fa26b37f657741c8d000943034eacfda063cd92949bfd8c793fc9bf3de59"
        assert sha256(b"\0".join((host/f"stretch.{s}").read_bytes() for s in ("hpp","cpp"))).hexdigest() == (
            "80a4f80ed03c100d2042bfa19ed36c9323e74205f1db06891f143c2a5db2338b")
        print(program, "verified installed 55c9f29 mixer, window and complete bundled revision")
    logs = [(slot/n).read_text(errors="replace") for n in ("warm.log","motegi.log","reload.log")]
    check_setup_logs(*logs)
    for log,frames in zip(logs,(5100 if program==app.EUROPE else 4500,6900,1),strict=True):
        cycles = frames*PAL_FIELD if program==app.EUROPE else ntsc_cycles(frames)
        assert re.findall(r"^\[ee\] stopped after (.+)$",log,re.M)==[
            f"{frames} frames, {cycles} cycles: frame limit reached"]
        assert "--memcard" not in log and "--load-state" not in log
    check_compiler(logs[-1],slot/"vu",False,2)
    assert not list(slot.rglob("*.ps2"))


def check(stage):
    data = stage/"player"
    setup = data/"cache/setup"
    (data/"mods").mkdir(parents=True)
    (data/"mods/keep.txt").write_text("unchanged")
    (data/"keys.ini").write_bytes(b"cross = P, Space\n")
    for program,card in cards.items():
        (stage/(program+".iso")).write_bytes(bytes(17*2048))
        (stage/program).write_bytes(fixture(512 if program==app.EUROPE else 448))
        (data/card).write_bytes(b"\xff"*(16384*528))
        quick = data/program if program==app.EUROPE else data
        (quick/"states").mkdir(parents=True)
        (quick/"states/keep.txt").write_text(program)
    reader = stage/"fixture reader"
    reader.write_text('#!/bin/sh\nset -eu\nfile=${1%.iso}\ncp "$file" "$2/$(basename "$file")"\n'
                      'cp "$(dirname "$0")/dependencies" "$2/dependencies.sha256"\n')
    reader.chmod(0o755)
    dependency = stage/"dependencies"
    dependency.write_text("Synthetic EE fixture; no IOP dependencies\n")
    protected = player_hashes(data)
    slots, receipts = {}, {}

    def snapshot():
        return {p:(p.read_bytes(),p.stat().st_mtime_ns) for p in setup.glob("*/ready.json")}

    def run(build,program,action,*,image):
        prepare = action=="prepare"
        packed, unpacked = entries(build)
        args = launcher_arguments(unpacked,stage/(program+".iso"),data)
        command = [packed if image else unpacked,*args[0 if prepare else 1],
                   "--disc-tool",reader,"--jobs","2","--api","software","--presentation","sdl"]
        if not prepare:
            command.extend(["--frames","10"])
        print(build,program,action,"image" if image else "archive",flush=True)
        before = set((data/"logs").glob("*.log"))
        p = subprocess.run(command,cwd=stage,timeout=1400,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                           text=True,errors="replace")
        logs = set((data/"logs").glob("*.log"))-before
        assert protected==player_hashes(data)
        if action=="refuse":
            assert p.returncode and "Setup missing or incomplete" in p.stdout and not logs,p.stdout[-2500:]
        else:
            assert not p.returncode,p.stdout[-2500:]
            if prepare:
                assert not logs and p.stdout.count("Verified reuse of 2 compiled vector programs")==1
                path, = snapshot().keys()-receipts.keys()
                verify_slot(path.parent,build,program)
                key = (build,program)
                assert slots.setdefault(key,path.parent)==path.parent
                receipts[path] = snapshot()[path]
            else:
                assert p.stdout.count("Reusing verified EE build and warmed VU cache")==1
                session, = logs
                slot = slots[build,program]
                log = check_launch_cache(session,slot,program,2)
                assert re.findall(r"^\[mc\] card in slot 1: (.*)$",log,re.M)==[str(data/cards[program])]
                assert "[mc] card file written:" not in log and "[mc] card use so far:" not in log
                cycles = 10*PAL_FIELD if program==app.EUROPE else ntsc_cycles(10)
                assert f"10 frames, {cycles} cycles: frame limit reached" in log
                assert "[window] presenting through SDL" in log
        assert snapshot()==receipts and all(app.valid(p.parent) for p in receipts)

    for build in builds:
        for program in cards:
            run(build,program,"refuse",image=False)
            run(build,program,"prepare",image=True)
            run(build,program,"direct",image=False)
    assert len(set(slots.values()))==4
    for program in cards:
        old,new = (slots[build,program] for build in builds)
        def units(slot):
            return json.loads((slot/"game/translation.json").read_bytes())["units"]
        assert units(old)==units(new) and app.fingerprint(old/"build"/app.RUNNER)!=app.fingerprint(new/"build"/app.RUNNER)
        dependency.write_text("Changed synthetic IOP without changing the executable\n")
        run("candidate",program,"refuse",image=True)
        dependency.write_text("Synthetic EE fixture; no IOP dependencies\n")
        saved = receipts.pop(new/"ready.json")[0]
        inventory = json.loads(saved)
        lib = next(new/k for k in inventory if k.startswith("vu/"))
        lib.rename(stage/(program+".removed"))
        unit = next((new/"game/generated").glob("unit_*.cpp"))
        unit.write_bytes(b"damaged")
        (new/"build"/app.RUNNER).rename(stage/(program+".runner"))
        run("candidate",program,"refuse",image=False)
        run("previous",program,"direct",image=True)
        run("candidate",program,"prepare",image=False)
        assert units(old)==units(new) and app.fingerprint(unit)==inventory[unit.relative_to(new).as_posix()]
        run("candidate",program,"direct",image=True)
        run("previous",program,"direct",image=False)
        run("candidate",program,"direct",image=False)
    assert len(list((data/"logs").glob("*.log")))==12
    print("Four distinct slots, four cold builds, two repairs, eight rejected launches and 12 verified sessions.")
    print("Both erased cards mounted unchanged. The synthetic program does no card I/O.")


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    with tempfile.TemporaryDirectory(prefix="TT [QA] ",dir=root/"local") as name:
        check(Path(name))
