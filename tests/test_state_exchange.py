import unittest
from pathlib import Path

from tools import desktop
from tools.check_state_exchange import check_log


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
                                        text + f"[state] {marker}\n", text + "[mc] card file written: bad.ps2\n",
                                        text + "[mc] card use so far: 391 page reads, 0 page writes, 0 block erases\n",
                                        text.replace("PS2_GS=cpu", "PS2_GS=cpu PS2_TEST_KEYS=479:load")):
                                with self.assertRaises(RuntimeError):
                                    verify(bad)
