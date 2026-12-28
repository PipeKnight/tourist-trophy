"""Measure chip batch boundaries across a Quick rewind on the packaged v13 clock."""
from hashlib import sha256
import os
import shutil
import subprocess
import wave

import StateExchange as exchange
from field_audio import field_offsets, quick_pcm


def build():
    exchange.versions["extended"] = 13
    runner = exchange.build("extended", jobs=1)
    home = runner.parents[1]
    original = home/"reader"
    shutil.copy2(runner, original)
    source = home/"src/runtime/src/system.cpp"
    clean = source.read_bytes()
    assert sha256(clean).hexdigest()=="c782c92b64a891b18e48652c5ec833c7eaf431c1e26581f5de176a6e598737c5"
    # Only the frame-1 writer initializes the chip. Enable core 1 noise on
    # one voice at zero pitch, with different left and right volumes.
    point = b"    iop::reset();"
    assert clean.count(point)==1
    source.write_bytes(clean.replace(point, point+b"""
    const auto probe_reg = [](unsigned off, unsigned val) {
        iop::spu2::write(0x1f900000u + off, val, 2);
    };
    probe_reg(0x59a, 0xbc00);
    probe_reg(0x788, 0x3fff); probe_reg(0x78a, 0x3fff);
    probe_reg(0x400, 0x2000); probe_reg(0x402, 0x1000);
    probe_reg(0x406, 0x000f); probe_reg(0x408, 0);
    probe_reg(0x584, 1); probe_reg(0x588, 1); probe_reg(0x590, 1);
    probe_reg(0x598, 0xc00); probe_reg(0x5a0, 1);
"""))
    try:
        subprocess.run(["cmake","--build",runner.parent,"-j","1","--target","ps2run"],check=True)
    finally:
        source.write_bytes(clean)
    assert original.read_bytes()!=runner.read_bytes()
    return original,runner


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
        env = dict(os.environ,**exchange.settings,PS2_DUMP_AUDIO=label+".wav")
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


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    readers = build()
    failures = []
    for mode in ("--pal","--ntsc"):
        try:
            check(mode,*readers)
        except Exception as error:
            failures.append(error)
    if failures:
        raise ExceptionGroup("Audio field tests failed", failures)
