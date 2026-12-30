"""Audit archived CPU captures of the two regional retail F5 fixtures of 0.1.1 and 1.0.0 without replaying or rewriting them."""
import argparse
from hashlib import sha256
from pathlib import Path
import re

from field_audio import chip as pcm
from check_timing import checkpoint_version
from desktop import EUROPE, USA, fingerprint, video_mode
from retail_clocks import RELEASED


# The v0.1.1 and corrected runners have identical uninterrupted boot PCM
# and CPU pictures on these cards. The final EE cycle counts differ.
BOOT = {
    USA: (320, 800, "TouristTrophy.ps2",
          "0ff2764575bcbbf10469023b89c996ac871cc7c4f1acdbfd4bce1e240dd2116d",
          "6338a7ed6ad835c43aae91d6c8702b74e7f886b747326a708bb6c6dee1ffad2a"),
    EUROPE: (237, 960, "TouristTrophy-PAL.ps2",
             "bbae1581db7b417d60fe2167000ad5ca99775c37e669132cc123dead804dc2d4",
             "c5d89a1cf1695c14783f0e1c572bdec83d723ddc0813716698f384f14e5a4790"),
}
CARDS = {
    USA: "6de2574e3b8537094dd466e9aa069b4deeed9fd219fb1b8e48f05f2ff10352cc",
    EUROPE: "0af2a8035641e027ab3fedbec5c7cb68e0f83a2792d5f8f2d1711f8bd6d5aaec",
}


def check_log(text, program, action, card, state, *, old_save, old_runner):
    start, _, name, _, _ = BOOT[program]
    pal = program == EUROPE
    reads = {"startup": 131 if pal else 0, "live": 522 if pal else 391, "rollback": 391}[action]
    refreshes = {"startup": 600-start, "live": 480+600-start, "rollback": 600}[action]
    pictures = refreshes if action == "startup" else refreshes - (5 if pal else 6)
    release = "0.1" if (old_runner if action == "rollback" else old_save) else "1.0"
    cycles = RELEASED[release][program, "card", 600]
    marker = {"startup": f"loaded frame {start}", "live": f"quick load {state} (frame {start})",
              "rollback": "quick load failed: state section mismatch at iop"}[action]

    def lines(prefix):
        return [s[len(prefix):] for s in text.splitlines() if s.startswith(prefix)]

    commands = lines("[run] started with: ")
    args = commands[0].split() if len(commands) == 1 else []
    env = lines("[env] PS2_ variables set: ")
    flags = env[0].split() if len(env) == 1 else []
    mode = ["--load-state", "newest"] if action == "startup" else ["--window"]
    expected = [video_mode(program), "--game-dir", "player", "--quick-dir", program if pal else "player",
                "--no-record", "--memcard", name, "--frames", "600", "--frame-every", "60",
                "--frames-dir", ".", "--misses", "misses.txt", *mode]
    keys = [] if action == "startup" else ["PS2_TEST_KEYS=480:load"]
    if (len(args) < 4 or args[1:3] != [program, "--disc"] or args[4:] != expected or args[3].startswith("--") or
            [v for v in flags if v.startswith("PS2_TEST_KEYS=")] != keys or
            [v for v in flags if v.startswith("PS2_GS=")] != ["PS2_GS=cpu"] or
            [v for v in flags if v.startswith("PS2_EE_LIVE=")] != ["PS2_EE_LIVE=0"] or
            "PS2_PAD_SCRIPT=" in text or "could not be undone" in text):
        raise RuntimeError(f"Unexpected {program} {action} launch")
    usage = [f"{reads} page reads, 0 page writes, 0 block erases"] if reads else []
    if (lines("[mc] card in slot ") != [f"1: {card}"] or lines("[mc] card use so far: ") != usage or
            "[mc] card file written:" in text):
        raise RuntimeError(f"Unexpected {program} {action} card activity")
    if (lines("[state] ") != [marker] or
            lines("[ee] stopped after ") != [f"600 frames, {cycles} cycles: frame limit reached"] or
            text.count("new pictures in") != 1 or
            re.findall(r"^\[pace\] (\d+ new pictures in \d+ refreshes)\b", text, re.M) !=
            [f"{pictures} new pictures in {refreshes} refreshes"]):
        raise RuntimeError(f"Unexpected {program} {action} restore or progress")
    return cycles


def check(reference, original, folder, action, program, *, old_save, old_runner):
    start, step, name, audio_sha, images_sha = BOOT[program]
    player = folder / "player"
    quick = player / program if program == EUROPE else player
    state = quick / "states" / original.name
    card = player / name
    if (checkpoint_version(original) != 12 or not original.name.endswith(f"_f{start:06d}.state") or
            set(state.parent.glob("quick_*.state")) != {state} or (folder / "misses.txt").exists()):
        raise RuntimeError(f"Unexpected state or missing EE code: {folder}")
    expected = bytearray(original.read_bytes())
    if action == "rollback":
        # A retail snapshot contains variable-length data before the IOP.
        at = expected.rindex(b"iop" + bytes(5))
        expected[at] ^= 1
    if state.read_bytes() != expected:
        raise RuntimeError(f"Different state or unexpected damage: {state}")
    inputs = Path(str(original) + ".inputs")
    if (not inputs.stat().st_size or fingerprint(inputs) != fingerprint(Path(str(state) + ".inputs")) or
            any(fingerprint(p) != CARDS[program] for p in (card, reference / "qa.ps2", Path(str(original) + ".ps2"),
                                                           Path(str(state) + ".ps2")))):
        raise RuntimeError(f"Changed card or input file: {folder}")
    text = (folder / "boot.log").read_text(encoding="utf-8", errors="replace")
    cycles = check_log(text, program, action, card, state, old_save=old_save, old_runner=old_runner)
    whole = pcm(reference)
    tail = whole[-(600-start)*step*4:]
    audio = {"startup": tail, "live": whole[:-120*step*4]+tail, "rollback": whole}[action]
    if sha256(whole).hexdigest() != audio_sha or pcm(folder) != audio:
        raise RuntimeError(f"Unexpected reference or restored guest audio: {folder}")
    frames = {f"frame_{n:05d}.ppm": fingerprint(reference / f"frame_{n:05d}.ppm") for n in range(60, 601, 60)}
    manifest = "".join(f"{digest}  {file}\n" for file, digest in frames.items())
    if sha256(manifest.encode("ascii")).hexdigest() != images_sha:
        raise RuntimeError(f"Unexpected CPU reference: {reference}")
    shots = {file: digest for file, digest in frames.items() if action != "startup" or int(file[6:11]) > start}
    if {p.name: fingerprint(p) for p in folder.glob("frame_*.ppm")} != shots:
        raise RuntimeError(f"Unexpected restored pictures: {folder}")
    print(f"{program} {action}: {cycles} cycles, {len(shots)} pictures and {len(audio)//4} stereo frames matched")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", choices=BOOT)
    parser.add_argument("reference", type=Path, help="uninterrupted 600-frame CPU boot with qa.ps2")
    parser.add_argument("original", type=Path, help="undamaged .state alongside its .inputs and .ps2")
    parser.add_argument("action", choices=("startup", "live", "rollback"))
    parser.add_argument("folder", type=Path, help="original capture directory containing player and boot.log")
    parser.add_argument("--old-save", action="store_true", help="the save comes from v0.1.1")
    parser.add_argument("--old-runner", action="store_true", help="v0.1.1 performed the restore")
    args = parser.parse_args()
    check(args.reference, args.original, args.folder.resolve(strict=True), args.action, args.program,
          old_save=args.old_save, old_runner=args.old_runner)
