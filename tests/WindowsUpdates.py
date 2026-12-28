"""Use the actual Windows bootstrap and portable Python, replacing only the disc reader."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def portable():
    support = Path(sys.argv[2])
    sys.path.insert(0,str(support/"tools"))
    import desktop
    real = desktop.run
    reader = Path.cwd()/"fixture reader"

    def run(*cmd):
        if cmd[0] != reader:
            return real(*cmd)
        _, disc, dest = cmd
        assert disc.read_bytes()==bytes(17*2048) and disc.stem in (desktop.USA,desktop.EUROPE)
        shutil.copyfile(disc.with_suffix(""),Path(dest)/disc.stem)
        shutil.copyfile("dependencies",Path(dest)/desktop.DEPENDENCIES)

    desktop.run = run
    sys.argv = [desktop.__file__,"--gt4",str(support/"gt4"),"--disc-tool",str(reader),
                *sys.argv[3:],"--jobs","3","--api","software","--presentation","sdl"]
    desktop.main()


def check(stage, scratch):
    from PackageUpdates import app, builds, cards, check_launch_cache, fixture, ntsc_cycles, PAL_FIELD
    from PackageUpdates import player_hashes, verify_slot
    from check_install import easy_setup
    from check_runtime import profile_arguments
    from launcher_zip import open_zip

    data = stage/"player"
    setup = data/"cache/setup"
    tools = data/"cache/portable"
    (data/"mods").mkdir(parents=True)
    (data/"keys.ini").write_bytes(b"cross = P, Space\n")
    (data/"mods/keep.txt").write_bytes(b"untouched")
    (stage/"fixture reader").touch()
    deps = stage/"dependencies"
    deps.write_bytes(b"test dependencies\n")
    for program,card in cards.items():
        (stage/(program+".iso")).write_bytes(bytes(17*2048))
        (stage/program).write_bytes(fixture(512 if program==app.EUROPE else 448))
        (data/card).write_bytes(b"\xff"*(528*16384))
        states = (data/program if program==app.EUROPE else data)/"states"
        states.mkdir(parents=True)
        (states/"keep.txt").write_text(program)
    protected = player_hashes(data)
    system = Path(os.environ["SystemRoot"])/"System32"
    ps = [system/"WindowsPowerShell/v1.0/powershell.exe","-NoProfile","-NonInteractive",
          "-ExecutionPolicy","RemoteSigned","-File"]
    test = Path(__file__).resolve()
    commands, receipts, slots = {}, {}, {}
    for build in builds:
        packages = test.parents[1]/build
        portable_exe, = packages.glob("*.exe")
        zip_path, = packages.glob("*.zip")
        installed, _ = easy_setup(zip_path,portable_exe,stage/build,stage/(app.USA+".iso"),data)
        profile = json.loads((installed.parent/"recomplauncher.json").read_bytes())
        support = stage/build/"support"
        with open_zip(installed) as archive:
            archive.extractall(support)
        for program in cards:
            commands[build,program] = profile_arguments(profile,installed.name,stage/(program+".iso"),data)
        for exe in (portable_exe,installed):
            for args in commands[build,app.USA]:
                p = subprocess.run([exe,*args],capture_output=True,timeout=60)
                assert p.returncode and b"sector 16 has no CD001" in p.stderr,p
        assert not tools.exists() and protected==player_hashes(data)
    print("Both revisions rejected blank media via both profile actions and both EXEs before setup.")

    def snapshot():
        return {p:(p.read_bytes(),p.stat().st_mtime_ns) for p in setup.glob("*/ready.json")}

    def launch(build,program,action):
        prepare = action=="prepare"
        args = commands[build,program][0 if prepare else 1]
        support = stage/build/"support"
        exe = stage/build/"TouristTrophy-Windows-x64.exe"
        print(build,program,action,flush=True)
        before = set((data/"logs").glob("*.log"))
        with tempfile.TemporaryDirectory(dir=scratch) as name:
            bins = [tools/p for p in ("llvm-mingw/bin","ninja","python")]+[system]
            if prepare:
                cmake = subprocess.check_output([*ps,test.with_suffix(".ps1"),exe,tools,name],text=True).strip()
                bins.insert(0,Path(cmake))
            env = dict(os.environ,CXX=str(tools/"llvm-mingw/bin/clang++.exe"),
                       PATH=os.pathsep.join(map(str,bins)),TT_DATA=str(data))
            p = subprocess.run([tools/"python/python.exe","-I","-B",test,"portable",support,*args,
                                *([] if prepare else ["--frames","10"])],cwd=stage,env=env,timeout=1500,
                               stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors="replace")
        fresh = set((data/"logs").glob("*.log"))-before
        assert player_hashes(data)==protected
        if action=="refuse":
            assert p.returncode and "Setup missing or incomplete" in p.stdout and not fresh,p.stdout[-2500:]
        elif prepare:
            assert not p.returncode and not fresh and p.stdout.count("Verified reuse of 2 compiled vector programs")==1,p.stdout[-3500:]
            path, = snapshot().keys()-receipts.keys()
            verify_slot(path.parent,build,program)
            assert slots.setdefault((build,program),path.parent)==path.parent
            receipts[path] = snapshot()[path]
        else:
            assert not p.returncode and p.stdout.count("Reusing verified EE build and warmed VU cache")==1,p.stdout[-2500:]
            session, = fresh
            log = check_launch_cache(session,slots[build,program],program,2)
            mounts = [s for s in log.splitlines() if s.startswith("[mc] card in slot")]
            assert mounts==[f"[mc] card in slot 1: {data/cards[program]}"],mounts
            assert "[mc] card file written:" not in log and "[mc] card use so far:" not in log
            cycles = 10*PAL_FIELD if program==app.EUROPE else ntsc_cycles(10)
            assert f"10 frames, {cycles} cycles: frame limit reached" in log and "[window] presenting through SDL" in log
        assert snapshot()==receipts and all(app.valid(path.parent) for path in receipts)

    for build in builds:
        support = stage/build/"support"
        exe = stage/build/"TouristTrophy-Windows-x64.exe"
        bootstrap = [*ps,test.with_name("Bootstrap.ps1"),exe,support,tools]
        subprocess.run([*bootstrap,"prepare",stage/"marker"],check=True,timeout=900)
        subprocess.run([*bootstrap,"direct",stage/"marker"],check=True,timeout=120)
        for program in cards:
            launch(build,program,"refuse")
            launch(build,program,"prepare")
            launch(build,program,"direct")
    assert len(set(slots.values()))==4
    for program in cards:
        old,new = (slots[b,program] for b in builds)
        def units(slot):
            return json.loads((slot/"game/translation.json").read_bytes())["units"]
        assert units(old)==units(new)
        assert app.fingerprint(old/"build"/app.RUNNER)!=app.fingerprint(new/"build"/app.RUNNER)
        deps.write_bytes(b"other IOP build\n")
        launch("candidate",program,"refuse")
        deps.write_bytes(b"test dependencies\n")
        inventory = json.loads(receipts.pop(new/"ready.json")[0])
        lib = next(new/k for k in inventory if k.startswith("vu/"))
        lib.rename(stage/(program+".removed"))
        unit = next((new/"game/generated").glob("unit_*.cpp"))
        unit.write_bytes(b"damaged")
        (new/"build"/app.RUNNER).rename(stage/(program+".runner"))
        (new/"build/SDL2.dll").write_bytes(b"invalid")
        launch("candidate",program,"refuse")
        launch("previous",program,"direct")
        launch("candidate",program,"prepare")
        assert units(new)==units(old) and app.fingerprint(new/"build/SDL2.dll")==inventory["build/SDL2.dll"]
        for build in ("candidate","previous","candidate"):
            launch(build,program,"direct")
    assert len(list((data/"logs").glob("*.log")))==12
    print("Four Windows slots, two repairs including SDL2, eight refusals, 12 SDL sessions and both cards intact.")


if __name__=="__main__":
    if not __debug__ or os.name!="nt":
        raise SystemExit("Require Windows and assertions")
    if sys.argv[1:2]==["portable"]:
        portable()
    else:
        with tempfile.TemporaryDirectory(prefix="TT [QA] ") as stage, tempfile.TemporaryDirectory() as scratch:
            check(Path(stage).resolve(),Path(scratch).resolve())
