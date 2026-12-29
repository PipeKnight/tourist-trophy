"""Use the installed portable Python, extracted parser and original ZIP declaration."""
import contextlib
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def check(root, profile, disc, build):
    data = root/"player [settings]"
    slot = root/"slot"
    (slot/"game").mkdir(parents=True)
    assert profile["saves"] == ["{data}/"+name for name in
                                ("TouristTrophy.ps2","keys.ini","wheel.ini","TouristTrophy-PAL.ps2")]
    assert profile["folders"]["logs"] == [{"path":"{data}/logs"}]
    settings = profile["settings"]
    assert [s["id"] for s in settings] == [
        "display","aspect","render-scale","shader-startup","presentation","vsync","controller-layout"]
    assert all(s["in"] == "args" for s in settings)
    choices = [[c["args"] for c in s["choices"]] for s in settings]
    assert list(map(len,choices)) == [5,2,6,2,2,3,3]
    args = [s.replace("{input:game}",str(disc)).replace("{data}",str(data))
            for s in profile["start"]["args"]]
    assert args == ["--direct","--disc",str(disc),"--data-dir",str(data),"--setup-dir",f"{data}/cache/setup"]
    launches = []

    def setup(parsed):
        assert parsed.direct and not parsed.prepare and parsed.disc == disc
        assert parsed.setup_dir == data/"cache/setup" and parsed.data_dir == data
        parsed.known_disc = None
        return slot,root/"compiler"

    reason = "window closed"

    def spawn(command, *, env, cwd, **kwargs):
        assert cwd == slot/"game"
        launches.append((command,env))
        kwargs["stdout"].write(("[gpu] graphics API: Vulkan (test)\r\n[pace] 600 new pictures\r\n"
                                f"[ee] halted: {reason}\r\n[ee] stopped after 600 frames, 123 cycles: {reason}\r\n"
                                ).encode("ascii"))
        return subprocess.CompletedProcess(command,0)

    app.setup_locked = setup
    app.subprocess.run = spawn
    os.environ.update(PS2_EE_LIVE="1",PS2_PAD_PROFILE="wheel",PS2_SCALE="8",
                      PS2_WHEEL_FFB="on",GT4_TEST="stale")
    os.environ.pop("SDL_RENDER_VSYNC",None)
    count = 0
    for pal in (False,True):
        region = app.EUROPE if pal else app.USA
        elf = slot/"game"/region
        elf.touch()
        for idx in itertools.product(*(range(len(o)) for o in choices)):
            display,wide,scale,quick,sdl,vsync,pad = idx
            sys.argv = ["desktop.py",*args,*(a for o,i in zip(choices,idx) for a in o[i])]
            app.main()
            assert len(launches) == 1
            command,env = launches.pop()
            card = "TouristTrophy-PAL.ps2" if pal else "TouristTrophy.ps2"
            assert command == [slot/"build"/app.RUNNER,region,"--disc",disc,"--pal" if pal else "--ntsc",
                               "--game-dir",data,"--quick-dir",data/region if pal else data,
                               "--fullscreen" if display == 1 else "--window",
                               *(["--widescreen"] if wide else []),"--memcard",data/card]
            size = ["640x480" if scale >= 4 else None,None,"2560x1440","3840x2160","3440x1440"][display]
            assert env.get("PS2_WINDOW_SIZE") == size
            assert env.get("PS2_SCALE") == [None,"1","2","2","1","1"][scale]
            assert env.get("PS2_AUTO_SCALE") == [None,"0","0","1","0","0"][scale]
            assert env.get("PS2_NO_VU_THREAD") == ("1" if scale >= 4 else None)
            assert env.get("PS2_ONE_THREAD") == ("1" if scale == 5 else None)
            assert env.get("PS2_PREWARM_STANDARD") == ("0" if quick else None)
            assert env.get("PS2_SDL_RENDERER") == ("1" if sdl else None)
            assert env.get("PS2_PRESENT_MODE") == [None,"fifo","immediate"][vsync]
            assert env.get("SDL_RENDER_VSYNC") == [None,"1","0"][vsync]
            assert env["PS2_PAD_PROFILE"] == ["classic","racing-triggers","wheel"][pad]
            assert env["PS2_WHEEL_FFB"] == "off" and env["PS2_EE_LIVE"] == "0" and "GT4_TEST" not in env
            assert env["PS2_KEYS"] == str(data/"keys.ini") and env["PS2_VU_LIVE"] == str(slot/"vu")
            count += 1
        if build:
            pending,preference = slot/"api-retry.txt",slot/"api.txt"
            for reason in ("missing code at 0x00000000 (ra 0x005048B4)", "missing code at 0x00000000 (ra 0x00000000)",
                           "deadlock: every thread waits and no event is pending", "quit from the quick menu",
                           "Exit", "window closed"):
                pending.write_text("vulkan")
                sys.argv = ["desktop.py",*args]
                try:
                    app.main()
                except RuntimeError as err:
                    assert "stopped unexpectedly" in str(err) and ".log" in str(err)
                    failed = True
                else:
                    failed = False
                expected = build=="regional" and reason.startswith(("missing code", "deadlock"))
                assert failed==expected and len(launches)==1
                assert launches.pop()[1]["PS2_GPU_BACKEND"]=="vulkan"
                assert pending.exists()==failed and preference.exists()!=failed
                assert (pending if failed else preference).read_text()=="vulkan"
                preference.unlink(missing_ok=True)
        elf.unlink()
    assert count == 4320 and not list(root.rglob("*.ps2"))


if __name__ == "__main__":
    if not __debug__ or not sys.flags.isolated:
        raise SystemExit("Require isolated Python with assertions")
    support, declaration, image = [Path(arg).resolve(strict=True) for arg in sys.argv[1:4]]
    build = sys.argv[4] if len(sys.argv)==5 else None
    assert len(sys.argv) in (4,5) and build in (None,"released","regional")
    sys.path.insert(0,str(support/"tools"))
    import desktop as app
    assert Path(app.__file__).parent == support/"tools"
    with tempfile.TemporaryDirectory() as name, open(os.devnull,"w") as quiet:
        with contextlib.redirect_stdout(quiet):
            check(Path(name).resolve(),json.loads(declaration.read_bytes()),image,build)
    if build:
        print(build,"6 ordinary closes accepted; 6 fatal stops",
              "rejected, retry preserved" if build=="regional" else "incorrectly accepted, retry promoted")
    print("Portable Python: 4320 settings combinations passed with setup and guest stubbed.")
