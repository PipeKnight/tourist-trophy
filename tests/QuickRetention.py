"""Reproduce cross-format pruning using synthetic saves, then isolate the two formats."""
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace

work = Path(__file__).resolve().parents[1]/"local"
cards = {"SCUS_975.02":"TouristTrophy.ps2","SCES_533.72":"TouristTrophy-PAL.ps2"}
companions = (".inputs",".prev.inputs",".inputs.ps2",".prev.inputs.ps2")
oldest = {"quick_00.state"+s for s in ("",".ps2",*companions)}


def play(name, program, data, keys, trial):
    dest = work/name
    scripts = dest/"TouristTrophy/support/tools"
    if trial and name=="migration":
        scripts = work.parent/"isolated/tools"
    sys.path.insert(0,str(scripts))
    import desktop
    assert Path(desktop.__file__)==scripts/"desktop.py"
    slot = dest/program
    args = SimpleNamespace(data_dir=data,controls="classic",api="software",size=None,scale="1",
                           fullscreen=False,quick_start=True,vsync=None,presentation="sdl",
                           disc=work/"blank.iso",widescreen=False,no_card=False,frames=10)
    original = desktop.run_guest

    def run(slot,command,log,requested,env,cwd):
        assert env["PS2_KEYS"]==str(data/"keys.ini")
        assert command[command.index("--game-dir")+1]==data
        assert command[command.index("--memcard")+1]==data/cards[program]
        expected = data/("quick-ps2nr-v13-"+program) if trial and name=="migration" else (
            data/program if program=="SCES_533.72" else data)
        assert command[command.index("--quick-dir")+1]==expected
        # The runner has a static translation. The test only needs Quick and SDL.
        env.update(PS2_VU_LIVE="0",PS2_IOP_LIVE="0",PS2_TEST_KEYS=keys,PS2_PEEK="101000,4",
                   SDL_VIDEODRIVER="dummy",SDL_AUDIODRIVER="dummy",SDL_RENDER_DRIVER="software")
        assert env["PS2_VU_LIVE_DRAIN"]=="1"
        if keys!="drain":
            env["PS2_VU_LIVE_DRAIN"]="0"
        else:
            del env["PS2_TEST_KEYS"]
        return original(slot,command,log,requested,env,cwd,timeout=60)

    desktop.run_guest = run
    try:
        desktop.play(args,slot,Path("/usr/bin/clang++"))
    except subprocess.CalledProcessError as e:
        assert keys=="drain" and e.returncode==1
        path, = (data/"logs").glob("*.log")
        log = path.read_text(errors="replace")
        assert "[ee] stopped after 10 frames" in log and "did not finish compiling" in log, log[-2000:]
        print("Disabled VU compiler with drain requested: reproduced exit 1")
    else:
        assert keys!="drain"


def check(source, target, program, trial):
    import StateExchange as exchange
    data = work/f"{source}-{program}-{trial} [test]"/"player"
    data.mkdir(parents=True)
    mode = "--pal" if program=="SCES_533.72" else "--ntsc"
    (data/"keys.ini").write_bytes(b"cross = P, Space\n")
    for card in cards.values():
        (data/card).write_bytes(b"\xff"*(528*16384))

    def snap(paths):
        return {p:(p.stat().st_mtime_ns,sha256(p.read_bytes()).digest()) for p in paths}

    protected = snap([data/n for n in ("keys.ini",*cards.values())])
    def session(name,keys,reload):
        before = set((data/"logs").glob("*.log"))
        subprocess.run([sys.executable,"-IB",__file__,name,program,data,keys,str(int(trial))],check=True,timeout=90)
        path, = set((data/"logs").glob("*.log"))-before
        log = path.read_text(errors="replace")
        exchange.finished(name,mode,(0,log),14 if reload else 10)
        assert f"[mc] card in slot 1: {data/cards[program]}\n" in log
        assert ("[state] quick save " in log)==("save" in keys)
        assert ("[state] quick load " in log and "quick load failed" not in log)==reload
        assert snap(protected)==protected
        return log

    def folder(name):
        if trial and name=="migration":
            return data/("quick-ps2nr-v13-"+program)/"states"
        return (data/program if mode=="--pal" else data)/"states"

    def fill(name):
        session(name,"3:save,7:load",True)
        home = folder(name)
        state, = home.glob("quick_*.state")
        assert state.with_suffix(".state.ps2").read_bytes()==(data/cards[program]).read_bytes()
        assert int.from_bytes(state.read_bytes()[8:12],"little")==exchange.versions[name]
        # Use 20 distinct names with the same valid payload and card. Their equal
        # modification times exercise the deterministic filename tie-breaker.
        for i in range(19):
            for suffix in (".state",".state.ps2"):
                os.link(state.with_suffix(suffix),home/f"quick_{i:02d}{suffix}")
        for suffix in companions:
            (home/("quick_00.state"+suffix)).write_bytes(b"synthetic companion")
        assert len(list(home.glob("*.state")))==20
        return snap(home.iterdir())

    if not trial and source=="paired" and mode=="--ntsc":
        subprocess.run([sys.executable,"-IB",__file__,source,program,data,"drain","0"],check=True,timeout=90)
        assert snap(protected)==protected
    original = fill(source)
    assert len(original)==44,sorted(p.name for p in original)
    if not trial:
        assert folder(source)==folder(target)
        session(target,"3:save,7:load",True)
        missing = {p.name for p in original if not p.exists()}
        assert missing==oldest,missing
        log = session(source,"7:load",False)
        if source=="migration":
            assert "state section mismatch at spu2" in log
        print("Shared directory:",source,target,program,"lost oldest save and five companions; reload rejected")
    else:
        assert folder(source)!=folder(target)
        assert "quick load failed" not in session(target,"7:load",False)
        other = fill(target)
        session(target,"3:save,7:load",True)
        assert len(list(folder(target).glob("*.state")))==20
        assert {p.name for p in other if not p.exists()}==oldest
        session(source,"7:load",True)
        session(target,"7:load",True)
        assert snap(folder(source).iterdir())==original
        print("Separate directories:",source,target,program,"preserved all",len(original),"files; both reloaded")


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    if len(sys.argv)>1:
        play(sys.argv[1],sys.argv[2],Path(sys.argv[3]),sys.argv[4],bool(int(sys.argv[5])))
    else:
        import StateExchange
        (work/"blank.iso").write_bytes(bytes(17*2048))
        for name in ("paired","migration"):
            runner = StateExchange.build(name,jobs=1)
            for program in cards:
                slot = work/name/program
                (slot/"game").mkdir(parents=True)
                (slot/"build").mkdir()
                os.link(runner,slot/"build/ps2run")
                shutil.copyfile(work/name/"test.elf",slot/"game"/program)
        for trial in (False,True):
            for source,target in (("paired","migration"),("migration","paired")):
                for program in cards:
                    check(source,target,program,trial)
