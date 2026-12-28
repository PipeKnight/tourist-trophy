"""Use the published test ELF and packaged source bundles. No disc or external states."""
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/"tools"))
from check_runtime import fixture

versions = {"public":12, "paired":12, "migration":13}
work = root/"local"
settings = dict(PS2_EE_LIVE="0", PS2_VU_LIVE="0", PS2_IOP_LIVE="0", PS2_GS="cpu",
                PS2_NO_LOG_COPY="1", PS2_PEEK="101000,4", PS2_SDL_RENDERER="1",
                SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", SDL_RENDER_DRIVER="software")


def build(name, jobs=3, *, exported=False):
    dest = work/name
    source, obj = dest/"src", dest/"build"
    support = dest/"TouristTrophy/support"
    if not exported:
        subprocess.run([sys.executable,"-B",support/"tools/backend.py",source,"--downloads",work/"downloads"],
                       check=True)
    configure = ["cmake","-G","Ninja","-S",source,"-B",obj,"-DCMAKE_BUILD_TYPE=Release",
                 "-DCMAKE_CXX_FLAGS=-ffp-contract=off"]
    def compile_target(target):
        subprocess.run(["cmake","--build",obj,"-j",str(jobs),"--target",target],check=True)
    subprocess.run([*configure,"-DPS2_GENERATED="],check=True)
    compile_target("eerecomp")
    elf = dest/"test.elf"
    elf.write_bytes(fixture())
    generated = dest/"generated"
    subprocess.run([obj/"eerecomp",elf,"--out",generated],check=True)
    sdl = "-DPS2_REQUIRE_SDL2=ON" if versions[name]==13 else "-DCMAKE_REQUIRE_FIND_PACKAGE_SDL2=ON"
    subprocess.run([*configure,f"-DPS2_GENERATED={generated}",sdl],check=True)
    compile_target("ps2run")
    identity = "PIPEKNIGHT" if exported else ".tt-backend"
    print(name, "runtime", (source/identity).read_text(), "ELF",sha256(elf.read_bytes()).hexdigest())
    return obj/"ps2run"


def cycles(name, mode):
    if mode=="--pal":
        return 58982420
    return 49201164 if versions[name]==13 else 49152020


def launch(name, mode, profile, *, keys="", state=None):
    dest = work/name
    env = dict(os.environ,**settings)
    if keys:
        env["PS2_TEST_KEYS"] = keys
    cmd = [dest/"build/ps2run","test.elf",mode,"--frames","10","--no-record",
           "--game-dir",profile,"--quick-dir",profile]
    cmd.extend(["--window"] if state is None else ["--load-state",state])
    p = subprocess.run(cmd,cwd=dest,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                       timeout=60,text=True,errors="replace")
    log = p.stdout
    markers = [s for s in log.splitlines() if s.startswith(("[state]","[ee] stopped","[peek]"))]
    print(name,mode,profile.name,keys or "direct","exit",p.returncode,*markers)
    return p.returncode, log


def finished(name, mode, result, refreshes):
    status, log = result
    assert status==0 and "[peek] 00101000: 00005AA5" in log, log[-2000:]
    assert f"[ee] stopped after 10 frames, {cycles(name,mode)} cycles:" in log, log[-2000:]
    assert f"in {refreshes} refreshes" in log,log[-2000:]


def save(name, mode):
    profile = work/(name+mode)
    profile.mkdir()
    result = launch(name,mode,profile,keys="3:save,7:load")
    finished(name,mode,result,14)
    assert "[state] quick load " in result[1] and "quick load failed" not in result[1]
    state, = (profile/"states").glob("quick_*.state")
    data = state.read_bytes()
    assert data[:12]==b"PS2STATE"+struct.pack("<I",versions[name])
    print(name,mode,state.name,len(data),sha256(data).hexdigest(),
          {tag:data.rfind(tag.encode().ljust(8,b"\0")) for tag in ("iop","sio2","spu2","sif","end")})
    return state


def exchange(source, target, mode, states):
    profile = work/(source+"-into-"+target+mode)
    folder = profile/"states"
    folder.mkdir(parents=True)
    state = folder/states[source].name
    shutil.copyfile(states[source],state)
    original = state.read_bytes()
    status,log = launch(target,mode,profile,state=state)
    quick = launch(target,mode,profile,keys="7:load")
    if versions[target]==versions[source]:
        assert status==0 and "[state] loaded frame 3" in log
        assert "[peek] 00101000: 00005AA5" in log
        assert "[state] quick load " in quick[1] and "quick load failed" not in quick[1]
        finished(target,mode,quick,14)
    else:
        assert status==1 and "[state] loaded frame" not in log,log[-2000:]
        if versions[target]==12:
            # looks_like_state rejects a newer version before machine_state runs.
            assert "[state] cannot load: state file from another version" in log
            assert "[state] quick load " not in quick[1]
        else:
            reason = re.search(r"\[state\] quick load failed: (.+)",quick[1])
            assert reason and reason[1] in log, (log[-1000:],quick[1][-1000:])
        finished(target,mode,quick,10)
    assert state.read_bytes()==original==states[source].read_bytes()
    assert list(folder.glob("*.state"))==[state] and not list(profile.rglob("*.ps2"))
    print("Preserved",source,target,mode,"resumed" if status==0 else "rejected; game continued")


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    for name in versions:
        build(name)
    failures = []
    for mode in ("--ntsc","--pal"):
        states = {name:save(name,mode) for name in versions}
        for source in versions:
            for target in versions:
                try:
                    exchange(source,target,mode,states)
                except AssertionError as error:
                    failures.append((source,target,mode))
                    print("Exchange failed", failures[-1],error)
    assert not failures, failures
