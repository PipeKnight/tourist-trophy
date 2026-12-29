"""Use the retail installation sequence on synthetic media, with explicit sprite expectations."""
from contextlib import nullcontext
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

public = os.environ.get("PUBLIC_RECOVERY") == "true"
current = os.environ.get("CURRENT_RECOVERY") == "true"
assert not (public and current)
if public or current:
    # Load the current checker and its dependencies before PackageUpdates
    # adds the historical fixture checkout to sys.path.
    qa = Path(__file__).resolve().parents[1]/"local/qa/tools"
    sys.path.insert(0,str(qa))
    import check_install as install
    import interrupt_setup
    assert Path(install.__file__).resolve().parent == qa
    assert Path(interrupt_setup.__file__).resolve().parent == qa

from DiscEntries import (app, cards, check_launch_cache, entries, image, ntsc_cycles,
                         PAL_FIELD, root, verify_slot)
import check_install as install
from PackageUpdates import main_recovery


def no_audio(program, disc, slot, launchers):
    """Run both entry points without an SDL audio driver, then restore dummy audio."""
    data=slot.parents[2]
    pal=program==app.EUROPE
    frames=100 if pal else 120
    cycles=frames*PAL_FIELD if pal else ntsc_cycles(frames)
    record=slot.parent/"disc-contents.json"
    def saved():
        return (install.player_hashes(data),record.read_bytes(),record.stat().st_mtime_ns,
                (slot/"ready.json").read_bytes(),(slot/"ready.json").stat().st_mtime_ns)
    initial=saved()
    for exe,driver in ((launchers[0],"no-such-driver"),(launchers[1],"no-such-driver"),(launchers[0],"dummy")):
        before=set((data/"logs").glob("*.log"))
        start=time.monotonic()
        result=subprocess.run([exe,"--direct","--disc",disc,"--data-dir",data,"--setup-dir",slot.parent,
                               "--api","software","--presentation","sdl","--frames",str(frames),"--jobs","1"],
                              env=dict(os.environ,SDL_AUDIODRIVER=driver),stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
        elapsed=time.monotonic()-start
        assert not result.returncode,result.stdout[-1200:]
        log,=set((data/"logs").glob("*.log"))-before
        text=check_launch_cache(log,slot,program,2)
        install.check_play_settings(text,"software","sdl","classic")
        app.check_game_exit(log,frames)
        assert re.findall(r"^\[ee\] stopped after (.+)$",text,re.M)==[
            f"{frames} frames, {cycles} cycles: frame limit reached"]
        assert re.findall(r"^\[mc\] card in slot (.+)$",text,re.M)==[f"1: {data/cards[program]}"]
        assert "[mc] card file written:" not in text and "[mc] card use so far:" not in text
        silent=driver!="dummy"
        assert text.count("[audio] no sound driver, going on without sound:")==int(silent),text[-3500:]
        assert text.count("[audio] no sound device:")==int(silent)
        assert text.count("[audio] the device got ")==int(not silent)
        if silent:
            # Includes launch overhead: only catches grossly uncapped starts.
            assert elapsed >= (frames-1)/(50 if pal else 60)-0.1,elapsed
        assert app.valid(slot) and saved()==initial
        print(program,exe.name,driver,frames,"frames, elapsed including launch",round(elapsed,3))


def write_disc(disc, program):
    data = image(program)
    if not (public or current):
        disc.write_bytes(data)
        return
    # Extend only the synthetic volume. With 16 MiB reads this exercises
    # all eleven progress lines from 0 to 100 percent in the published EXE.
    size = 192 << 20
    def both(at, n):
        data[at:at+8] = n.to_bytes(4,"little") + n.to_bytes(4,"big")
    record = data.index(b"TT.VOL;1",18*2048,19*2048)-33
    both(record+2,len(data)//2048)
    both(record+10,size)
    both(16*2048+80,(len(data)+size)//2048)
    with disc.open("xb") as stream:
        stream.write(data)
        stream.truncate(len(data)+size)
    assert app.volume(disc) == (len(data), size)


def compare_exit(work, profile, disc):
    from ReleasedUpdate import programs, regional_revision, volume_revision
    from launcher_zip import open_zip
    python = profile/"player/cache/portable/python/python.exe"
    for build,revision,digest in (
        ("released",volume_revision,"16cb0ea62953902e5d6ffd7fcab0759460c3d803bf1027602a681c60bb8e191a"),
        ("regional",regional_revision,"4f34243346af271e1cae2a04f5e39ee851319ec233c06324a5cf9d04ee70ba95"),
    ):
        (exe,installed),_,_,actual = programs(build)
        assert actual==revision
        support = work/build
        with open_zip(exe) as archive:
            for name in archive.namelist():
                if name.startswith("tools/") and name.endswith(".py"):
                    archive.extract(name,support)
        assert app.fingerprint(support/"tools/desktop.py")==digest
        subprocess.run([python,"-IB",Path(__file__).with_name("PackageSettings.py"),support,
                        installed.parent/"recomplauncher.json",disc,build],check=True,timeout=240)


def check(stage, program):
    build = "released" if public else os.environ.get("TEST_BUILD","previous")
    assert build in ("previous","candidate","accounting","progress","pacing","volume","regional","released")
    packages = root/"local"/build
    windows = sys.platform == "win32"
    if windows:
        portable, = packages.glob("*.exe")
        archive, = packages.glob("*.zip")
    else:
        portable, archive = entries(build)
    pal = program == app.EUROPE
    work = stage/program
    work.mkdir()
    disc = work/"two sprites [test].iso"
    write_disc(disc,program)
    card = work/cards[program]
    card.write_bytes(b"\xff"*(528*16384))
    protected = {p:app.fingerprint(p) for p in (disc,card)}
    seen = []
    checked = []

    def roles(logs, requested, *, scan=False):
        assert requested == program
        wait = "Waiting for another Tourist Trophy setup or session to finish."
        reuse = "Reusing verified EE build and warmed VU cache"
        assert len(logs)==2
        owner, = [s for s in logs if wait not in s]
        waiter, = [s for s in logs if wait in s]
        assert re.findall(r"^Verified reuse of (.+)$", owner, re.M)==["2 compiled vector programs"]
        assert reuse not in owner and "Verified reuse of " not in waiter
        assert waiter.count(wait)==waiter.count(reuse)==1 and waiter.index(wait)<waiter.index(reuse)
        if public or current:
            assert scan == public
            install.check_volume_scan(owner,expected=public)
            install.check_volume_scan(waiter,expected=False)
            print(program,"one full scan during", "owner setup" if public else "interrupted setup",
                  "and no rescan by the waiter")
        print(program, "one owner published two VU programs, one waiter reused them")
        seen.append("roles")

    def slot(path):
        verify_slot(path,"volume" if public else build,program)
        if public and not main_recovery:
            install.verify_libraries(path)
            assert app.fingerprint(path.parent/"src-01ed8e8c0354/host/window.cpp") == (
                "6f1a3646554e50cfb38dc579f48e527d989d00c09a2ed02ff5208d0768868cb5")
        if current or main_recovery:
            install.verify_libraries(path)
            inputs = json.loads((path/"game/translation.json").read_bytes())["inputs"]
            assert inputs["translate.py"] == "936bdf566cd26aae08e05e9980e5d78f96e3a4a8839302c8d159599ea5de8e7d"
            logs = [(path/name).read_text(errors="replace") for name in ("warm.log","motegi.log","reload.log")]
            install.check_setup_logs(*logs, cache=path/"vu")
            for text in logs:
                install.check_frame_halt(text)
                # Main c35aabf still starts two VU workers independently of --jobs.
                assert re.findall(r"\bPS2_VU_LIVE_JOBS=(\S+)",text)==["2" if main_recovery else "1"]
        assert app.fingerprint(path/"game"/program) == (
            "46394290f3e13113a12dd3b4325cd5b612a67de61cf1b4b2be3f7a167e69bfe6" if pal else
            "688dee97198b92ade56f4ff6b74ac896dfb4f229da8f6e8cda52fe89b83922a7")
        generated = {p.name:app.fingerprint(p) for p in (path/"game/generated").glob("unit_*.cpp")}
        assert generated
        checked.append((path,generated))
        seen.append("slot")

    def launched(log, path, requested, count):
        assert requested==program and count==(76 if pal else 75)
        text = check_launch_cache(log,path,program,2)
        seen.append("launch")
        return text

    def session(log, requested):
        assert requested==program
        text = log.read_text(errors="replace")
        cycles = 600*PAL_FIELD if pal else ntsc_cycles(600)
        assert re.findall(r"^\[ee\] stopped after (.+)$",text,re.M)==[
            f"600 frames, {cycles} cycles: frame limit reached"]
        mounts = re.findall(r"^\[mc\] card in slot (.+)$",text,re.M)
        assert mounts==[f"1: {log.parent.parent/cards[program]}"]
        assert "[mc] card use so far:" not in text and "[mc] card file written:" not in text
        assert "[window] presenting through SDL" in text
        if build in ("volume","regional","released"):
            assert re.findall(r"^\[setup\] disc contents: (.+)$",text,re.M)==["differ from the known disc"]
        seen.append("session")

    args = ["check_install.py", portable, archive, disc, card, work, "--api", "software",
             "--jobs", "1", "--interrupt"]
    if windows:
        args.append("--concurrent")
    if pal:
        args.append("--pal")
    if public or current:
        args.extend(["--presentation","sdl"])
        if public:
            args.append("--shared-comparison")

    record_name = "disc-contents.json" if public else f"disc-contents-{program}.json"

    def synthetic_record(setup, requested, path, *, shared):
        # The zero-filled volume is deliberately different from both discs.
        assert shared == public and requested == program and path == disc
        record = setup/record_name
        payload = record.read_bytes()
        assert json.loads(payload) == {
            "known":False, "image":[str(disc),disc.stat().st_size,disc.stat().st_mtime_ns,app.VOLUMES[program]]}
        return record.stat().st_mtime_ns,payload

    # Keep both packages, the reader and every guest process unchanged.
    # Pass the software SDL presenter for the hosted dummy video driver.
    def actions(*args):
        exe, commands = original_setup(*args)
        commands["--direct"].extend(["--presentation","sdl"])
        return exe, commands

    original_setup = install.easy_setup
    with (patch.object(install,"disc_record",synthetic_record) if public or current else nullcontext()), \
         patch.object(sys, "argv", list(map(str,args))), \
         (nullcontext() if public or current else patch.object(install,"easy_setup",actions)), \
         patch.object(install,"check_concurrent_logs",roles), \
         patch.object(install,"verify_preparation",slot), \
         patch.object(install,"check_launch_cache",launched), \
         patch.object(install,"verify_session",session):
        install.main()
    assert seen == (["roles"] if windows else []) + ["slot","launch","slot","launch","session","session"]
    assert len(checked)==2 and checked[0]==checked[1]
    if main_recovery:
        no_audio(program,disc,checked[0][0],main_launchers)
    if not pal and os.environ.get("TEST_EXIT")=="true":
        assert windows and build=="regional"
        compare_exit(work,checked[0][0].parents[3],disc)
    if public or current:
        profile = checked[0][0].parents[3]
        for stage_name in ("initial-setup","repaired-setup"):
            proof = json.loads((profile/stage_name/"evidence.json").read_bytes())
            assert proof["program"]==program and proof["slot"]==checked[0][0].name
            assert proof["launchers"]==[app.fingerprint(portable),app.fingerprint(portable if windows else archive)]
            assert set(proof["files"])=={"warm.log","motegi.log","reload.log","ready.json",record_name}
            for name,digest in proof["files"].items():
                assert app.fingerprint(profile/stage_name/name)==digest
        assert (profile/"initial-setup"/record_name).read_bytes()==(profile/"repaired-setup"/record_name).read_bytes()
        print(program,record_name,"preserved across direct starts and repair")
    print(program,build,"same cache slot, identical EE and",len(checked[0][1]),"generated units after repair")
    assert protected=={p:app.fingerprint(p) for p in protected}
    print(program,"interruption, direct rejection, rebuild, damage refusal, repair and two verified sessions",seen)


if __name__=="__main__":
    if not __debug__ or (sys.platform!="win32" and not (public or current)):
        raise SystemExit("Require assertions and a supported installation pair")
    if public:
        from ReleasedUpdate import programs, shared, volume_revision
        main_launchers,_,_,actual=programs("released")
        assert shared and actual==volume_revision
    if current:
        from ReleasedUpdate import programs, regional_revision
        assert os.environ["TEST_UNPLUG"]=="true" and programs("regional")[-1]==regional_revision
    with tempfile.TemporaryDirectory(prefix="recovery-",dir=root/"local") as name:
        for program in cards:
            check(Path(name).resolve(), program)
