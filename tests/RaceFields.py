"""Use the v13 race and movie checks on the two-sprite program with synthetic chip noise.

Usage: RaceFields.py SOURCE, as for FieldAudio.py."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys

import FieldAudio
from field_audio import chip, field_offsets, movie_positions, race_reference, verify_race


def check(mode, reader, writer):
    pal = mode == "--pal"
    first, last, step = (4290, 5090, 50) if pal else (4050, 4590, 60)
    capture = 50 if pal else 30
    expected = [f"frame_{n:05d}.ppm" for n in range((first//capture+1)*capture, last+1, capture)]
    assert len(expected)==(16 if pal else 18)
    home = reader.parent
    stage = home / mode[2:]
    control = stage / "continuous"
    state = control / "checkpoint.state"

    def run(folder, *, window, save=False):
        folder.mkdir(parents=True)
        cmd = [writer if save else reader, home/"test.elf", mode, "--no-record",
               "--frames", str(last), "--game-dir", folder, "--quick-dir", folder]
        env = dict(os.environ, **FieldAudio.settings, PS2_NO_BEEP="1", PS2_DUMP_AUDIO="chip.wav")
        if window:
            cmd.append("--window")
            env.update(PS2_AUDIO_PUSHLOG="pushes.txt")
        if save:
            cmd.extend(["--save-state", f"{first}:checkpoint.state"])
        else:
            cmd.extend(["--load-state", state])
        if save or not window:
            cmd.extend(["--frame-every", str(capture), "--frames-dir", "."])
        result = subprocess.run(cmd, cwd=folder, env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, errors="replace", timeout=900)
        log = result.stdout
        (folder/"boot.log").write_text(log)
        print(mode,folder.name,result.returncode,[line for line in log.splitlines()
              if line.startswith(("[ee] stopped", "[state]", "[peek]"))])
        assert not result.returncode and "[peek] 00101000: 00005AA5" in log, log[-2400:]

    run(control, window=True, save=True)
    digest = sha256(state.read_bytes()).hexdigest()
    ref = race_reference(control, first, last, pal)
    assert (len(ref[1])//4,sha256(ref[1]).hexdigest()) == (
        (768000,"890c90190ca53c851550278b47d887414e3d872e6b770d3b845b43a4932a160d") if pal else
        (432416,"cf99e5e9436a8e207da7ce3e21ed3ade9ae70f641c157a3f5ead3c73ca881702"))
    cycles = 5898242*last if pal else 4920116*last+2*(last//5)
    assert ref[0] == cycles and len(ref[2]) == last-first
    print(mode, "continuous tail", len(ref[1])//4, sha256(ref[1]).hexdigest())
    samples = chip(control)
    events = (control/"pushes.txt").read_text().splitlines()
    offsets = field_offsets(events, samples, first=0, last=last)
    end = 46*step
    cut = next(i+1 for i, line in enumerate(events) if line.split()[1::2] == ["100000",str(end)])
    anchors = movie_positions(events[:cut],samples[:offsets[end]],pal=pal)
    assert len(anchors)==36 and all(offsets[n]==at for n,at in anchors.items())
    old_errors = sum(offsets[end] - (end-n)*(48000//step)*4 != at for n,at in anchors.items())
    assert old_errors == (0 if pal else 36)
    print(mode, "36 measured field landmarks; fixed-rate errors",old_errors)
    for window in (False, True):
        folder = stage / ("threaded" if window else "headless")
        run(folder, window=window)
        assert verify_race(folder, ref, first, last, window=window) == sha256(ref[1]).hexdigest()
        if not window:
            actual = sorted(p.name for p in folder.glob("frame_*.ppm"))
            assert actual == expected, actual
            for name in expected:
                assert (folder/name).read_bytes() == (control/name).read_bytes()
        assert digest == sha256(state.read_bytes()).hexdigest()
        print(mode, folder.name, "full tail and state exact")
    print(mode, "all field lengths and",len(expected),"images matched",expected[0],expected[-1])


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    reader, _, late = FieldAudio.build(Path(sys.argv[1]))
    failures = []
    for mode in ("--ntsc", "--pal"):
        try:
            check(mode, reader, late)
        except Exception as error:
            failures.append(error)
    if failures:
        raise ExceptionGroup("Race and movie fields failed", failures)
