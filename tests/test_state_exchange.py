from hashlib import sha256
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import wave

from tools import desktop
from tools.check_state_exchange import BOOT, CARDS, check, check_log


class StateExchange(unittest.TestCase):
    def test_save_generation_wins_unless_the_load_is_rolled_back(self):
        for program, name, frame, old, new, reads, mode in (
                (desktop.USA, "TouristTrophy.ps2", 320, 2949134438, 2949134780, (0, 391, 391), "--ntsc"),
                (desktop.EUROPE, "TouristTrophy-PAL.ps2", 237, 3538960588, 3538960546, (131, 522, 391), "--pal")):
            pal = program == desktop.EUROPE
            quick = program if pal else "player"
            card = Path("player") / name
            state = Path(quick) / "states" / "quick.state"
            for action, count, marker, refreshes in (
                    ("startup", reads[0], f"loaded frame {frame}", 600-frame),
                    ("live", reads[1], f"quick load {state} (frame {frame})", 1080-frame),
                    ("rollback", reads[2], "quick load failed: state section mismatch at iop", 600)):
                startup = action == "startup"
                command = "--load-state newest" if startup else "--window"
                keys = "" if startup else " PS2_TEST_KEYS=480:load"
                pictures = refreshes if startup else refreshes - (5 if pal else 6)
                usage = f"[mc] card use so far: {count} page reads, 0 page writes, 0 block erases\n" if count else ""
                for old_save in (True, False):
                    for old_runner in (True, False):
                        with self.subTest(program=program, action=action, save=old_save, runner=old_runner):
                            source, running = (old if old_save else new), (old if old_runner else new)
                            cycles = running if action == "rollback" else source
                            text = (f"[run] started with: ps2run {program} --disc test.iso {mode} --game-dir player "
                                    f"--quick-dir {quick} --no-record --memcard {name} --frames 600 --frame-every 60 "
                                    f"--frames-dir . --misses misses.txt {command}\n"
                                    f"[env] PS2_ variables set: PS2_EE_LIVE=0 PS2_GS=cpu{keys}\n"
                                    f"[mc] card in slot 1: {card}\n[state] {marker}\n"
                                    f"[pace] {pictures} new pictures in {refreshes} refreshes\n"
                                    f"[ee] stopped after 600 frames, {cycles} cycles: frame limit reached\n{usage}")

                            def verify(log):
                                return check_log(log, program, action, card, state,
                                                 old_save=old_save, old_runner=old_runner)

                            self.assertEqual(verify(text), cycles)
                            for bad in (text.replace(str(cycles), str(new if cycles == old else old)),
                                        text.replace("new pictures", "no pictures"),
                                        text.replace(command, "--replay test.inputs"),
                                        text.replace(str(card), "other.ps2"),
                                        text + f"[mc] card in slot 2: {card}\n",
                                        text + f"[state] {marker}\n", text + "[mc] card file written: bad.ps2\n",
                                        text + "[mc] card use so far: 391 page reads, 0 page writes, 0 block erases\n",
                                        text.replace("PS2_GS=cpu", "PS2_GS=cpu PS2_TEST_KEYS=479:load")):
                                with self.assertRaises(RuntimeError):
                                    verify(bad)

    def test_rollback_rejects_substituted_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            reference, folder = root / "boot", root / "restore"
            reference.mkdir()
            states = folder / "player/states"
            states.mkdir(parents=True)
            original = root / "quick_test_f000320.state"
            original.write_bytes(b"PS2STATE\x0c\0\0\0exampleiop" + bytes(5))
            state = states / original.name
            state.write_bytes(original.read_bytes()[:-8] + b"hop" + bytes(5))
            inputs = state.with_suffix(".state.inputs")
            for path in (inputs, original.with_suffix(".state.inputs")):
                path.write_bytes(b"buttons")
            card = folder / "player/TouristTrophy.ps2"
            cards = [card, reference / "qa.ps2", state.with_suffix(".state.ps2"), original.with_suffix(".state.ps2")]
            for path in cards:
                path.write_bytes(b"card")
            samples = b"\x00\x01\x02\x03" * 24
            for directory in (reference, folder):
                with wave.open(str(directory / "chip.wav"), "wb") as stream:
                    stream.setparams((2, 2, 48000, 0, "NONE", "NONE"))
                    stream.writeframes(samples)
            manifest = b""
            for frame in range(60, 601, 60):
                filename = f"frame_{frame:05d}.ppm"
                image = b"P6\n1 1\n255\n" + bytes([frame // 60, 0, 0])
                for directory in (reference, folder):
                    (directory / filename).write_bytes(image)
                manifest += f"{sha256(image).hexdigest()}  {filename}\n".encode()
            (folder / "boot.log").write_text(
                "[run] started with: ps2run SCUS_975.02 --disc test.iso --ntsc --game-dir player "
                "--quick-dir player --no-record --memcard TouristTrophy.ps2 --frames 600 --frame-every 60 "
                "--frames-dir . --misses misses.txt --window\n"
                "[env] PS2_ variables set: PS2_EE_LIVE=0 PS2_GS=cpu PS2_TEST_KEYS=480:load\n"
                f"[mc] card in slot 1: {card}\n[mc] card use so far: 391 page reads, 0 page writes, 0 block erases\n"
                "[state] quick load failed: state section mismatch at iop\n"
                "[pace] 594 new pictures in 600 refreshes\n"
                "[ee] stopped after 600 frames, 2949134780 cycles: frame limit reached\n", encoding="utf-8")

            def audit():
                check(reference, original, folder, "rollback", desktop.USA, old_save=True, old_runner=False)

            fixture = (320, 800, card.name, sha256(samples).hexdigest(), sha256(manifest).hexdigest())
            with patch.dict(BOOT, {desktop.USA: fixture}), patch.dict(CARDS, {desktop.USA: sha256(b"card").hexdigest()}):
                audit()
                for path in (state, inputs, *cards, folder / "chip.wav", reference / "chip.wav",
                             folder / filename, reference / filename):
                    with self.subTest(path=path):
                        data = path.read_bytes()
                        path.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
                        with self.assertRaises(RuntimeError):
                            audit()
                        path.write_bytes(data)
                audio = folder / "chip.wav"
                data = audio.read_bytes()
                # Claim one extra stereo frame without changing any PCM bytes.
                audio.write_bytes(data[:40] + (len(samples) + 4).to_bytes(4, "little") + data[44:])
                with self.assertRaisesRegex(RuntimeError, "Truncated audio"):
                    audit()
                audio.write_bytes(data)
                for path in cards:
                    path.write_bytes(b"same different card")
                with self.assertRaisesRegex(RuntimeError, "Changed card"):
                    audit()
