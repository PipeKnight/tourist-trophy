"""Measure chip batch boundaries across a Quick rewind on the v13 clock of ps2nr, without a disc.

Usage: FieldAudio.py SOURCE, a tree from tools/backend.py. Builds the synthetic test program there in ../field-audio."""
from hashlib import sha256
import os
import shutil
import subprocess
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from check_runtime import fixture
from field_audio import active_tail, check_span, field_offsets, quick_pcm, resume_tail, verify_quick


settings = dict(PS2_EE_LIVE="0", PS2_VU_LIVE="0", PS2_IOP_LIVE="0", PS2_GS="cpu",
                PS2_NO_LOG_COPY="1", PS2_PEEK="101000,4", PS2_SDL_RENDERER="1",
                SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", SDL_RENDER_DRIVER="software")
jobs = os.environ.get("CMAKE_BUILD_PARALLEL_LEVEL", "2")


def compile_runner(home, source):
    """Translate the two-sprite program and link it with the runtime in home/src."""
    home.mkdir()
    shutil.copytree(source, home/"src")
    obj = home/"build"
    configure = ["cmake","-G","Ninja","-S",home/"src","-B",obj,"-DCMAKE_BUILD_TYPE=Release",
                 "-DCMAKE_CXX_FLAGS=-ffp-contract=off"]
    subprocess.run([*configure,"-DPS2_GENERATED="],check=True)
    subprocess.run(["cmake","--build",obj,"-j",jobs,"--target","eerecomp"],check=True)
    (home/"test.elf").write_bytes(fixture())
    subprocess.run([obj/"eerecomp",home/"test.elf","--out",home/"generated"],check=True)
    subprocess.run([*configure,f"-DPS2_GENERATED={home/'generated'}","-DPS2_REQUIRE_SDL2=ON"],check=True)
    subprocess.run(["cmake","--build",obj,"-j",jobs,"--target","ps2run"],check=True)
    return obj/"ps2run"


def build(source):
    home = source.resolve(strict=True).parent/"field-audio"
    runner = compile_runner(home, source)
    original = home/"reader"
    shutil.copy2(runner, original)
    source = home/"src/runtime/src/system.cpp"
    clean = source.read_bytes()
    # Only the frame-1 writer initializes the chip. Enable core 1 noise on
    # one voice at zero pitch, with different left and right volumes.
    point = b"    iop::reset();"
    assert clean.count(point)==1
    voice = b"""
    const auto probe_reg = [](unsigned off, unsigned val) {
        iop::spu2::write(0x1f900000u + off, val, 2);
    };
    probe_reg(0x59a, 0xbc00);
    probe_reg(0x788, 0x3fff); probe_reg(0x78a, 0x3fff);
    probe_reg(0x400, 0x2000); probe_reg(0x402, 0x1000);
    probe_reg(0x406, 0x000f); probe_reg(0x408, 0);
    probe_reg(0x584, 1); probe_reg(0x588, 1); probe_reg(0x590, 1);
    probe_reg(0x598, 0xc00); probe_reg(0x5a0, 1);
"""
    source.write_bytes(clean.replace(point, point+voice))
    try:
        subprocess.run(["cmake","--build",runner.parent,"-j",jobs,"--target","ps2run"],check=True)
    finally:
        source.write_bytes(clean)
    assert original.read_bytes()!=runner.read_bytes()
    early = home/"early"
    shutil.copy2(runner,early)
    point = b"void vblank() {\n    ++g_frames;"
    assert clean.count(point)==1
    source.write_bytes(clean.replace(point,point+b"\n    if (g_frames == 8) {"+voice+b"    }\n"))
    try:
        subprocess.run(["cmake","--build",runner.parent,"-j",jobs,"--target","ps2run"],check=True)
    finally:
        source.write_bytes(clean)
    assert runner.read_bytes()!=early.read_bytes()
    return original,early,runner


def check(mode, reader, writer):
    dest = reader.parent/mode[2:]
    (dest/"states").mkdir(parents=True)
    initial = dest/"first.state"
    pal = mode=="--pal"
    start = 360 if pal else 300
    quick = dest/"states"/f"quick_2026-12-28_00-00-00_f{start:06}.state"

    def samples(n):
        # This test starts the oscillator at reset. Retail starts it later.
        cycles = 5898242*n if pal else 4920116*n+2*(n//5)
        # kernel::run dispatches events while g_now < g_target. An event
        # due exactly at the IOP target waits until the next slice.
        return (cycles//8-1)//(768*32)*32

    def play(label,stop,load=None,save=None,live=False):
        env = dict(os.environ,**settings,PS2_DUMP_AUDIO=label+".wav")
        cmd = [writer if load is None else reader,reader.parent/"test.elf",mode,"--no-record",
               "--frames",str(stop),"--game-dir",dest,"--quick-dir",dest]
        if load:
            cmd.extend(["--load-state",load])
        if save:
            cmd.extend(["--save-state",save])
        if live:
            env["PS2_TEST_KEYS"] = "480:load"
        if label=="trace":
            cmd.append("--window")
            env.update(PS2_AUDIO_PUSHLOG="pushes.txt",PS2_NO_BEEP="1")
        result = subprocess.run(cmd,cwd=dest,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                text=True,errors="replace",timeout=120)
        log = result.stdout
        (dest/(label+".log")).write_text(log)
        cycles = 5898242*stop if pal else 4920116*stop+2*(stop//5)
        assert not result.returncode and f"stopped after {stop} frames, {cycles} cycles:" in log, log[-2400:]
        assert "[peek] 00101000: 00005AA5" in log
        if load:
            frame = start if load==quick else 1
            assert f"[state] loaded frame {frame}" in log.splitlines(),log[-2200:]
        if live:
            assert f"[state] quick load {quick} (frame {start})" in log,log[-2200:]
        with wave.open(str(dest/(label+".wav"))) as wav:
            assert (wav.getframerate(),wav.getsampwidth(),wav.getnchannels())==(48000,2,2)
            data = wav.readframes(wav.getnframes())
        print(mode,label,cycles,len(data)//4,sha256(data).hexdigest(),len(set(data)))
        assert len(data)%128==0 and len(set(data))>32
        return data

    seed = play("seed",2,save="1:first.state")
    assert len(seed)==4*samples(2)
    before = initial.read_bytes()
    full = play("continuous",600,initial,save=f"{start}:states/{quick.name}")
    saved = quick.read_bytes()
    prefix = play("at480",480,initial)
    tail = play("startup",600,quick)
    rewind = play("rewind",600,initial,live=True)
    assert before==initial.read_bytes() and saved==quick.read_bytes()
    assert full.startswith(prefix) and full.endswith(tail) and rewind==prefix+tail
    counts = [len(x)//4 for x in (full,prefix,tail,rewind)]
    expected = [samples(600)-samples(1),samples(480)-samples(1),samples(600)-samples(start)]
    expected.append(expected[1]+expected[2])
    print(mode,"measured",counts,"predicted",expected)
    assert counts==expected
    fixed = 960 if pal else 800
    old = full[:-4*120*fixed]+full[-4*(600-start)*fixed:]
    assert (old==rewind)==pal
    for delta in (-128,128):
        split = len(prefix)+delta
        shifted = full[:split]+full[len(full)-len(tail)+delta:]
        assert len(shifted)==len(rewind) and shifted!=rewind
    print(mode,"startup and live exact; fixed samples per field", "matched" if pal else "rejected")
    assert play("trace",600,initial)==full
    rows = (dest/"pushes.txt").read_text().splitlines()
    print(mode,"events",len(rows),rows[:2],rows[-2:])
    offsets = field_offsets(rows,full,first=1,last=600)
    assert all(offsets[n]==4*(samples(n)-samples(1)) for n in range(1,601))
    assert quick_pcm(full,offsets,start=start,pal=pal)==(tail,rewind)
    for changed in (rows[1:],rows[:-1],rows+rows[-1:],["nan 32 0 1"]+rows[1:],
                    ["0 32 0 2"]+rows[1:],["0 64 0 1"]+rows[1:]):
        try:
            field_offsets(changed,full,first=1,last=600)
        except ValueError:
            continue
        raise AssertionError("Corrupt trace accepted")
    try:
        quick_pcm(full,offsets,start=start,pal=not pal)
    except ValueError:
        pass
    else:
        raise AssertionError("Wrong video rate accepted")
    assert before==initial.read_bytes() and saved==quick.read_bytes()
    print(mode,"599 field boundaries exact; six bad traces and wrong region rejected")


def ride(mode, reader, writer):
    """Exercise the headless input test's 120/180/240 field offsets."""
    pal = mode=="--pal"
    first = 4290 if pal else 4050
    save, load, last = first+120, first+180, first+240
    dest = reader.parent/("ride"+mode)
    (dest/"states").mkdir(parents=True)
    state = dest/"ride.state"
    def run(name, stop, initial=None, keys=None):
        cmd = [reader if initial else writer,reader.parent/"test.elf",mode,"--no-record",
               "--frames",str(stop),"--game-dir",dest,"--quick-dir",dest]
        env = dict(os.environ,**settings,PS2_DUMP_AUDIO=name+".wav",PS2_NO_BEEP="1")
        if initial:
            cmd.extend(["--load-state",initial])
        else:
            cmd.extend(["--save-state",f"{first}:{state}"])
        if keys:
            env["PS2_TEST_KEYS"]=keys
        if name=="trace":
            cmd.append("--window")
            env["PS2_AUDIO_PUSHLOG"]="trace.txt"
        result = subprocess.run(cmd,cwd=dest,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                text=True,errors="replace",timeout=120)
        log = result.stdout
        cycles = 5898242*stop if pal else 4920116*stop+2*(stop//5)
        assert not result.returncode and f"stopped after {stop} frames, {cycles} cycles:" in log, log[-2400:]
        if initial:
            assert f"[state] loaded frame {save if name=='startup' else first}" in log.splitlines()
        if keys:
            assert "[state] quick load " in log and f"(frame {save})" in log
        with wave.open(str(dest/(name+".wav"))) as wav:
            assert (wav.getframerate(),wav.getsampwidth(),wav.getnchannels())==(48000,2,2)
            pcm = wav.readframes(wav.getnframes())
        print(mode,"ride",name,stop,cycles,len(pcm)//4,sha256(pcm).hexdigest())
        return pcm
    run("seed",first+1)
    original = state.read_bytes()
    prefix = run("prefix",load,state)
    rewind = run("rewind",last,state,f"{save}:save,{load}:load")
    quick, = (dest/"states").glob("quick_*.state")
    snap = quick.read_bytes()
    startup = run("startup",last,quick)
    trace = run("trace",last,state)
    offsets = field_offsets((dest/"trace.txt").read_text().splitlines(),trace,first=first,last=last)
    assert prefix==trace[:offsets[load]]
    args = dict(first=first,save=save,load=load,last=last,pal=pal)
    assert resume_tail(rewind,prefix,**args)==startup==active_tail(trace,offsets,start=save,last=last,pal=pal)
    check_span(startup,first=save,last=last,pal=pal)
    for changed in (prefix[:-128],prefix+b"\0"*128,bytes(len(prefix)),prefix[1:],prefix[::-1]):
        try:
            if resume_tail(rewind,changed,**args)!=startup:
                continue
        except ValueError:
            continue
        raise AssertionError("Corrupt headless boundary accepted")
    assert state.read_bytes()==original and quick.read_bytes()==snap
    print(mode,"headless prefix and F8 exact against window trace, five bad prefixes rejected")


def delayed(mode, reader, writer):
    pal = mode=="--pal"
    start = 360 if pal else 300
    dest = reader.parent/("late"+mode)
    (dest/"states").mkdir(parents=True)
    quick = dest/"states"/f"quick_2026-12-28_00-00-00_f{start:06}.state"
    cycles = 3538945200 if pal else 2952069840
    for action in ("save","load","rewind","threaded","rollback"):
        cmd = [reader if action=="load" else writer,reader.parent/"test.elf",mode,"--no-record",
               "--frames","600","--game-dir",dest,"--quick-dir",dest]
        env = dict(os.environ,**settings,PS2_DUMP_AUDIO=action+".wav",PS2_NO_BEEP="1")
        if action=="load":
            cmd.extend(["--load-state","newest"])
        else:
            cmd.append("--window")
            env["PS2_AUDIO_PUSHLOG"]=action+".txt"
            if action!="threaded":
                cmd.extend(["--frame-every","60","--frames-dir","."])
            if action=="save":
                cmd.extend(["--save-state",f"{start}:states/{quick.name}"])
            else:
                env["PS2_TEST_KEYS"]="480:load"
        if action=="rollback":
            bad = bytearray(saved)
            bad[bad.rindex(b"iop"+bytes(5))] ^= 1
            quick.write_bytes(bad)
        p = subprocess.run(cmd,cwd=dest,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                           text=True,errors="replace",timeout=120)
        log = p.stdout
        assert not p.returncode and f"stopped after 600 frames, {cycles} cycles:" in log, log[-2400:]
        assert "[peek] 00101000: 00005AA5" in log
        if action=="load":
            assert f"[state] loaded frame {start}" in log.splitlines()
        if action=="rollback":
            assert "[state] quick load failed: state section mismatch at iop" in log
        if action in ("rewind","threaded"):
            assert f"[state] quick load {quick} (frame {start})" in log
        with wave.open(str(dest/(action+".wav"))) as wav:
            assert (wav.getframerate(),wav.getsampwidth(),wav.getnchannels())==(48000,2,2)
            pcm = wav.readframes(wav.getnframes())
        rows = None if action=="load" else (dest/(action+".txt")).read_text().splitlines()
        print(mode,"late",action,len(pcm)//4,sha256(pcm).hexdigest())
        if action=="save":
            reference = pcm
            offsets = field_offsets(rows,pcm,first=0,last=600)
            assert offsets[8]==0 and offsets[9]>0
            saved = quick.read_bytes()
            continue
        assert quick.read_bytes()==(bad if action=="rollback" else saved)
        args = dict(start=start,pal=pal,action=action)
        verify_quick(reference,offsets,pcm,events=rows,**args)
        if action=="load":
            continue
        markers = [i for i,line in enumerate(rows) if line.split()[1]=="100000"]
        i = markers[479]
        # Move a single batch across 480. Keep the two frame IDs valid
        # and the total duration unchanged, including on the repeat visit.
        moved = rows[:i-1]+[rows[i],rows[i+1]]+rows[i+1:]
        for invalid in (moved,rows[:i]+rows[i+1:],rows+[rows[-1]]):
            try:
                verify_quick(reference,offsets,pcm,events=invalid,**args)
            except ValueError:
                continue
            raise AssertionError("Corrupt F8 trace accepted")
    print(mode,"late oscillator: startup, captured and uncaptured rewind, rollback and nine mutations passed")


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    reader,early,late = build(Path(sys.argv[1]))
    failures = []
    for mode in ("--pal","--ntsc"):
        for test,writer in ((ride,late),(check,early),(delayed,late)):
            try:
                test(mode,reader,writer)
            except Exception as error:
                failures.append(error)
    if failures:
        raise ExceptionGroup("Audio field tests failed", failures)
