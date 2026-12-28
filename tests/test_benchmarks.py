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
from tools import check_motegi, check_quick_saves, check_upgrade
from tools.check_timing import checkpoint_version, laguna_recording
from check_install import preserve_preparation, verify_preparation, verify_session
from retail_clocks import Observations, V13_CYCLES, check_cycles
from routes import LAGUNA, PAL_DRIVE, PAL_TSUKUBA, cardless_motegi


class PackageEntries(unittest.TestCase):
    def test_setup_evidence_survives_repair(self):
        import ps2nr_sdk as sdk
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / ("src-" + "a"*12)
            source.mkdir()
            (source / ".tt-backend").write_text("a"*64 + "-linux")
            (source / "PIPEKNIGHT").write_text(f"{sdk.GAME}\n{sdk.REV}\n")
            path = source / "test.cpp"
            path.write_bytes(b"fixture")
            slot = root / "slot"
            slot.mkdir()
            receipt = slot / "ready.json"
            receipt.write_bytes(b"{}")
            capture = Observations()
            with patch.dict(sdk.SOUND_SOURCES, {path.name:desktop.fingerprint(path)}, clear=True):
                for stage in ("initial", "repaired"):
                    for name in ("warm.log", "motegi.log", "reload.log"):
                        log = slot / name
                        log.write_bytes(stage.encode() + b"\r\n")
                        capture.record(log.read_text(), desktop.USA, name, 1, 7)
                    preserve_preparation(slot, root / stage, capture, (path, receipt))
                    with self.assertRaises(FileExistsError):
                        preserve_preparation(slot, root / stage, capture, (path, receipt))
                    receipt.write_bytes(b'{"new": 1}')
                self.assertEqual((root / "initial/ready.json").read_bytes(), b"{}")
                self.assertEqual((root / "initial/reload.log").read_bytes(), b"initial\r\n")
                proof = json.loads((root / "repaired/evidence.json").read_text())
                self.assertEqual(proof["observations"], capture.rows[3:])
                self.assertEqual(proof["files"]["reload.log"], desktop.fingerprint(log))
                log.write_bytes(b"changed")
                with self.assertRaisesRegex(RuntimeError, "changed"):
                    preserve_preparation(slot, root / "bad", capture, (path,))
                path.write_bytes(b"legacy")
                with self.assertRaisesRegex(RuntimeError, "pinned"):
                    preserve_preparation(slot, root / "bad", capture, (path,))
                self.assertFalse((root / "bad").exists())

    def test_clock_observations(self):
        for program, first, inputs, count, total in (
                (desktop.USA, 4500, LAGUNA, 69, 75),
                (desktop.EUROPE, 5100, (*PAL_TSUKUBA, *PAL_DRIVE), 68, 76)):
            with self.subTest(program=program), tempfile.TemporaryDirectory() as tmp, \
                    patch.dict(V13_CYCLES, {}, clear=True):
                slot = Path(tmp)
                (slot / "game").mkdir()
                (slot / "game" / program).touch()
                vu = slot / "vu"
                vu.mkdir()
                for n in (1, 2):
                    (vu / f"0000000{n}-batch{desktop.LIB}").write_bytes(b"fixture")
                (slot / "ready.json").write_text(json.dumps({
                    "vu/" + p.name: desktop.fingerprint(p) for p in vu.iterdir()}))
                for name, frames, route, loaded, built in (
                        ("warm.log", first, inputs, 0, count),
                        ("motegi.log", 6900, cardless_motegi(program), count, total-count),
                        ("reload.log", 1, (), total, 0)):
                    cmd = f"ps2run {program} --disc test.iso {desktop.video_mode(program)} --frames {frames}"
                    cmd += " --game-dir tmp123 --quick-dir tmp123 --no-record"
                    text = f"[run] started with: {cmd}" + "".join(f" --press {x}" for x in route) + "\n"
                    text += "[env] PS2_ variables set: PS2_EE_LIVE=0 PS2_VU_LIVE_DRAIN=1 PS2_VU_LIVE=vu PS2_GS=cpu\n"
                    if loaded:
                        text += (f"[vu-live +0.2s] loaded {loaded} compiled vector programs "
                                  f"from {1 if built else 2} files in {vu}\n")
                    text += f"[vu-live +0.2s] compiling vector programs with clang, into {vu}\n"
                    if built:
                        text += (f"[vu-live +0.3s] {built} new vector programs compiled in 0.1 s, switched in\n"
                                 f"[pace] {frames-(6 if program==desktop.USA else 5)} new pictures in {frames} refreshes\n")
                    text += f"[ee] stopped after {frames} frames, {frames*7} cycles: frame limit reached\n"
                    (slot / name).write_text(text)
                capture = Observations()
                expected = {("warm.log", first):2, ("motegi.log", 6900):2, ("reload.log", 1):2}
                self.assertEqual(verify_preparation(slot, observations=capture), (count, total))
                self.assertEqual([(r["compiled"], r["loaded"]) for r in capture.rows],
                                 [(count, 0), (total-count, count), (0, total)])
                with self.assertRaisesRegex(RuntimeError, "Incomplete"):
                    capture.finish(program, expected)
                verify_preparation(slot, observations=capture)
                with self.assertRaises(SystemExit) as end:
                    capture.finish(program, expected)
                self.assertEqual(end.exception.code, 3)
                self.assertFalse(V13_CYCLES)
                capture.rows[-1]["loaded"] += 1
                with self.assertRaisesRegex(RuntimeError, "Inconsistent"):
                    capture.finish(program, expected)
                capture.rows[-1]["loaded"] -= 1
                warm, second, reload = [slot / name for name in ("warm.log", "motegi.log", "reload.log")]
                originals = {p: p.read_bytes() for p in (warm, second, reload)}
                try:
                    warm.write_text(warm.read_text().replace(f"{count} new", f"{count+3} new"))
                    with self.assertRaisesRegex(RuntimeError, "cold programs"):
                        verify_preparation(slot, observations=Observations())
                    second.write_text(second.read_text().replace(f"loaded {count} ", f"loaded {count+3} "))
                    with self.assertRaisesRegex(RuntimeError, "cold programs"):
                        verify_preparation(slot, observations=Observations())
                    reload.write_text(reload.read_text().replace(f"loaded {total} ", f"loaded {total+3} "))
                    self.assertEqual(verify_preparation(slot, observations=Observations()), (count+3, total+3))
                    with patch.dict(V13_CYCLES, {(program, route, frames):frames*7 for route, frames in expected}):
                        with self.assertRaises(RuntimeError):
                            verify_preparation(slot)
                    second.write_text("".join(line for line in second.read_text().splitlines(True)
                                              if "new vector programs" not in line))
                    with self.assertRaisesRegex(RuntimeError, "Both preparation routes"):
                        verify_preparation(slot, observations=Observations())
                finally:
                    for p, content in originals.items():
                        p.write_bytes(content)
                with self.assertRaisesRegex(RuntimeError, "Unverified"):
                    verify_preparation(slot)
                capture.rows[-1]["cycles"] += 1
                with self.assertRaisesRegex(RuntimeError, "Inconsistent"):
                    capture.finish(program, expected)
                with self.assertRaisesRegex(ValueError, "legacy"):
                    check_cycles(text, program, "reload.log", 1, legacy_cycles=7, observations=capture)
                V13_CYCLES[program,"reload.log",1] = 8
                with self.assertRaisesRegex(RuntimeError, "Unexpected"):
                    verify_preparation(slot, observations=Observations())
                V13_CYCLES.clear()
                for library in vu.iterdir():
                    library.write_bytes(b"changed")
                    with self.assertRaisesRegex(RuntimeError, "differs from receipt"):
                        verify_preparation(slot, observations=Observations())
                    library.write_bytes(b"fixture")
                for name in ("warm.log","motegi.log","reload.log"):
                    report = slot / name
                    good = report.read_text()
                    report.unlink()
                    with self.assertRaises(FileNotFoundError):
                        verify_preparation(slot, observations=Observations())
                    corrupt = [good.replace("--frames", "--pal --frames"),
                               good.replace("tmp123", "tmp321"),
                               good.replace("--quick-dir tmp123", "--quick-dir other"),
                               good.replace("--no-record", "--memcard other.ps2"),
                               good.replace("PS2_EE_LIVE=0", "PS2_EE_LIVE=1"),
                               good.replace("PS2_VU_LIVE_DRAIN=1", "PS2_VU_LIVE_DRAIN=1 PS2_VU_LIVE_DRAIN=0"),
                               good.replace("into ", "into wrong-"),
                               good+"[mc] card in slot 1: other.ps2\n"]
                    if name != "reload.log":
                        corrupt += [good+"[pace] 1 new pictures in 2 refreshes\n",
                                    good.replace("--press", "--other", 1) + "--press " + inputs[0] + "\n",
                                    good+"[vu-live +0.3s] 2 new vector programs compiled in 0.1 s\n",
                                    good.replace("0.1 s, switched in", "broken, switched in")]
                    else:
                        corrupt.append(good.replace("PS2_GS=cpu", "PS2_GS=gpu"))
                    if name != "warm.log":
                        loaded, = [s for s in good.splitlines() if "compiled vector programs from" in s]
                        corrupt += [good+loaded+"\n", good.replace(str(vu), "other"),
                                    good.replace(loaded+"\n", "") + loaded+"\n"]
                    for bad in corrupt:
                        report.write_text(bad)
                        with self.assertRaises(RuntimeError):
                            verify_preparation(slot, observations=Observations())
                    report.write_text(good)
                for bad in (text*2, text.replace("--frames 1","--frames 2"),
                            text.replace("--disc","--disc test.iso --disc"),
                            text.replace("--disc","--load-state newest --disc"),
                            text.replace("frame limit reached","dispatch miss")):
                    (slot / "reload.log").write_text(bad)
                    with self.assertRaises((RuntimeError, ValueError)):
                        verify_preparation(slot, observations=Observations())

    def test_installed_session(self):
        with tempfile.TemporaryDirectory(prefix="TT [archive] ") as tmp, patch.dict(V13_CYCLES, {}, clear=True):
            data = Path(tmp).resolve() / "player"
            log = data / "logs/session.log"
            log.parent.mkdir(parents=True)
            for program, card, mode, pictures, seconds in (
                    (desktop.USA, "TouristTrophy.ps2", "--ntsc", 594, "9.86"),
                    (desktop.EUROPE, "TouristTrophy-PAL.ps2", "--pal", 595, "11.86")):
                V13_CYCLES[program,"card",600] = 123456
                mount = f"[mc] card in slot 1: {data / card}\n"
                reads = "[mc] card use so far: 391 page reads, 0 page writes, 0 block erases\n"
                text = (f"[run] started with: ps2run {program} --disc test.iso {mode} --memcard {card} --frames 600 --no-record\n"
                        f"[vu-live +0.0s] loaded {76 if program == desktop.EUROPE else 75} compiled vector programs from 1 files in vu\n"
                        f"{mount}[pace] {pictures} new pictures in 600 refreshes\n"
                        "[ee] stopped after 600 frames, 123456 cycles: frame limit reached\n"
                        f"{reads}[audio] the device got {seconds} s of sound in {seconds} s; "
                        "the queue ran dry 0 times (about 0.00 s of silence in between), 0 samples dropped\n"
                        f"[audio] stretching: {seconds} s of game sound played as {seconds} s\n")
                log.write_text(text, encoding="utf-8")
                verify_session(log, program)
                with self.assertRaises(RuntimeError):
                    verify_session(log, program, legacy=True)
                lines = text.splitlines(keepends=True)
                for bad in (text + mount, text.replace(mount, mount.replace(card,"other.ps2")),
                            text.replace(mount, mount.replace(str(data),str(data.parent))),
                            text + reads.replace("0 page writes","1 page writes"),
                            text + f"[mc] card file written: {data / card}\n",
                            text + lines[0], text.replace(mode, "--ntsc --pal"),
                             text.replace(mode, mode + " --load-state newest"),
                             text.replace("--frames 600", "--frames 599"),
                             text.replace("--frames 600", "--frames 600 --frames 600"),
                             text.replace("--no-record", "--press 400:cross:12"),
                            text.replace("--memcard " + card, "--memcard other.ps2"),
                            text + lines[3].replace("600 refreshes", "599 refreshes"),
                            text + lines[4].replace("600 frames", "599 frames"),
                            text + lines[-2].replace("dry 0 times", "dry 1 times"),
                            text + lines[-1].replace(seconds, "0.01"),
                            text.replace("0.00 s of silence", "0.25 s of silence")):
                    log.write_text(bad, encoding="utf-8")
                    with self.subTest(program=program, report=bad), self.assertRaises((RuntimeError, ValueError)):
                        verify_session(log, program)

    def test_upgrade_checks_regional_paths_and_complete_cache(self):
        with tempfile.TemporaryDirectory(prefix="TT [archive] ") as tmp:
            slot = Path(tmp)
            cache = slot / "vu"
            cache.mkdir()
            library = cache / ("12345678-batch" + desktop.LIB)
            library.write_bytes(b"fixture")
            (slot / "ready.json").write_text(json.dumps({"vu/" + library.name: desktop.fingerprint(library)}))
            log = slot / "session.log"
            warm = (f"[run] started with: ps2run {desktop.USA} --disc test.iso --ntsc --frames 4500"
                + "".join(f" --press {x}" for x in LAGUNA) + "\n"
                "[vu-live +8.2s] 69 new vector programs compiled in 3.0 s, switched in\n"
                "[pace] 4494 new pictures in 4500 refreshes\n"
                "[ee] stopped after 4500 frames, 22118473697 cycles: frame limit reached\n")
            (slot / "warm.log").write_text(warm)
            for program, count, card, quick in (
                    (desktop.USA, 69, "TouristTrophy.ps2", "player"),
                    (desktop.USA, 75, "TouristTrophy.ps2", "player"),
                    (desktop.EUROPE, 76, "TouristTrophy-PAL.ps2", desktop.EUROPE)):
                if count > 69:
                    (slot / "motegi.log").touch()
                    (slot / "reload.log").touch()
                command = f"[run] started with: ps2run {program} --game-dir player --memcard {card} --quick-dir {quick}\n"
                loaded = f"[vu-live +0.0s] loaded {count} compiled vector programs from 1 files in {cache}\n"
                log.write_text(command + loaded, encoding="utf-8")
                with patch.object(check_upgrade, "verify_session") as verify:
                    check_upgrade.verify_launch(log, slot, program)
                    verify.assert_called_once_with(log, program, legacy=True)
                    with self.assertRaises(RuntimeError):
                        check_upgrade.verify_launch(log, slot, program, isolated=True)
                    for bad in (command.replace(card, "other.ps2") + loaded,
                                command.replace("--quick-dir " + quick, "--quick-dir wrong") + loaded,
                                command.replace("--game-dir player", "--game-dir wrong") + loaded,
                                command.rstrip() + " --memcard other.ps2\n" + loaded,
                                command * 2 + loaded, command + loaded * 2,
                                command + loaded.replace(str(cache), "elsewhere"),
                                command + loaded.replace(f"loaded {count}", "loaded 68")):
                        log.write_text(bad, encoding="utf-8")
                        with self.assertRaises(RuntimeError):
                            check_upgrade.verify_launch(log, slot, program)
                    log.write_text(command + loaded, encoding="utf-8")
                    library.write_bytes(b"changed")
                    with self.assertRaisesRegex(RuntimeError, "differs from receipt"):
                        check_upgrade.verify_launch(log, slot, program)
                    library.write_bytes(b"fixture")
                    with self.assertRaises(ValueError):
                        check_upgrade.verify_launch(log, slot, program, isolated=True, shared_v13=True)
                    if count == 69:
                        for bad in (warm.replace("--ntsc", "--pal"), warm.replace("4500", "4499", 1),
                                    warm + warm.splitlines()[0] + "\n", warm + warm.splitlines()[-1] + "\n"):
                            (slot / "warm.log").write_text(bad)
                            with self.assertRaises((RuntimeError, ValueError)):
                                check_upgrade.verify_launch(log, slot, program)
                        (slot / "warm.log").write_text(warm)
                        with self.assertRaisesRegex(RuntimeError, "Incomplete regional"):
                            check_upgrade.verify_launch(log, slot, program, shared_v13=True)
                        continue
                    check_upgrade.verify_launch(log, slot, program, shared_v13=True)
                    verify.assert_called_with(log, program, legacy=False)
                    isolated = f"quick-ps2nr-v13-{program}"
                    self.assertEqual(desktop.quick_directory(slot, program), slot / isolated)
                    log.write_text(command.replace(f"--quick-dir {quick}", f"--quick-dir {isolated}") + loaded,
                                   encoding="utf-8")
                    check_upgrade.verify_launch(log, slot, program, isolated=True)
                    verify.assert_called_with(log, program, legacy=False)
                    library.write_bytes(b"changed")
                    with self.assertRaisesRegex(RuntimeError, "differs from receipt"):
                        check_upgrade.verify_launch(log, slot, program, isolated=True)
                    library.write_bytes(b"fixture")
                    with self.assertRaises(RuntimeError):
                        check_upgrade.verify_launch(log, slot, program)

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


