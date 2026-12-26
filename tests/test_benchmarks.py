import json
import re
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import desktop  # make the standalone tool imports available
from tools.check_runtime import launcher_arguments
from tools import check_quick_saves
from tools.check_timing import checkpoint_version, laguna_recording


class PackageEntries(unittest.TestCase):
    def test_archive_launch_arguments(self):
        source = Path(__file__).resolve().parents[1] / "recomplauncher.json"
        with tempfile.TemporaryDirectory(prefix="TT [archive] ") as tmp:
            root = Path(tmp)
            disc, data = root / "test disc.iso", root / "player [one]"
            for platform, relative in (("linux", "AppRun"),
                                       ("darwin", "TouristTrophy.app/Contents/MacOS/TouristTrophy")):
                entry = root / relative
                profile = json.loads(source.read_bytes())
                installed = root / source.name
                installed.write_bytes(source.read_bytes())
                with patch.object(sys, "platform", platform):
                    prepare, start = launcher_arguments(entry, disc, data)
                    self.assertEqual(prepare[0], "--prepare")
                    self.assertEqual(start[0], "--direct")
                    self.assertEqual(prepare[1:], start[1:])
                    self.assertEqual(start[2], str(disc))
                    self.assertEqual(start[4], str(data))
                    profile["start"]["args"][0] = "--prepare"
                    installed.write_text(json.dumps(profile))
                    with self.assertRaises(RuntimeError):
                        launcher_arguments(entry, disc, data)


class MenuAudio(unittest.TestCase):
    def test_short_handoff_cannot_disappear_in_log_rounding(self):
        # A 3 ms wait is shorter than one device block. Duration alone cannot detect omission.
        text = ("the quick menu closes (Quick save) after 0.1 s\n"
                "[keys] the game stood still for 3 ms\n"
                "s of game sound played as 0.064 s")
        for marker in ("", "[audio] menu to quick key: -3 ms\n"):
            with patch.object(check_quick_saves, "pcm", return_value=bytes(3 * 4096)):
                with self.assertRaisesRegex(RuntimeError, "Unexpected menu pause"):
                    check_quick_saves.check_taps(None, marker + text, require_handoff=True)

    def test_only_one_continuous_pause_between_menu_and_load(self):
        frame = struct.pack("<hh", 12000, -12000)
        active = frame * 1024
        silence = bytes(len(active))
        fade = b"".join(struct.pack("<hh", *(int(v * (1 - i / 96)) for v in (12000, -12000)))
                        for i in range(1, 97)).ljust(len(active), b"\0")
        log = ("the quick menu closes (Quick load) after 0.9 s\n"
               "[audio] menu to quick key: 420.000 ms\n"
               "[keys] the game stood still for 216 ms\n"
               "s of game sound played as 0.064 s")
        heard = active + fade + silence * 71 + active * 2

        def verify(text, data):
            with patch.object(check_quick_saves, "pcm", side_effect=[active * 3, data]):
                check_quick_saves.check_taps(None, text)

        verify(log, heard)
        for text, data in (
            (log.replace("420.000", "0.000"), heard),
            (log.replace("Quick load", "Resume"), heard),
            (log, active + (fade + silence * 35 + active) * 2),
            (log, heard + silence * 8),
            (log, heard[:-len(active)]),
        ):
            with self.assertRaises(RuntimeError):
                verify(text, data)


class Laguna(unittest.TestCase):
    def test_recordings_have_identical_controls_and_complete_checkpoints(self):
        for controls in ("pressure", "wheel"):
            recordings = []
            for suffix in ("", "-intel"):
                name = f"laguna-{controls}{suffix}.inputs"
                lines = Path(__file__).with_name(name).read_text(encoding="ascii").splitlines()
                self.assertIn(f"program {desktop.PROGRAM}", lines)
                self.assertIn("start state checkpoint.state frame 4050", lines)
                self.assertEqual(lines[-1], "e 4590")
                hashes = [line for line in lines if line.startswith("h ")]
                self.assertEqual([int(line.split()[1]) for line in hashes], list(range(4065, 4591, 15)))
                self.assertTrue(all(re.fullmatch(r"h \d+ [a-f0-9]{8}", line) for line in hashes))
                recordings.append(([line for line in lines if not line.startswith("h ")], hashes))
            (original, standard), (alternate, intel) = recordings
            self.assertEqual(original, alternate)
            self.assertEqual(standard[:2], intel[:2])
            self.assertNotEqual(standard[2], intel[2])

    def test_bad_checkpoint_is_not_a_recording_variant(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "checkpoint.state"
            for version in (11, 12, 13):
                path.write_bytes(b"PS2STATE" + version.to_bytes(4, "little"))
                self.assertEqual(checkpoint_version(path), version)
                with self.assertRaises(ValueError):
                    laguna_recording(path, "pressure")
            for header in (b"", b"PS2STATE", b"BADSTATE\x0c\0\0\0", b"PS2STATE\x0e\0\0\0"):
                path.write_bytes(header)
                with self.assertRaises(ValueError):
                    checkpoint_version(path)
