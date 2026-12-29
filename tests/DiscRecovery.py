"""Use the retail installation sequence on synthetic media, with explicit sprite expectations."""
import os
from pathlib import Path
import re
import sys
import tempfile
from unittest.mock import patch

from DiscEntries import (app, cards, check_launch_cache, image, ntsc_cycles,
                         PAL_FIELD, root, verify_slot)
import check_install as install


def check(stage, program):
    build = os.environ.get("TEST_BUILD","previous")
    assert build in ("previous","candidate","accounting","progress","pacing","volume","regional")
    packages = root/"local"/build
    portable, = packages.glob("*.exe")
    archive, = packages.glob("*.zip")
    pal = program == app.EUROPE
    work = stage/program
    work.mkdir()
    disc = work/"two sprites [test].iso"
    disc.write_bytes(image(program))
    card = work/cards[program]
    card.write_bytes(b"\xff"*(528*16384))
    protected = {p:app.fingerprint(p) for p in (disc,card)}
    seen = []
    checked = []

    def roles(logs, requested):
        assert requested == program
        wait = "Waiting for another Tourist Trophy setup or session to finish."
        reuse = "Reusing verified EE build and warmed VU cache"
        assert len(logs)==2
        owner, = [s for s in logs if wait not in s]
        waiter, = [s for s in logs if wait in s]
        assert re.findall(r"^Verified reuse of (.+)$", owner, re.M)==["2 compiled vector programs"]
        assert reuse not in owner and "Verified reuse of " not in waiter
        assert waiter.count(wait)==waiter.count(reuse)==1 and waiter.index(wait)<waiter.index(reuse)
        print(program, "one owner published two VU programs, one waiter reused them")
        seen.append("roles")

    def slot(path):
        verify_slot(path,build,program)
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
        mounts = re.findall(r"^\[mc\] card in slot 1: (.+)$",text,re.M)
        assert mounts==[str(log.parent.parent/cards[program])]
        assert "[mc] card use so far:" not in text and "[mc] card file written:" not in text
        assert "[window] presenting through SDL" in text
        if build in ("volume","regional"):
            assert re.findall(r"^\[setup\] disc contents: (.+)$",text,re.M)==["differ from the known disc"]
        seen.append("session")

    args = ["check_install.py", portable, archive, disc, card, work, "--api", "software",
            "--jobs", "1", "--interrupt", "--concurrent"]
    if pal:
        args.append("--pal")
    # Keep both packages, the reader and every guest process unchanged.
    # Pass the software SDL presenter for the hosted dummy video driver.
    def actions(*args):
        exe, commands = original_setup(*args)
        commands["--direct"].extend(["--presentation","sdl"])
        return exe, commands

    original_setup = install.easy_setup
    with patch.object(sys, "argv", list(map(str,args))), \
         patch.object(install,"easy_setup",actions), \
         patch.object(install,"check_concurrent_logs",roles), \
         patch.object(install,"verify_preparation",slot), \
         patch.object(install,"check_launch_cache",launched), \
         patch.object(install,"verify_session",session):
        install.main()
    assert seen == ["roles","slot","launch","slot","launch","session","session"]
    assert len(checked)==2 and checked[0]==checked[1]
    print(program,build,"same cache slot, identical EE and",len(checked[0][1]),"generated units after repair")
    assert protected=={p:app.fingerprint(p) for p in protected}
    print(program,"interruption, direct rejection, rebuild, damage refusal, repair and two verified sessions",seen)


if __name__=="__main__":
    if not __debug__ or sys.platform!="win32":
        raise SystemExit("Require Windows with assertions")
    with tempfile.TemporaryDirectory(prefix="recovery-",dir=root/"local") as name:
        for program in cards:
            check(Path(name).resolve(), program)
