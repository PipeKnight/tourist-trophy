import json
import re
import struct
import sys
import tempfile
import unittest
import wave
import zipfile
from pathlib import Path
from unittest.mock import patch

from tools import desktop  # make the standalone tool imports available
from tools.check_install import check_concurrent_logs, check_setup_logs, easy_setup, verify_session
from tools.check_runtime import launcher_arguments
from tools.probe import PROGRAMS
from tools import check_motegi, check_movie, check_quick_saves, check_upgrade
from tools.check_timing import checkpoint_version, laguna_recording
from tools.routes import audio_gaps, diagnostic_frames, presentation, timing, verify_route_card, verify_save
from check_install import preserve_preparation, verify_preparation
from retail_clocks import Observations, V13_CYCLES, check_cycles
from routes import LAGUNA, PAL_DRIVE, PAL_TSUKUBA, cardless_motegi


class PackageEntries(unittest.TestCase):
    def test_mounted_card_matches_player_and_region(self):
        with tempfile.TemporaryDirectory(prefix="TT [archive] ") as tmp:
            data = Path(tmp).resolve() / "player"
            log = data / "logs/session.log"
            log.parent.mkdir(parents=True)
            for program, card, mode, cycles, pictures, seconds in (
                    (desktop.USA, "TouristTrophy.ps2", "--ntsc", 2949134438, 594, "9.86"),
                    (desktop.EUROPE, "TouristTrophy-PAL.ps2", "--pal", 3538960588, 595, "11.86")):
                mounted = f"[mc] card in slot 1: {data / card}\n"
                reads = "[mc] card use so far: 391 page reads, 0 page writes, 0 block erases\n"
                text = (f"[run] started with: ps2run {program} --disc test.iso {mode} --memcard {card} --frames 600 --no-record\n"
                        f"[vu-live +0.0s] loaded {76 if program == desktop.EUROPE else 75} compiled vector programs from 1 files in vu\n"
                        f"{mounted}[pace] {pictures} new pictures in 600 refreshes\n"
                        f"[ee] stopped after 600 frames, {cycles} cycles: frame limit reached\n"
                        f"{reads}[audio] the device got {seconds} s of sound in {seconds} s; "
                        "the queue ran dry 0 times (about 0.00 s of silence in between), 0 samples dropped\n"
                        f"[audio] stretching: {seconds} s of game sound played as {seconds} s\n")
                log.write_text(text, encoding="utf-8")
                verify_session(log, program, release="0.1")
                other = "TouristTrophy.ps2" if program == desktop.EUROPE else "TouristTrophy-PAL.ps2"
                for bad in ("", mounted*2, mounted.replace(card, other),
                            mounted.replace(str(data), str(data.parent / "other")),
                            mounted.replace(".ps2", ".fresh.ps2"), mounted.rstrip()+" (new, unformatted)\n"):
                    log.write_text(text.replace(mounted, bad), encoding="utf-8")
                    with self.subTest(program=program, mount=bad), self.assertRaisesRegex(RuntimeError, "mounted card"):
                        verify_session(log, program, release="0.1")
                for usage in ("", reads*2, reads.replace("391", "0"),
                              reads+reads.replace("0 page writes", "1 page writes"),
                              reads.replace("0 block erases", "1 block erases")+reads):
                    log.write_text(text.replace(reads, usage), encoding="utf-8")
                    with self.subTest(program=program, usage=usage), self.assertRaisesRegex(RuntimeError, "read-only"):
                        verify_session(log, program, release="0.1")

    def test_windows_install_commands(self):
        source = Path(__file__).resolve().parents[1] / "recomplauncher.json"
        exe = "TouristTrophy-Windows-x64.exe"
        with tempfile.TemporaryDirectory(prefix="TT [archive] ") as tmp:
            root = Path(tmp)
            portable = root / exe
            portable.write_bytes(b"fixture")
            stage = root / "install [one]"
            disc, data = root / "test {data} disc.iso", stage / "player"
            archive = root / "Easy Setup.zip"

            def unpack(profile, payload=b"fixture", extra=False):
                with zipfile.ZipFile(archive, "w") as z:
                    z.writestr(exe, payload)
                    z.writestr(source.name, json.dumps(profile))
                    if extra:
                        z.writestr("unexpected", b"")
                return easy_setup(archive, portable, stage, disc, data)

            original = json.loads(source.read_bytes())
            for action, mode in (("prepare", "--prepare"), ("start", "--direct")):
                for key, wrong in (("program", exe), ("program", [exe, exe]), ("program", []),
                                   ("args", [mode]), ("args", original[action]["args"] + ["--no-card"]),
                                   ("args", [*original[action]["args"][:-1], "{data}/wrong"]),
                                   ("args", ["--direct" if mode == "--prepare" else "--prepare",
                                             *original[action]["args"][1:]])):
                    broken = json.loads(source.read_bytes())
                    broken[action][key] = wrong
                    with self.subTest(action=action, key=key, wrong=wrong), self.assertRaises(RuntimeError):
                        unpack(broken)
            with self.assertRaisesRegex(RuntimeError, "direct play"):
                unpack({**original, "start": {**original["start"], "opens": "launcher"}})
            with self.assertRaisesRegex(RuntimeError, "ZIP contents"):
                unpack(original, extra=True)
            self.assertFalse(stage.exists())
            with self.assertRaisesRegex(RuntimeError, "differs"):
                unpack(original, b"wrong")
            installed, actions = unpack(original)
            self.assertEqual(installed.read_bytes(), portable.read_bytes())
            self.assertEqual(actions, {
                flag: [flag, "--disc", str(disc), "--data-dir", str(data), "--setup-dir", f"{data}/cache/setup"]
                for flag in ("--prepare", "--direct")})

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
            if True:
                for stage in ("initial", "repaired"):
                    for name in ("warm.log", "motegi.log", "programs.log", "reload.log"):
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
                self.assertEqual(proof["observations"], capture.rows[4:])
                self.assertEqual(proof["files"]["reload.log"], desktop.fingerprint(log))
                log.write_bytes(b"changed")
                with self.assertRaisesRegex(RuntimeError, "changed"):
                    preserve_preparation(slot, root / "bad", capture, (path,))
                (source / "PIPEKNIGHT").write_text(f"{sdk.GAME}\n{chr(48)*40}\n")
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
                for n in (1, 2, 3):
                    (vu / f"0000000{n}-batch{desktop.LIB}").write_bytes(b"fixture")
                (slot / "ready.json").write_text(json.dumps({
                    "vu/" + p.name: desktop.fingerprint(p) for p in vu.iterdir()}))
                for name, frames, route, loaded, built, files in (
                        ("warm.log", first, inputs, 0, count, 0),
                        ("motegi.log", 6900, cardless_motegi(program), count, total-count, 1),
                        ("programs.log", 1, (), total, PROGRAMS-total, 2),
                        ("reload.log", 1, (), PROGRAMS, 0, 3)):
                    cmd = f"ps2run {program} --disc test.iso {desktop.video_mode(program)} --frames {frames}"
                    cmd += " --game-dir tmp123 --quick-dir tmp123 --no-record"
                    text = f"[run] started with: {cmd}" + "".join(f" --press {x}" for x in route) + "\n"
                    text += "[env] PS2_ variables set: PS2_EE_LIVE=0 PS2_VU_LIVE_DRAIN=1 PS2_VU_LIVE=vu PS2_GS=cpu\n"
                    if loaded:
                        text += (f"[vu-live +0.2s] loaded {loaded} compiled vector programs "
                                  f"from {files} files in {vu}\n")
                    text += f"[vu-live +0.2s] compiling vector programs with clang, into {vu}\n"
                    if built:
                        text += (f"[vu-live +0.3s] {built} new vector programs compiled in 0.1 s, switched in\n"
                                 f"[pace] {frames-(6 if program==desktop.USA else 5)} new pictures in {frames} refreshes\n")
                    text += f"[ee] stopped after {frames} frames, {frames*7} cycles: frame limit reached\n"
                    (slot / name).write_text(text)
                capture = Observations()
                expected = {("warm.log", first):2, ("motegi.log", 6900):2, ("programs.log", 1):2, ("reload.log", 1):2}
                self.assertEqual(verify_preparation(slot, observations=capture), (count, total, PROGRAMS))
                self.assertEqual([(r["compiled"], r["loaded"]) for r in capture.rows],
                                 [(count, 0), (total-count, count), (PROGRAMS-total, total), (0, PROGRAMS)])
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
                warm, second, later, reload = [slot / name for name in ("warm.log", "motegi.log", "programs.log", "reload.log")]
                originals = {p: p.read_bytes() for p in (warm, second, later, reload)}
                try:
                    warm.write_text(warm.read_text().replace(f"{count} new", f"{count+3} new"))
                    with self.assertRaisesRegex(RuntimeError, "cold programs"):
                        verify_preparation(slot, observations=Observations())
                    second.write_text(second.read_text().replace(f"loaded {count} ", f"loaded {count+3} "))
                    with self.assertRaisesRegex(RuntimeError, "cold programs"):
                        verify_preparation(slot, observations=Observations())
                    later.write_text(later.read_text().replace(f"loaded {total} ", f"loaded {total+3} "))
                    with self.assertRaisesRegex(RuntimeError, "cold programs"):
                        verify_preparation(slot, observations=Observations())
                    reload.write_text(reload.read_text().replace(f"loaded {PROGRAMS} ", f"loaded {PROGRAMS+3} "))
                    self.assertEqual(verify_preparation(slot, observations=Observations()), (count+3, total+3, PROGRAMS+3))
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
                with self.assertRaisesRegex(ValueError, "released"):
                    check_cycles(text, program, "reload.log", 1, release="0.1", observations=capture)
                V13_CYCLES[program,"reload.log",1] = 8
                with self.assertRaisesRegex(RuntimeError, "Unexpected"):
                    verify_preparation(slot, observations=Observations())
                V13_CYCLES.clear()
                for library in vu.iterdir():
                    library.write_bytes(b"changed")
                    with self.assertRaisesRegex(RuntimeError, "differs from receipt"):
                        verify_preparation(slot, observations=Observations())
                    library.write_bytes(b"fixture")
                for name in ("warm.log", "motegi.log", "programs.log", "reload.log"):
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
                    if name == "programs.log":
                        corrupt.append(good+"[vu-live +0.3s] 2 new vector programs compiled in 0.1 s\n")
                    elif name != "reload.log":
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
                    verify_session(log, program, release="0.1")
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
            boot = ("[run] started with: ps2run --game-dir tmp1 --quick-dir tmp1 --no-record\n"
                    "[env] PS2_ variables set: PS2_EE_LIVE=0 PS2_VU_LIVE_DRAIN=1\n"
                    f"[vu-live +0.0s] compiling vector programs with clang++, into {cache}\n")
            reload = boot.replace("PS2_EE_LIVE=0", "PS2_EE_LIVE=0 PS2_GS=cpu")
            check_setup_logs(boot, boot, reload)
            for other in (boot.replace("tmp1", "tmp2"), boot.replace("quick-dir tmp1", "quick-dir tmp2"),
                          boot.replace(str(cache), str(slot / "other" / "vu")), boot * 2,
                          boot.replace("PS2_EE_LIVE=0", "PS2_EE_LIVE=1"),
                          boot.replace("PS2_VU_LIVE_DRAIN=1", ""), boot.replace("--no-record", "")):
                with self.subTest(other=other), self.assertRaises(RuntimeError):
                    check_setup_logs(boot, other, reload)
            with self.assertRaisesRegex(RuntimeError, "CPU reload"):
                check_setup_logs(boot, boot, boot)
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
                    (desktop.EUROPE, 76, "TouristTrophy-PAL.ps2", desktop.EUROPE),
                    (desktop.USA, PROGRAMS, "TouristTrophy.ps2", "player"),
                    (desktop.EUROPE, PROGRAMS, "TouristTrophy-PAL.ps2", desktop.EUROPE)):
                release = "0.1" if count == 69 else "1.0"
                if count == PROGRAMS:
                    owner = f"Verified reuse of {count} compiled vector programs\n"
                    wait = "progress 0.00 Another Tourist Trophy setup is still running; waiting for it\n"
                    reuse = "Reusing verified EE build and warmed VU cache\n"
                    check_concurrent_logs([owner, wait + reuse], program)
                    check_concurrent_logs([wait + reuse, owner], program)
                    for pair in ([owner, owner], [owner, reuse], [owner, reuse + wait],
                                 [owner, wait + reuse * 2], [owner, wait + owner + reuse],
                                 [owner.replace(str(count), "75"), wait + reuse]):
                        with self.subTest(logs=pair), self.assertRaises(RuntimeError):
                            check_concurrent_logs(pair, program)
                    (slot / "programs.log").touch()
                if count > 69:
                    for name in ("motegi.log", "reload.log"):
                        (slot / name).touch()
                command = (f"[run] started with: ps2run {program} --game-dir player "
                           f"--memcard {card} --quick-dir {quick}\n")
                loaded = f"[vu-live +0.0s] loaded {count} compiled vector programs from 1 files in {cache}\n"
                log.write_text(command + loaded, encoding="utf-8")
                with patch.object(check_upgrade, "verify_session") as verify:
                    check_upgrade.verify_launch(log, slot, program, release=release, isolated=False)
                    verify.assert_called_once_with(log, program, release=release)
                    with self.assertRaises((RuntimeError, ValueError)):
                        check_upgrade.verify_launch(log, slot, program)  # the own folders of a build with ps2nr
                    if count == 69:
                        for broken in (warm.replace("3.0 s", "error"), warm.replace("switched in", "failed"),
                                       warm.replace("4500 frames", "4400 frames"), warm.replace("69 new", "68 new"),
                                       warm.replace("4494 new", "4493 new"), warm.replace("--press", "--other", 1)):
                            (slot / "warm.log").write_text(broken)
                            with self.assertRaises((RuntimeError, ValueError)):
                                check_upgrade.verify_launch(log, slot, program, release=release, isolated=False)
                        (slot / "warm.log").write_text(warm)
                    else:
                        for name in ("reload.log", "motegi.log"):
                            (slot / name).unlink()
                            with self.assertRaisesRegex(RuntimeError, "Incomplete regional"):
                                check_upgrade.verify_launch(log, slot, program, release=release, isolated=False)
                            (slot / name).touch()
                    for bad in (command.replace(card, "other.ps2") + loaded,
                                command.replace("--quick-dir " + quick, "--quick-dir wrong") + loaded,
                                command.replace("--game-dir player", "--game-dir tmp1") + loaded,
                                command + command + loaded,
                                command.rstrip() + " --memcard other.ps2\n" + loaded,
                                command * 2 + loaded, command + loaded * 2,
                                command + loaded.replace(str(cache), "elsewhere"),
                                command + loaded.replace(f"loaded {count}", "loaded 68")):
                        log.write_text(bad, encoding="utf-8")
                        with self.assertRaises(RuntimeError):
                            check_upgrade.verify_launch(log, slot, program, release=release, isolated=False)
                    log.write_text(command + loaded, encoding="utf-8")
                    library.write_bytes(b"changed")
                    with self.assertRaisesRegex(RuntimeError, "differs from receipt"):
                        check_upgrade.verify_launch(log, slot, program, release=release, isolated=False)
                    library.write_bytes(b"fixture")
                    with self.assertRaises(ValueError):
                        check_upgrade.verify_launch(log, slot, program, release=release, isolated=True)
                    if count == 69:
                        for bad in (warm.replace("--ntsc", "--pal"), warm.replace("4500", "4499", 1),
                                    warm + warm.splitlines()[0] + "\n", warm + warm.splitlines()[-1] + "\n"):
                            (slot / "warm.log").write_text(bad)
                            with self.assertRaises((RuntimeError, ValueError)):
                                check_upgrade.verify_launch(log, slot, program, release=release, isolated=False)
                        (slot / "warm.log").write_text(warm)
                        with self.assertRaisesRegex(RuntimeError, "Incomplete regional"):
                            check_upgrade.verify_launch(log, slot, program, isolated=False)
                        continue
                    check_upgrade.verify_launch(log, slot, program, isolated=False)
                    verify.assert_called_with(log, program, release=None)
                    isolated = f"quick-ps2nr-v13-{program}"
                    self.assertEqual(desktop.quick_directory(slot, program), slot / isolated)
                    log.write_text(command.replace(f"--quick-dir {quick}", f"--quick-dir {isolated}") + loaded,
                                   encoding="utf-8")
                    check_upgrade.verify_launch(log, slot, program, isolated=True)
                    verify.assert_called_with(log, program, release=None)
                    library.write_bytes(b"changed")
                    with self.assertRaisesRegex(RuntimeError, "differs from receipt"):
                        check_upgrade.verify_launch(log, slot, program, isolated=True)
                    library.write_bytes(b"fixture")
                    with self.assertRaises(RuntimeError):
                        check_upgrade.verify_launch(log, slot, program, release=release, isolated=False)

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
    def test_route_card_is_the_only_card_used(self):
        start = "[run] started with: ps2run SCUS_975.02 --memcard qa.ps2 --no-record\n"
        mount = "[mc] card in slot 1: qa.ps2\n"
        saved = "[mc] card file written: qa.ps2\n"
        for counts in ((391, 0, 0), (435, 0, 0), (433, 0, 0), (731, 1526, 133), (733, 1526, 133)):
            reads, writes, erases = counts
            report = f"[mc] card use so far: {reads} page reads, {writes} page writes, {erases} block erases\n"
            persistence = saved if writes else ""
            text = start + mount + persistence + report
            verify_route_card(text, saving=bool(writes), expected=counts)
            for bad in ("", start*2, start.replace("qa.ps2", "other.ps2"), start.rstrip()+" --memcard\n",
                        start.rstrip()+" --memcard other.ps2\n"):
                with self.subTest(command=bad), self.assertRaises(RuntimeError):
                    verify_route_card(text.replace(start, bad), saving=bool(writes))
            for bad in ("", mount*2, mount.replace("qa.ps2", "other.ps2"), mount.rstrip()+" (new, unformatted)\n"):
                with self.subTest(mount=bad), self.assertRaises(RuntimeError):
                    verify_route_card(text.replace(mount, bad), saving=bool(writes))
            for bad in ("", report*2, report.rstrip()+"0\n", report.replace(str(reads), str(reads+1)),
                        report + "[mc] card use so far: 1 page reads, 1 page writes, 1 block erases\n"):
                with self.subTest(usage=bad), self.assertRaises(RuntimeError):
                    verify_route_card(text.replace(report, bad), saving=bool(writes), expected=counts)
            with self.assertRaises(RuntimeError):
                verify_route_card(text, saving=not writes)
            with self.assertRaises(RuntimeError):
                verify_route_card(text + saved.replace("qa.ps2", "other.ps2"), saving=bool(writes))

    def test_save_rejects_another_mounted_file_with_valid_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            card = folder / "input.ps2"
            card.write_bytes(bytes(16384 * 528))
            (folder / "qa.backups").mkdir()
            (folder / "qa.backups/before.ps2").write_bytes(card.read_bytes())
            (folder / "qa.ps2").write_bytes(b"x" * (16384 * 528))
            log = folder / "boot.log"
            text = ("[run] started with: ps2run --memcard qa.ps2\n"
                    "[mc] card in slot 1: qa.ps2\n"
                    "[mc] card file written: qa.ps2\n"
                    "[mc] card use so far: 733 page reads, 1526 page writes, 133 block erases\n")
            log.write_text(text)
            verify_save(folder, card)
            log.write_text(text.replace("slot 1: qa.ps2", "slot 1: qa.fresh.ps2"))
            with self.assertRaisesRegex(RuntimeError, "mounted"):
                verify_save(folder, card)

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
    def test_first_movie_drift_precedes_the_worst_stall(self):
        anchors = [(500, 9970.05, 9864, 9864), (800, 15967.89, 15864, 15864),
                   (850, 16970.75, 16898 + 43/48, 16898 + 43/48),
                   (1550, 32593.65, 32426.979, 32480.3125)]
        span, crossing = check_movie.drift_metrics(anchors, 50)
        self.assertGreater(span, crossing["range_ms"])
        self.assertEqual(crossing, dict(
            previous_frame=800, frame=850, range_ms=34.196, wall_ms=1002.86,
            mixed_ms=1034.896, heard_ms=1034.896, change_ms=32.036))
        # Same PCM in the shared region, despite a late US refresh and
        # some game audio still queued at the end of the measurement.
        source = bytes(8192)
        us = [(2160, 0, 0, 0), (2220, 1016.07, 1000, 1000)]
        alignment = check_movie.audio_alignment(source, source[:-4], us, 60)
        self.assertEqual(alignment["matching_prefix_frames"], 2047)
        self.assertEqual(alignment["compared_frames"], 2047)
        self.assertEqual(alignment["sample_shifts"], [])
        self.assertEqual(alignment["largest_wall_change"]["wall_extra_ms"], 16.07)
        # A right-channel change after the first chunk, then two kinds
        # of timing change. Skip an anchor in the second interval.
        shifted = bytearray(source)
        shifted[4099] = 1
        pal = [*anchors[1:3], (950, 18970.75, 18898 + 43/48, 18898 + 2603/48)]
        alignment = check_movie.audio_alignment(source, shifted, pal, 50)
        self.assertEqual(alignment["matching_prefix_frames"], 1024)
        self.assertEqual(alignment["sample_shifts"], [
            dict(previous_frame=800, frame=850, mix_extra_frames=1675, device_extra_frames=0,
                 wall_extra_ms=2.86),
            dict(previous_frame=850, frame=950, mix_extra_frames=0, device_extra_frames=2560,
                 wall_extra_ms=0.0)])
        # A partial callback and two full silent callbacks. The first
        # resumed sample is nonzero only in the right channel.
        left = struct.pack("<hh", -6, 12) * 1536
        right = struct.pack("<hh", 0, 10) * 1024
        gap = bytes(4 * 2560)
        mixed = left + right
        heard = left + gap + right
        self.assertEqual(check_movie.device_silence(mixed, heard), dict(
            start_frame=1536, silent_frames=2560, resumed_frame=4096, matching_suffix_frames=1024))
        for bad in (mixed, gap + mixed, mixed + gap, heard[:-1], heard[:-4] + bytes(4),
                    left + b"\x01" + gap[1:] + right, left[:512] + gap[:64] + left[512:] + gap[64:] + right):
            self.assertIsNone(check_movie.device_silence(mixed, bad))
        self.assertIsNone(check_movie.device_silence(left + bytes(4) + right, left + gap + right))
        # The device falls behind in small steps, with a missing anchor.
        gradual = [(500, 0, 0, 0), (550, 1000, 1000, 1010),
                   (650, 3000, 3000, 3020), (700, 4000, 4000, 4021)]
        self.assertEqual(check_movie.drift_metrics(gradual[:3], 50), (20, None))
        self.assertEqual(check_movie.drift_metrics(gradual, 50)[1]["frame"], 700)
        self.assertEqual(check_movie.drift_metrics(gradual, 60)[1]["frame"], 650)
        # With fractional wall times a floating-point subtraction can put
        # exactly one frame above the limit, even with whole PCM samples.
        for hz in (50, 60):
            for direction in (-1, 1):
                samples = 761472 + 48000 + direction * (48000 // hz)
                start = (16 * hz, 16000.01, 15864, 15864)
                end = (17 * hz, 17000.01, samples / 48, samples / 48)
                self.assertEqual(check_movie.drift_metrics([start, end], hz),
                                 (round(1000 / hz, 3), None))
                for wall, heard in ((17000.01 - direction * .001, samples),
                                    (17000.01, samples + direction)):
                    late = (17 * hz, wall, samples / 48, heard / 48)
                    self.assertEqual(check_movie.drift_metrics([start, late], hz)[1]["frame"], 17 * hz)
                # 21 µs minus one stereo sample is a single tick. A tick
                # above the limit still rounds to the displayed limit.
                for step in (-1, 1):
                    delta = direction * step
                    edge = (17 * hz, 17000.01 - delta * .021, samples / 48, (samples - delta) / 48)
                    span, crossing = check_movie.drift_metrics([start, edge], hz)
                    self.assertEqual(span, round((6_000_000 // hz + step) / 6000, 3))
                    self.assertEqual(crossing is not None, step > 0)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pushes.txt"
            # Missing PCM anchor at refresh 3; only the absolute markers
            # retain the extra microsecond of drift across the final interval.
            points = [(1, 0, 0, 0), (2, 20, 20, 20), (4, 60, 80, 80)]
            trace = ("870876.000000 100000 0 1\n870876.019100 32 0 1\n"
                     "870876.020000 100000 0 2\n870876.040000 100000 0 3\n"
                     "870876.059999 100000 0 4\n")
            path.write_text(trace)
            self.assertEqual(check_movie.drift_metrics(points, 50), (20, None))
            span, crossing = check_movie.marker_drift(path, points, 4, 50)
            self.assertEqual((span, crossing["previous_frame"], crossing["frame"]), (20.001, 2, 4))
            path.write_text(trace.replace("059999", "060000"))
            self.assertEqual(check_movie.marker_drift(path, points, 4, 50), (20, None))
            for bad, reason in ((trace.replace("0 3\n", "0 2\n"), "movie marker"),
                                (trace.replace("870876.040000", "nan"), "push clock"),
                                (trace.replace("870876.040000", "870876.010000"), "push clock"),
                                (trace.rsplit("\n", 2)[0], "movie marker"),
                                (trace.replace("32 0 1", "32 0 2"), "audio push frame"),
                                (trace.replace("019100", "020001"), "push clock"),
                                (trace + "870876.060000 32 0 4\n", "movie push")):
                path.write_text(bad)
                with self.assertRaisesRegex(RuntimeError, reason):
                    check_movie.marker_drift(path, points, 4, 50)
            for hz, initial, regular in ((50, 6, 30), (60, 11, 25)):
                # Preserve total length and frame IDs but move one 32-frame
                # batch across the end of the first audible refresh.
                samples = (initial + 2 * regular) * 32
                for moved in (0, 1):
                    counts = (0, initial - moved, regular + moved, regular)
                    path.write_text("".join(
                        f"{n}.0 32 0 {n-1}\n" * count + f"{n}.0 100000 0 {n}\n"
                        for n, count in enumerate(counts, 1)))
                    if not moved:
                        check_movie.marker_drift(path, points, 4, hz, samples=samples)
                    else:
                        with self.assertRaisesRegex(RuntimeError, "movie audio count at frame 2"):
                            check_movie.marker_drift(path, points, 4, hz, samples=samples)

    def test_slow_refresh_before_between_and_after_audio_pushes(self):
        with tempfile.TemporaryDirectory() as tmp:
            # Three returns after five blank refreshes. The last return
            # exceeds the threshold even though refresh 8 does not.
            (Path(tmp) / "presents.txt").write_text("WebGPU 20\nWebGPU 120\nWebGPU 235.0511\n")
            stats = dict(presenter="WebGPU", first_ms=20)
            presentation(Path(tmp), stats)
            rows = [dict(frame=n, wall_ms=106.85 if n == 4 else 96.71) for n in range(2, 9)]
            self.assertEqual(stats["slow_returns_ms"], {3: 115.051})
            self.assertEqual(stats["present_over100"], 1)
            self.assertEqual(diagnostic_frames(rows, stats, 5), {4, 7, 8})
            self.assertEqual(diagnostic_frames(rows, stats, None), {4})
            self.assertEqual(diagnostic_frames(rows, dict(stats, presents=2), 5), {4})
            # The clocks straddle 4096 ms. Subtracting them as floats can
            # falsely report an exact 100 ms gap as an interruption.
            for limit in (50, 100):
                for extra_ns in (-1, 0, 1):
                    end = 4050 + limit + (200 + extra_ns) / 1_000_000
                    (Path(tmp) / "presents.txt").write_text(f"WebGPU 4050.000200\nWebGPU {end:.6f}\n")
                    stats = dict(presenter="WebGPU", first_ms=4050)
                    presentation(Path(tmp), stats)
                    self.assertEqual(stats[f"present_over{limit}"], int(extra_ns > 0))
                    self.assertEqual(stats["present_worst_ms"], limit)
            path = Path(tmp) / "pushes.txt"
            # Partial first interval, then a gap between pushes, a long
            # wait after the last push and finally a silent refresh.
            data = ("1.0 32 0 1544\n1.1 100000 86.9 1545\n"
                    "1.101 32 86.9 1545\n1.216122 32 31.2 1545\n"
                    "1.216333 32 46.5 1545\n1.440965 100000 6.6 1546\n"
                    "1.55 100000 0 1547\n")
            path.write_text(data)
            self.assertEqual(audio_gaps(path, {1545, 1546, 1547}), {
                1546: dict(pushes=3, before_ms=1.0, max_between_ms=115.122, after_ms=224.632),
                1547: dict(pushes=0, before_ms=None, max_between_ms=None, after_ms=None),
            })
            # A complete timed run must reach the final marker and account
            # for all chip samples, even if it had no slow refreshes.
            run = (1544, 1547, 128)
            self.assertEqual(audio_gaps(path, set(), run=run), {})
            self.assertEqual(audio_gaps(path, {1546}, run=run), audio_gaps(path, {1546}))
            for bad in (data.replace("32 0 1544", "32 0 0"),
                        data.replace("1.0 32 0 1544\n", ""), data.rsplit("1.55", 1)[0],
                        data.replace("0 1547", "0 1548"), data + "1.6 32 20 1547\n",
                        data + "1.6 100000 20 1548\n", data.replace("0 1547", "-1 1547"),
                        data.replace("0 1547", "nan 1547")):
                path.write_text(bad)
                for selected in (set(), {1546}):
                    with self.subTest(trace=bad, selected=selected), self.assertRaises(RuntimeError):
                        audio_gaps(path, selected, run=run)
            for stamp in ("1.09", "1.5", "nan"):
                path.write_text(data.replace("1.216122", stamp))
                with self.assertRaisesRegex(RuntimeError, "push clock"):
                    audio_gaps(path, {1546})
            path.write_text(data.replace("31.2 1545", "31.2 1546"))
            with self.assertRaisesRegex(RuntimeError, "audio push frame"):
                audio_gaps(path, {1546})
            folder = Path(tmp)
            (folder / "presents.txt").write_text("WebGPU 20\nWebGPU 40\nWebGPU 60\n")
            (folder / "boot.log").write_text(
                "[env] PS2_ variables set: PS2_AUDIO_PUSHLOG=pushes.txt PS2_DUMP_AUDIO=chip.wav\n"
                "[startup] first WebGPU guest present returned 20.00 ms after main\n"
                "[state] loaded frame 1544\n[ee] stopped after 1547 frames\n"
                "[audio] the device got 0.003 s of sound in 0.003 s; the queue ran dry "
                "0 times (about 0.00 s), 0 samples dropped\n")
            (folder / "frames.txt").write_text(
                "frame wall_ms wait_window_ms wait_sound_ms cpu_ms interpreted audio_ms\n"
                "1546 20 0 0 1 0 5\n1547 20 0 0 1 0 4\n")
            for name in ("chip", "mixed", "heard"):
                with wave.open(str(folder / f"{name}.wav"), "wb") as wav:
                    wav.setparams((2, 2, 48000, 0, "NONE", ""))
                    wav.writeframes(b"\x01" * (4 * 128))
            path.write_text(data)
            smooth = timing(folder)
            self.assertEqual(smooth["presents"], 3)
            self.assertNotIn("audio_gaps", smooth)
            path.write_text(data.replace("1.0 32 0 1544\n", ""))
            with self.assertRaisesRegex(RuntimeError, "96/128 stereo frames"):
                timing(folder)
            path.unlink()
            with self.assertRaisesRegex(RuntimeError, "Missing requested audio trace"):
                timing(folder)

    def test_explicit_cpu_movie_requires_every_return_and_no_fallback(self):
        log = "[env] PS2_ variables set: PS2_GS=cpu\n[window] presenting through SDL\n"
        stats = dict(presenter="SDL", displays=None, presents=2295)
        check_movie.check_presenter(log, stats, 2295, True)
        for text, values, software in (
                (log, stats, False), (log.replace("cpu", "auto"), stats, True),
                (log + "[gs] WebGPU unavailable", stats, True),
                (log + "[gpu] graphics API: Vulkan", stats, True),
                (log, dict(stats, presents=2294), True), (log, dict(stats, displays=2295), True)):
            with self.assertRaises(RuntimeError):
                check_movie.check_presenter(text, values, 2295, software)

    def test_trace_distinguishes_rewind_from_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for start, api, pictures in ((300, "WebGPU", 774), (360, "SDL", 715)):
                ids = [*range(1, 481), *range(start + 1, 601)]
                samples, per_frame = (617152, 800) if start == 300 else (684672, 960)
                log = (f"[startup] first {api} guest present returned 20.00 ms after main\n"
                       f"[pace] {pictures} new pictures in {len(ids)} refreshes\n")
                returns = "".join(f"{api} {20 + n * 16}\n" for n in range(pictures))
                (root / "presents.txt").write_text(returns)
                frames = "frame audio_ms\n" + "".join(f"{n} 125\n" for n in ids[1:])
                # Derive the partial first block count from the full WAV size.
                startup = len(ids) * per_frame - samples
                events = []
                for i, n in enumerate(ids):
                    count = min(per_frame, max(0, n * per_frame - startup)) // 32
                    events.append(f"{i} 32 125 {n-1}\n" * count + f"{i} 100000 120 {n}\n")
                pushes = "".join(events)
                (root / "frames.txt").write_text(frames)
                (root / "pushes.txt").write_text(pushes)
                check_quick_saves.check_trace(root, log, "rewind", start, samples)
                self.assertEqual(check_quick_saves.refresh_sequence("load", start), list(range(start+1, 601)))
                visits = [n for n in ids if n % 60 == 0]
                log = log.rstrip() + f"; gaps of 1 refresh {pictures-2}, 2 0, 3 0, 4 or more 0;\n"
                lines = ""
                for i, n in enumerate(ids, 1):
                    if n % 60:
                        continue
                    returned = (20 + (i - (len(ids)-pictures) - 1) * 16) * 1000
                    # The GPU submission completes during readback.
                    begin = returned - 10 if api == "WebGPU" else returned
                    lines += (f"[capture] frame {n} us since main: begin {begin} display {begin+20} "
                              f"open {begin+22} write {begin+127} close {begin+130}\n")
                stamps = check_quick_saves.check_capture_times(lines, visits)
                # The second 480 precedes 481. The first 480 precedes 301 or
                # 361, and the next push after 540 is on the restored timeline.
                again = 480 + (480 - start)
                modified = pushes.replace(f"480 32 125 {start}\n", f"479.25 32 125 {start}\n", 1)
                modified = modified.replace(f"{again} 32 125 480\n", f"{again-1}.5 32 125 480\n", 1)
                (root / "pushes.txt").write_text(modified)
                intervals = check_quick_saves.check_trace(root, log, "rewind", start, samples, captures=stamps)
                self.assertEqual(intervals[-1], (again + 60, 1000000))
                self.assertEqual([x for x in intervals if ids[x[0]-1] == 480], [(480, 250000), (again, 500000)])
                self.assertEqual(len(intervals), 12 if start == 300 else 11)
                for visit, delta in ((-2, 16000), (-1, -21)):
                    bad = stamps.copy()
                    bad[visit] = [t+delta for t in bad[visit]]
                    with self.assertRaisesRegex(RuntimeError, "Capture and presentation"):
                        check_quick_saves.check_trace(root, log, "rewind", start, samples, captures=bad)
                with self.assertRaisesRegex(RuntimeError, "Cannot map captures"):
                    check_quick_saves.check_trace(root, log.replace("2 0,", "2 1,"), "rewind",
                                                  start, samples, captures=stamps)
                (root / "pushes.txt").write_text(pushes)
                with self.assertRaisesRegex(RuntimeError, "frame trace"):
                    check_quick_saves.check_trace(root, log, "rollback", start, samples)
                resumed = f"480 32 125 {start}\n"
                # Preserve the total length while moving a push across the load.
                moved = pushes.replace("479 32 125 479\n", "", 1).replace(resumed, resumed * 2, 1)
                for bad in (moved, pushes.replace(resumed, "480 32 125 480\n", 1),
                            pushes.replace(resumed, "", 1), pushes + "801 32 125 600\n",
                            pushes.replace("480 100000", "480 32"),
                            pushes.replace(resumed, f"1 32 125 {start}\n", 1),
                            pushes.replace(resumed, f"nan 32 125 {start}\n", 1),
                            pushes.replace(resumed, f"480 32 -1 {start}\n", 1)):
                    (root / "pushes.txt").write_text(bad)
                    with self.assertRaisesRegex(RuntimeError, "audio trace"):
                        check_quick_saves.check_trace(root, log, "threaded", start, samples)
                (root / "pushes.txt").write_text(pushes)
                for bad in (returns.rsplit("\n", 2)[0], returns + f"{api} 20000\n"):
                    (root / "presents.txt").write_text(bad)
                    with self.assertRaisesRegex(RuntimeError, "presentation trace"):
                        check_quick_saves.check_trace(root, log, "rewind", start, samples)
                # On rollback the original timeline continues with 480 -> 481.
                plain = 600 - (6 if start == 300 else 5)
                (root / "presents.txt").write_text("".join(returns.splitlines(True)[:plain]))
                (root / "frames.txt").write_text("frame audio_ms\n" + "".join(
                    f"{n} 125\n" for n in range(2, 601)))
                (root / "pushes.txt").write_text("".join(events[:480] + events[-120:]))
                baseline = log.replace(f"{pictures} new pictures in {len(ids)}", f"{plain} new pictures in 600")
                check_quick_saves.check_trace(root, baseline, "rollback", start, 600 * per_frame - startup)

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