class ReplayCard(unittest.TestCase):
    def test_masked_dates_and_ecc_must_be_valid_before_comparison(self):
        page = bytearray(528)
        page[0] = 1
        page[512:515] = bytes.fromhex("70007f")
        for offset in (8, 24):
            struct.pack_into("<x5BH", page, offset, 13, 16, 19, 26, 12, 2026)
        check_motegi.check_directory_page(page, 0)
        for offset in (9, 25, 512, 513, 514):
            damaged = page.copy()
            damaged[offset] ^= 1
            with self.assertRaisesRegex(RuntimeError, "ECC"):
                check_motegi.check_directory_page(damaged, 0)
        # Matching changes to the two month fields preserve this page's parity.
        page[13] = page[29] = 13
        with self.assertRaisesRegex(RuntimeError, "timestamp"):
            check_motegi.check_directory_page(page, 0)


class MenuAudio(unittest.TestCase):
    def test_old_queue_and_priming_are_separate_from_underruns(self):
        log = ("the device got 12.86 s of sound in 14.22 s; the queue ran dry 0 times "
               "(about 0.00 s of silence in between), 0 samples dropped\n"
               "0.064 s of device callbacks priming after quick load\n"
               "discarded 0.250 s of queued audio on reset\n"
               "stretching: 12.42 s of game sound played as 12.42 s")
        check_quick_saves.check_audio(log, "rewind", 617152)
        for text, reason in ((log.replace("0.250", "0.263"), "Old audio queued"),
                             (log.replace("0.064", "0.151"), "Audio priming"),
                             (log.replace("dry 0", "dry 1"), "interruption"),
                             (log.replace("0 samples dropped", "1 samples dropped"), "interruption"),
                             (log.replace("12.42", "12.33"), "Incomplete device playback")):
            with self.assertRaisesRegex(RuntimeError, reason):
                check_quick_saves.check_audio(text, "rewind", 617152)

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
