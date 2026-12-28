"""Use the two original package entry points, then reload with each prepared runner."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from PackageUpdates import app, cards, entries, fixture, launcher_arguments, player_hashes, root
from probe import check_compiler
from StateExchange import cycles, finished, versions


def check(stage):
    profile = stage/"player"
    setup = profile/"cache/setup"
    (profile/"mods").mkdir(parents=True)
    (profile/"mods/keep.txt").write_text("unchanged")
    (profile/"keys.ini").write_bytes(b"cross = P, Space\n")
    (profile/"wheel.ini").write_bytes(b"# calibration marker\n")
    reader = stage/"fixture reader"
    reader.write_text('#!/bin/sh\nset -eu\nfile=${1%.iso}\ncp "$file" "$2/$(basename "$file")"\n'
                      'echo "Synthetic EE fixture; no IOP dependencies" > "$2/dependencies.sha256"\n')
    reader.chmod(0o755)
    for program,card in cards.items():
        (stage/(program+".iso")).write_bytes(bytes(17*2048))
        (stage/program).write_bytes(fixture(512 if program==app.EUROPE else 448))
        (profile/card).write_bytes(b"\xff"*(528*16384))
    protected = player_hashes(profile)
    receipts, slots = {}, {}

    def inventory():
        return {p:(p.stat().st_mtime_ns, p.read_bytes()) for p in setup.glob("*/ready.json")}

    def folder(build,program):
        if build=="migration":
            return profile/("quick-ps2nr-v13-"+program)
        return profile/program if program==app.EUROPE else profile

    def verify():
        assert receipts==inventory() and all(app.valid(p.parent) for p in receipts)
        assert protected==player_hashes(profile)

    def cache(log,slot):
        check_compiler(log,slot/"vu",False,2)
        files = json.loads(receipts[slot/"ready.json"][1])
        assert {k:v for k,v in files.items() if k.startswith("vu/")}=={
            "vu/"+p.name:app.fingerprint(p) for p in (slot/"vu").glob("????????-*"+app.LIB)}

    def entry(build,program,prepare=False,archive=False):
        image,tar = entries(build)
        disc = stage/(program+".iso")
        flags = launcher_arguments(tar,disc,profile)[0 if prepare else 1]
        command = [tar if archive else image,*flags,"--disc-tool",reader,"--jobs","2",
                   "--api","software","--presentation","sdl"]
        if not prepare:
            command.extend(["--frames","10"])
        print(build,program,"prepare" if prepare else "direct","tar" if archive else "image",flush=True)
        before = set((profile/"logs").glob("*.log"))
        p = subprocess.run(command,cwd=stage,timeout=1400,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                           text=True,errors="replace")
        assert not p.returncode,p.stdout[-3000:]
        new = set((profile/"logs").glob("*.log"))-before
        if prepare:
            assert not new and p.stdout.count("Verified reuse of 2 compiled vector programs")==1
            now = inventory()
            receipt, = now.keys()-receipts.keys()
            receipts[receipt] = now[receipt]
            slot = slots[build,program] = receipt.parent
            assert app.program_in(slot/"game")==program
            cache((slot/"reload.log").read_text(errors="replace"),slot)
        else:
            assert p.stdout.count("Reusing verified EE build and warmed VU cache")==1
            path, = new
            log = path.read_text(errors="replace")
            cmd, = re.findall(r"^\[run\] started with: (.+)$",log,re.M)
            tokens = cmd.split()
            quick = folder(build,program)
            for flag,value in (("--quick-dir",quick.name),("--game-dir",profile.name),
                               ("--memcard",cards[program]),("--disc",disc.name)):
                assert tokens.count(flag)==1 and tokens[tokens.index(flag)+1]==value,cmd
            assert quick.is_dir() and "--load-state" not in tokens and "[state] loaded" not in log
            assert re.findall(r"^\[mc\] card in slot 1: (.*)$",log,re.M)==[str(profile/cards[program])]
            assert "[mc] card file written:" not in log and "[mc] card use so far:" not in log
            count = cycles(build,app.video_mode(program))
            assert f"10 frames, {count} cycles: frame limit reached" in log
            assert "[window] presenting through SDL" in log
            cache(log,slots[build,program])
        verify()

    def quick(build,program,action):
        slot = slots[build,program]
        mode = app.video_mode(program)
        home = folder(build,program)
        states = home/"states"
        card = profile/cards[program]
        cmd = [slot/"build/ps2run",program,mode,"--disc",stage/(program+".iso"),"--memcard",card,
               "--game-dir",profile,"--quick-dir",home,"--frames","10","--no-record"]
        env = app.environment(slot,Path("/usr/bin/clang++"),"software")
        env.update(PS2_IOP_LIVE="0",PS2_NO_LOG_COPY="1",PS2_PEEK="101000,4",
                   PS2_KEYS=str(profile/"keys.ini"),PS2_SDL_RENDERER="1")
        if action=="startup":
            cmd.extend(["--load-state","newest"])
        else:
            cmd.append("--window")
            env["PS2_TEST_KEYS"] = "3:save,7:load" if action=="save" else "7:load"
        p = subprocess.run(cmd,cwd=slot/"game",env=env,timeout=90,stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT,text=True,errors="replace")
        log = p.stdout
        assert p.returncode==0 and "[peek] 00101000: 00005AA5" in log, log[-2400:]
        assert f"[mc] card in slot 1: {card}\n" in log and "[mc] card file written:" not in log
        state, = states.glob("quick_*.state")
        copy = state.with_suffix(".state.ps2")
        if action=="save":
            assert f"[state] quick save {state} " in log
            with state.open("rb") as stream:
                assert stream.read(12)==b"PS2STATE"+versions[build].to_bytes(4,"little")
            assert app.fingerprint(copy)==protected[card]
            protected.update({state:app.fingerprint(state),copy:app.fingerprint(copy)})
        if action=="startup":
            assert "[state] loaded frame 3" in log and f"10 frames, {cycles(build,mode)} cycles:" in log,log[-2000:]
        else:
            finished(build,mode,(p.returncode,log),14)
            assert f"[state] quick load {state} (frame 3)" in log
        cache(log,slot)
        verify()
        print(build,program,action,state.name,flush=True)

    for build in ("paired","migration"):
        for program in cards:
            entry(build,program,prepare=True)
            entry(build,program,archive=True)
            quick(build,program,"save")
    for build in ("paired","migration"):
        for program in reversed(cards):
            entry(build,program)
            quick(build,program,"startup")
            quick(build,program,"live")
    assert len(set(slots.values()))==4 and len(list(profile.rglob("quick_*.state")))==4
    print("Four prepared slots, eight packaged direct starts, four startup and eight live loads; profiles intact.")


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    with tempfile.TemporaryDirectory(prefix="TT [QA] ",dir=root/"local") as folder:
        check(Path(folder))
