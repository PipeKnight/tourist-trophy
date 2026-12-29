"""Use disposable builds to separate SDL reconnect, delayed removal and stale scripted releases."""
import csv
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import wave

root = Path(__file__).resolve().parents[1]
work = root / "local"
sys.path[:0] = [str(work / "support/tools"), str(root / "tools")]
import backend
import desktop
from check_runtime import fixture, ntsc_cycles


def run(label, *, axis, overlap, delayed=False, corrected=False):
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
    if delayed:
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
for axis in (False,True):
    run("discard",axis=axis,overlap=True,corrected=True)
    run("control",axis=axis,overlap=False,corrected=True)
print("Virtual SDL only. No timing inference about physical controller enumeration.")

# Use the release source again, without the scripted hold correction. Keep
# the inputs identical and change only the location of two 620 ms delays.
# Threads sample the script asynchronously, so use nonoverlapping holds and
# match the measured stall to the observed frame, not the scheduled instant.
injected = original
for before, after in (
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
    (b"    poll_port(0);\n    poll_port(1);\n    show_notice();",
     b'    test_delay("QA_PORT1"); poll_port(0);\n    test_delay("QA_PORT2"); poll_port(1);\n'
     b'    test_delay("QA_NOTICE"); show_notice();'),
    (b"const auto flip = log ? ps2::hitch::now_ns() : 0;\n    SDL_RenderPresent(g_renderer);",
     b'const auto flip = log ? ps2::hitch::now_ns() : 0;\n    test_delay("QA_PRESENT"); SDL_RenderPresent(g_renderer);'),
    # The sprite ELF has no SPU2 writes. Feed a nonzero test signal to the
    # real pipe at the NTSC rate, before each post to the window thread.
    (b"ps2::g_options.on_vblank = [] {", b"""ps2::g_options.on_vblank = [] {
        std::int16_t block[64];
        for (int i = 0; i < 64; ++i) block[i] = i < 32 ? 600 : -600;
        for (int i = 0; i < 25; ++i) queue_audio(block, 32);"""),
):
    assert injected.count(before) == 1, before
    injected = injected.replace(before, after)
# Both the timed and untimed paths have to reach the same delay.
assert injected.count(b"SDL_PollEvent(&e)") == 2
injected = injected.replace(b"SDL_PollEvent(&e)", b'(test_delay("QA_POLL"), SDL_PollEvent(&e))')
window.write_bytes(injected)
subprocess.run(["cmake","--build",work/"build","-j","1","--target","ps2run"], check=True)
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


def event_timing(source):
    """Exercise SDL diagnostics without changing the hitch flag used by GPU submission."""
    at = source.index(b"// a new controller takes")
    source = source[:at] + br'''static double event_limit_ms() {
    return ps2::hitch::on() ? ps2::hitch::threshold_ms() / 3 : sdl_timing_limit();
}

struct PadCallTimer {
    const char *name;
    double limit = event_limit_ms();
    ps2::hitch::Clock::time_point start = limit > 0 ? ps2::hitch::Clock::now() : ps2::hitch::Clock::time_point{};
    ~PadCallTimer() {
        if (limit <= 0) return;
        const double ms = ps2::hitch::ms_since(start);
        if (ms > limit) std::fprintf(stderr, "[hitch] %s took %.1f ms\n", name, ms);
    }
};

''' + source[at:]
    for name in (b"Open", b"Close"):
        if name == b"Open":
            line = b'            test_delay("QA_OPEN"); g_pads[port] = SDL_GameControllerOpen(device);'
        else:
            line = b'        test_delay("QA_CLOSE"); SDL_GameControllerClose(pad);'
        assert source.count(line) == 1
        indent = line[:len(line) - len(line.lstrip())]
        source = source.replace(line, indent + b'{\n' + indent +
                                b'    const PadCallTimer timer{"SDL_GameController' + name + b'"};\n    ' +
                                line + b'\n' + indent + b'}')
    start = source.index(b"bool timed_poll_event(")
    end = source.index(b"void poll()", start)
    section = source[start:end]
    assert section.count(b"ps2::hitch::on()") == 3 and section.count(b"ps2::hitch::threshold_ms() / 3") == 2
    section = section.replace(b"ps2::hitch::on()", b"(event_limit_ms() > 0)")
    section = section.replace(b"ps2::hitch::threshold_ms() / 3", b"event_limit_ms()")
    source = source[:start] + section + source[end:]
    for mode, name, call in (
        ("QA_PORT1", "reading controller port 1", "poll_port(0)"),
        ("QA_PORT2", "reading controller port 2", "poll_port(1)"),
        ("QA_NOTICE", "showing the notice", "show_notice()"),
    ):
        line = f'test_delay("{mode}"); {call};'.encode()
        assert source.count(line) == 1
        source = source.replace(line, b'{ const PadCallTimer timer{"' + name.encode() + b'"}; ' + line + b' }')
    return source


failures = []
for trial in (False, True):
    if trial:
        window.write_bytes(event_timing(injected))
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
