"""Use disposable builds to separate SDL reconnect, delayed removal and stale scripted releases."""
import csv
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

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
