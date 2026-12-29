"""Use disposable builds to separate SDL reconnect, delayed removal and stale scripted releases."""
import csv
from hashlib import sha256
import importlib.util
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from unittest.mock import patch as mock_patch
import wave

root = Path(__file__).resolve().parents[1]
work = root / "local"
sys.path[:0] = [str(work / "support/tools"), str(root / "tools")]
import backend
import desktop
from check_runtime import fixture, ntsc_cycles


def run(label, *, axis, overlap, delayed=False, corrected=False, short=None):
    profile = "racing-triggers" if axis else "classic"
    out = work / f"{label}-{profile}"
    out.mkdir()
    script = out / "pad.txt"
    control = "axis 0 righttrigger 32767" if axis else "button 0 a"
    # Reconnect within the duration of a hold on the removed device. A
    # pending release at 24/60 must not shorten the following 18-frame press.
    commands = ["1 plug 0"]
    for frame in (8, 44):
        commands += [f"{frame} {control} {16 if overlap else 6}", f"{frame+4} unplug 0",
                     f"{frame+8} plug 0", f"{frame+10} {control} 18"]
    script.write_text("\n".join(commands) + "\n")
    env = {k:v for k,v in os.environ.items() if not k.startswith(("GT4_", "PS2_"))}
    env.update(SDL_VIDEODRIVER="dummy", SDL_RENDER_DRIVER="software", SDL_AUDIODRIVER="dummy",
               PS2_NO_LOG_COPY="1", PS2_GS="cpu", PS2_EE_LIVE="0", PS2_VU_LIVE="0",
               PS2_PAD_PROFILE=profile, PS2_PAD_SCRIPT=str(script), PS2_PAD_LOG="1",
               PS2_SDL_RENDERER="1", PS2_FRAME_LOG="frames.txt", PS2_ONE_THREAD="1",
                PS2_HITCH_LOG="60", PS2_WHEEL_FFB="off", PS2_NO_BEEP="1")
    if short == "sdl":
        del env["PS2_HITCH_LOG"]
        env["PS2_SDL_TIMING"] = "1"
    shutil.copyfile(work/"game"/desktop.PROGRAM, out/desktop.PROGRAM)
    result = subprocess.run([work/"build"/desktop.RUNNER, desktop.PROGRAM, "--window", "--ntsc",
                             "--frames", "84", "--no-record", "--game-dir", out, "--quick-dir", out],
                            cwd=out, env=env, timeout=40, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    log = result.stdout.decode(errors="replace")
    print("\n".join(l for l in log.splitlines() if l.startswith(("[pad]", "[hitch]", "[ee] stopped", "[audio] the device"))))
    assert not result.returncode and f"84 frames, {ntsc_cycles(84)} cycles: frame limit reached" in log, log[-2000:]
    events = re.findall(r"^\[pad\] ps2run virtual controller 0 (.*?) port 1$",log,re.M)
    assert events == ["(virtual) in", "unplugged from"] * 2 + ["(virtual) in"], events
    samples = [(int(t),buttons,int(rt)) for t,buttons,rt in re.findall(
        r"^\[pad\] frame (\d+) port 1 buttons (\w+) .*, lt 0 rt (\d+)$",log,re.M) if int(t)>=8]
    expected = []
    for t in (8,44):
        release = t+16 if overlap and not corrected else t+28
        expected += [(t,"4000",255 if axis else 0),(t+4,"0000",0),
                     (t+10,"4000",255 if axis else 0),(release,"0000",0)]
    assert samples == expected, (samples,expected)
    with (out/"frames.txt").open() as stream:
        rows = list(csv.DictReader(stream,delimiter=" "))
    assert [int(r["frame"]) for r in rows] == list(range(2,85))
    wall = {int(r["frame"]):float(r["wall_ms"]) for r in rows}
    changes = {i:wall[i] for i in (12,16,48,52)}
    slow = [i for i in wall if wall[i]>100]
    print(label, profile, "unplug/plug ms", changes, "over 100 ms", slow)
    if short:
        assert {12,48} <= set(slow), changes
        for marker in ("handling the event of type 0x654", "SDL_GameControllerClose"):
            times = re.findall(rf"{marker} took ([\d.]+) ms", log)
            assert len(times) == (0 if short == "sdl" else 2), times
            assert all(100 < float(t) < 250 for t in times), times
        print("120 ms close:",short,changes,"logging threshold verified")
    elif delayed:
        times = re.findall(r"handling the event of type 0x654 took ([\d.]+) ms",log)
        assert len(times)==2 and min(map(float,times))>=225 and {12,48} <= set(slow), times
    else:
        assert max(changes.values()) <= 100, changes


assert __debug__ and backend.ROOT == work/"support"
assert backend.revision()=="01ed8e8c03548f6dc349e92e3c5699a6657a9deb6cb6505e315e8cbedd10fe06"
src = work/"src"
backend.prepare(src,work/"downloads")
window = src/"host/window.cpp"
original = window.read_bytes()
assert sha256(original).hexdigest()=="6f1a3646554e50cfb38dc579f48e527d989d00c09a2ed02ff5208d0768868cb5"
(work/"game").mkdir()
(work/"game"/desktop.PROGRAM).write_bytes(fixture())
desktop.compile_runner(src, backend.ROOT/"gt4", work, Path(shutil.which("clang++")).absolute(), 1)
for axis in (False,True):
    run("released", axis=axis, overlap=False)
    run("overlap", axis=axis, overlap=True)

def rebuild(before, after):
    assert original.count(before)==1
    window.write_bytes(original.replace(before,after))
    subprocess.run(["cmake","--build",work/"build","-j","1","--target","ps2run"], check=True)

close = b"SDL_GameControllerClose(pad);"
rebuild(close,b"SDL_Delay(240); "+close)
run("delayed-close",axis=False,overlap=False,delayed=True)
detach = b"SDL_JoystickClose(v.joystick);"
rebuild(detach,b"std::erase_if(g_holds, [n](const Hold &h) { return h.pad == n; });\n        "+detach)
unplug = window.read_bytes()
assert sha256(unplug).hexdigest()=="21decb0b7f96baea873576e6522cfa1c1331db6d319187cc7937f7cc1fe7ca96"
for axis in (False,True):
    run("discard",axis=axis,overlap=True,corrected=True)
    run("control",axis=axis,overlap=False,corrected=True)
print("Virtual SDL only. No timing inference about physical controller enumeration.")

# Apply the actual diff to the exact window.cpp from the unplug candidate.
# Keep test delays out of the patch. Check the reverse before instrumentation.
patch = root/"tests/sdl-events.patch"
# The user-level Git setting can otherwise rewrite every LF in the extracted
# source, including when reversing the patch outside the checkout.
apply = ["git","-c","core.autocrlf=false","apply","--no-index"]
env = dict(os.environ, GIT_CEILING_DIRECTORIES=str(work))
subprocess.run([*apply,patch], cwd=src, env=env, check=True)
trial_source = window.read_bytes()
assert sha256(trial_source).hexdigest()=="f239484831572ebd9fc10813025ed312cecdd81521a2f07d9106b51e3609e0f3"
assert b"test_delay" not in trial_source
subprocess.run([*apply,"--reverse",patch], cwd=src, env=env, check=True)
assert window.read_bytes() == unplug
print("SDL timing patch", sha256(patch.read_bytes()).hexdigest(),
      "window.cpp",sha256(trial_source).hexdigest(),"exact reversal")
window.write_bytes(trial_source)
subprocess.run(["cmake","--build",work/"build","-j","1","--target","ps2run"], check=True)
for axis in (False,True):
    run("timed-overlap",axis=axis,overlap=True,corrected=True)
    run("timed-control",axis=axis,overlap=False,corrected=True)
window.write_bytes(trial_source.replace(close,b"SDL_Delay(120); "+close))
subprocess.run(["cmake","--build",work/"build","-j","1","--target","ps2run"], check=True)
for mode in ("full","sdl"):
    run("short-"+mode,axis=False,overlap=True,corrected=True,short=mode)

# Use the release source again, without the scripted hold correction. Keep
# the inputs identical and change only the location of two 620 ms delays.
# Threads sample the script asynchronously, so use nonoverlapping holds and
# match the measured stall to the observed frame, not the scheduled instant.
injections = (
    (b"void open_pad(int device) {", b"""
void test_delay(const char *point) {
    static int next = 0;
    const auto frame = ps2::frames_run();
    if (next == 2 || frame < (next ? 126 : 42) || !std::getenv(point)) return;
    ++next;
    std::fprintf(stderr, "[probe] %s at %llu\\n", point, static_cast<unsigned long long>(frame));
    SDL_Delay(620);
}
void open_pad(int device) {"""),
    (b"g_pads[port] = SDL_GameControllerOpen(device);",
     b'test_delay("QA_OPEN"); g_pads[port] = SDL_GameControllerOpen(device);'),
    (close, b'test_delay("QA_CLOSE"); ' + close),
    (b"const EventTimer event_timer{e.type};",
     b'const EventTimer event_timer{e.type};\n        if (e.type == SDL_CONTROLLERDEVICEREMOVED) test_delay("QA_HANDLER");'),
    (b"poll_port(0);", b'test_delay("QA_PORT1"); poll_port(0);'),
    (b"poll_port(1);", b'test_delay("QA_PORT2"); poll_port(1);'),
    (b"show_notice();", b'test_delay("QA_NOTICE"); show_notice();'),
    (b"const auto flip = log ? ps2::hitch::now_ns() : 0;\n    SDL_RenderPresent(g_renderer);",
     b'const auto flip = log ? ps2::hitch::now_ns() : 0;\n    test_delay("QA_PRESENT"); SDL_RenderPresent(g_renderer);'),
    # The sprite ELF has no SPU2 writes. Feed a nonzero test signal to the
    # real pipe at the NTSC rate, before each post to the window thread.
    (b"ps2::g_options.on_vblank = [] {", b"""ps2::g_options.on_vblank = [] {
        std::int16_t block[64];
        for (int i = 0; i < 64; ++i) block[i] = i < 32 ? 600 : -600;
        for (int i = 0; i < 25; ++i) queue_audio(block, 32);"""),
)


def inject(source):
    for before, after in injections:
        assert source.count(before) == 1, before
        source = source.replace(before, after)
    # Both the timed and untimed paths have to reach the same delay.
    assert source.count(b"SDL_PollEvent(&e)") == 2
    return source.replace(b"SDL_PollEvent(&e)", b'(test_delay("QA_POLL"), SDL_PollEvent(&e))')


patterns = {
    "QA_POLL": r"SDL_PollEvent took ([\d.]+) ms",
    "QA_CLOSE": r"handling the event of type 0x654 took ([\d.]+) ms",
    "QA_OPEN": r"handling the event of type 0x653 took ([\d.]+) ms",
    "QA_PRESENT": r"SDL upload [\d.]+ ms, draw [\d.]+ ms, present ([\d.]+) ms",
    "QA_PORT1": r"reading controller port 1 took ([\d.]+) ms",
    "QA_PORT2": r"reading controller port 2 took ([\d.]+) ms",
    "QA_NOTICE": r"showing the notice took ([\d.]+) ms",
}
after_events = {"QA_PORT1", "QA_PORT2", "QA_NOTICE"}


def threaded(point, trace, *, trial=False):
    out = work / (("trial-" if trial else "release-") + trace + "-" + point)
    out.mkdir()
    script = out / "pad.txt"
    script.write_text("1 plug 0\n30 button 0 a 4\n42 unplug 0\n54 plug 0\n70 button 0 a 4\n"
                      "126 unplug 0\n138 plug 0\n154 button 0 a 4\n")
    env = {k:v for k,v in os.environ.items() if not k.startswith(("GT4_", "PS2_", "QA_"))}
    env.update(SDL_VIDEODRIVER="dummy", SDL_RENDER_DRIVER="software", SDL_AUDIODRIVER="dummy",
               PS2_NO_LOG_COPY="1", PS2_GS="cpu", PS2_EE_LIVE="0", PS2_VU_LIVE="0",
               PS2_PAD_PROFILE="classic", PS2_PAD_SCRIPT=str(script), PS2_PAD_LOG="1",
               PS2_SDL_RENDERER="1", PS2_FRAME_LOG="frames.txt",
               PS2_WHEEL_FFB="off", PS2_NO_BEEP="1", PS2_SCALE="1", PS2_AUDIO_PUSHLOG="push.txt",
               PS2_AUDIO_DUMP="mixed.wav", PS2_AUDIO_HEARD="heard.wav")
    if trace == "full":
        env["PS2_HITCH_LOG"] = "60"
    elif trace == "sdl":
        env["PS2_SDL_TIMING"] = "1"
    else:
        assert trace == "off"
    delayed = point in patterns or point == "QA_HANDLER"
    if delayed:
        env[point] = "1"
    shutil.copyfile(work/"game"/desktop.PROGRAM, out/desktop.PROGRAM)
    result = subprocess.run([work/"build"/desktop.RUNNER, desktop.PROGRAM, "--window", "--ntsc",
                             "--frames", "204", "--no-record", "--game-dir", out, "--quick-dir", out],
                            cwd=out, env=env, timeout=40, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    log = result.stdout.decode(errors="replace")
    print(point, "\n".join(l for l in log.splitlines() if l.startswith(
          ("[probe]", "[pad]", "[hitch]", "[ee] stopped", "[audio] the device", "[audio] the sound ran dry"))))
    assert not result.returncode and f"204 frames, {ntsc_cycles(204)} cycles: frame limit reached" in log
    assert re.findall(r"^\[pad\] ps2run virtual controller 0 (.*?) port 1$",log,re.M) == [
        "(virtual) in", "unplugged from"] * 2 + ["(virtual) in"]
    with (out/"frames.txt").open() as stream:
        rows = list(csv.DictReader(stream,delimiter=" "))
    assert [int(r["frame"]) for r in rows] == list(range(2,205))
    gaps = [(int(r["frame"]),float(r["wall_ms"]),float(r["wait_window_ms"]),float(r["wait_sound_ms"]))
            for r in rows if float(r["wall_ms"]) > 100]
    delays = {name:[float(t) for t in re.findall(pattern,log) if float(t) > 440]
              for name,pattern in patterns.items()}
    at = [int(f) for f in re.findall(rf"^\[probe\] {point} at (\d+)$",log,re.M)]
    audio, = re.findall(r"queue ran dry (\d+) times \(about ([\d.]+) s .*?\), (\d+) samples dropped",log)
    pushes = [int(row.split()[3]) for row in (out/"push.txt").read_text().splitlines() if row.split()[1]=="32"]
    assert pushes == [f for f in range(1,205) for _ in range(25)]
    sizes = []
    for tap in ("mixed", "heard"):
        with wave.open(str(out/(tap+".wav"))) as stream:
            assert (stream.getframerate(),stream.getnchannels(),stream.getsampwidth()) == (48000,2,2)
            data = stream.readframes(stream.getnframes())
            assert len(data)==stream.getnframes()*4 and any(data)
            sizes.append(len(data)//4)
    silence = (sizes[1]-sizes[0])/48000
    print("Threaded",out.name,"gaps (frame/wall/window/sound)",gaps,"delays",delays,"audio",audio,
          "mixed/heard",sizes,"missing seconds",silence)
    assert abs(silence-float(audio[1])) <= .006 and int(audio[2])==0
    if trace != "full":
        assert "PS2_HITCH_LOG=" not in log and "[hitch] frame " not in log
    expected = "QA_CLOSE" if point == "QA_HANDLER" else point
    if (trace == "off" or (trace == "sdl" and not trial and point != "QA_PRESENT") or
            (not trial and point in after_events)):
        expected = None
    assert all(len(times)==(2 if expected==name else 0) for name,times in delays.items())
    combined = re.findall(r"reading the controllers and the notice took ([\d.]+) ms", log)
    assert len(combined) == (2 if trace == "full" and point in after_events else 0), combined
    assert all(float(t) > 440 for t in combined)
    # A slow removal event by itself cannot establish a slow close call.
    for mode, call in (("QA_OPEN","Open"),("QA_CLOSE","Close")):
        times = re.findall(rf"SDL_GameController{call} took ([\d.]+) ms", log)
        assert len(times) == (2 if trial and trace != "off" and point == mode else 0), times
        assert all(float(t) > 440 for t in times)
    if delayed:
        assert len(at)==2 and 42<=at[0]<90 and 126<=at[1]<180
        for frame in at:
            assert any(frame<=f<=frame+6 and wall>400 and wait>400 for f,wall,wait,_ in gaps)
        assert int(audio[0])==2 and silence>0
    else:
        assert not gaps and not at and int(audio[0])==0 and silence==0


def launch_checks():
    """Run the release parser and play path with a prepared sprite, bypassing disc preparation only."""
    folder = work/"launch"
    (folder/"tools").mkdir(parents=True)
    source = folder/"tools/desktop.py"
    source.write_bytes(Path(desktop.__file__).read_bytes())
    launcher_patch = root/"tests/sdl-launch.patch"
    subprocess.run([*apply,launcher_patch],cwd=folder,env=env,check=True)
    spec = importlib.util.spec_from_file_location("trial_launcher",source)
    trial = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(trial)
    print("Trial launcher",sha256(source.read_bytes()).hexdigest())
    subprocess.run([*apply,"--reverse",launcher_patch],cwd=folder,env=env,check=True)
    assert source.read_bytes()==Path(desktop.__file__).read_bytes()
    disc = folder/"blank.iso"
    disc.write_bytes(bytes(17*2048))
    compiler = Path(shutil.which("clang++")).absolute()
    poisoned = dict(PS2_HITCH_LOG="60", PS2_PRESENT_LOG="unexpected.txt", PS2_SDL_TIMING="1",
                    PS2_GPU_SUBMIT_THREAD="1", PS2_PAD_SCRIPT="invalid.txt", GT4_DATA="bad",
                    QA_POLL="1", SDL_VIDEODRIVER="dummy", SDL_RENDER_DRIVER="software", SDL_AUDIODRIVER="dummy")
    for label,app,enabled in (("released",desktop,False),("opt-in",trial,True),("default",trial,False)):
        data = folder/label
        args = ["desktop.py","--direct","--disc",str(disc),"--data-dir",str(data),"--api","software",
                "--presentation","sdl","--frames","204","--no-card","--scale","1","--quick-start"]
        if enabled:
            args.append("--sdl-timing")
        with (mock_patch.dict(os.environ,poisoned), mock_patch.object(sys,"argv",args),
              mock_patch.object(app,"setup_locked",return_value=(work,compiler)),
              mock_patch.object(app,"known_disc",return_value=None)):
            app.main()
        log, = (data/"logs").glob("*.log")
        text = log.read_text(errors="replace")
        variables, = re.findall(r"^\[env\] PS2_ variables set: (.*)$",text,re.M)
        assert not any(key+"=" in variables for key in poisoned if key.startswith(("GT4_","PS2_"))
                       and key!="PS2_SDL_TIMING"),variables
        assert ("PS2_SDL_TIMING=1" in variables)==enabled and "[hitch] frame " not in text
        assert "[window] presenting through SDL" in text and "PS2_SDL_RENDERER=1" in variables
        assert text.count("[probe] QA_POLL at ")==2 and f"204 frames, {ntsc_cycles(204)} cycles:" in text
        times = re.findall(patterns["QA_POLL"],text)
        assert len(times)==(2 if enabled else 0) and all(float(t)>440 for t in times),times
        print("Launcher",label,"two delays, SDL poll reports",times,"full tracing off")


failures = []
for trial in (False, True):
    window.write_bytes(inject(trial_source if trial else original))
    subprocess.run(["cmake","--build",work/"build","-j","1","--target","ps2run"], check=True)
    for trace in ("full","sdl","off"):
        modes = ("control-before", *patterns, "QA_HANDLER", "control-after")
        for mode in modes:
            try:
                threaded(mode, trace, trial=trial)
            except AssertionError as err:
                print(trial,trace,mode,"failed:",repr(err))
                failures.append((trial,trace,mode))
assert not failures, failures
print("60 threaded runs, 5100 synthetic audio batches per run; dummy devices only")
launch_checks()
