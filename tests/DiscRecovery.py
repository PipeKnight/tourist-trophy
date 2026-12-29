"""Use the retail installation sequence on synthetic media, with explicit sprite expectations."""
from contextlib import nullcontext
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from unittest.mock import patch

public = os.environ.get("PUBLIC_RECOVERY") == "true"
if public:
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


def write_disc(disc, program):
    data = image(program)
    if not public:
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
        if public:
            assert scan
            install.check_volume_scan(owner,expected=True)
            install.check_volume_scan(waiter,expected=False)
            print(program,"owner scanned 0 to 100 by tens; waiter did not rescan")
        print(program, "one owner published two VU programs, one waiter reused them")
        seen.append("roles")

    def slot(path):
        verify_slot(path,"volume" if public else build,program)
        if public:
            install.verify_libraries(path)
            assert app.fingerprint(path.parent/"src-01ed8e8c0354/host/window.cpp") == (
                "6f1a3646554e50cfb38dc579f48e527d989d00c09a2ed02ff5208d0768868cb5")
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
    if public:
        args.extend(["--shared-comparison","--presentation","sdl"])

    def synthetic_record(setup, requested, path, *, shared):
        # The zero-filled volume is deliberately different from both discs.
        assert shared and requested == program and path == disc
        record = setup/"disc-contents.json"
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
    with (patch.object(install,"disc_record",synthetic_record) if public else nullcontext()), \
         patch.object(sys, "argv", list(map(str,args))), \
         (nullcontext() if public else patch.object(install,"easy_setup",actions)), \
         patch.object(install,"check_concurrent_logs",roles), \
         patch.object(install,"verify_preparation",slot), \
         patch.object(install,"check_launch_cache",launched), \
         patch.object(install,"verify_session",session):
        install.main()
    assert seen == (["roles"] if windows else []) + ["slot","launch","slot","launch","session","session"]
    assert len(checked)==2 and checked[0]==checked[1]
    if public:
        profile = checked[0][0].parents[3]
        for stage_name in ("initial-setup","repaired-setup"):
            proof = json.loads((profile/stage_name/"evidence.json").read_bytes())
            assert proof["program"]==program and proof["slot"]==checked[0][0].name
            assert proof["launchers"]==[app.fingerprint(portable),app.fingerprint(portable if windows else archive)]
            assert set(proof["files"])=={"warm.log","motegi.log","reload.log","ready.json","disc-contents.json"}
            for name,digest in proof["files"].items():
                assert app.fingerprint(profile/stage_name/name)==digest
        assert (profile/"initial-setup/disc-contents.json").read_bytes()==(
            profile/"repaired-setup/disc-contents.json").read_bytes()
        print(program,"v1.0.0 shared comparison preserved across direct starts and repair")
    print(program,build,"same cache slot, identical EE and",len(checked[0][1]),"generated units after repair")
    assert protected=={p:app.fingerprint(p) for p in protected}
    print(program,"interruption, direct rejection, rebuild, damage refusal, repair and two verified sessions",seen)


if __name__=="__main__":
    if not __debug__ or (sys.platform!="win32" and not public):
        raise SystemExit("Require assertions and a supported installation pair")
    if public:
        from ReleasedUpdate import programs, shared, volume_revision
        assert shared and programs("released")[-1]==volume_revision
    with tempfile.TemporaryDirectory(prefix="recovery-",dir=root/"local") as name:
        for program in cards:
            check(Path(name).resolve(), program)
