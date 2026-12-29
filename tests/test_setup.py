import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

from tools import desktop as app
from tools.check_runtime import fixture_disc
from tools.routes import matches_device


class DeviceAudio(unittest.TestCase):
    def test_only_logged_post_halt_fade_may_follow_exact_mix(self):
        mixed = struct.pack("<hhhh", 111, 222, 9601, -9601)
        # 96 stereo frames of linear fade, then silence to the end of the callback.
        heard = mixed + b"".join(struct.pack("<hh", v, -v) for v in range(9500, -1, -100))
        heard += bytes(4 * (1024 - 96))
        self.assertTrue(matches_device(mixed, mixed, 0))
        self.assertTrue(matches_device(mixed, heard, 0.021))
        self.assertFalse(matches_device(mixed, heard, 0))
        self.assertFalse(matches_device(mixed, heard, 0.042))
        for offset in (0, 5, 9, len(heard) - 1):
            changed = bytearray(heard)
            changed[offset] ^= 1
            self.assertFalse(matches_device(mixed, changed, 0.021))


class Installation(unittest.TestCase):
    def setUp(self):
        private = tempfile.TemporaryDirectory(prefix="TT [setup] ")
        self.addCleanup(private.cleanup)
        self.slot = Path(private.name)
        self.lib = self.slot / "vu" / ("12345678-batch" + app.LIB)
        self.unit = self.slot / "game/generated/unit_0001.cpp"
        files = [self.unit, self.lib, self.slot / "game" / app.PROGRAM,
                 self.slot / "game" / app.DEPENDENCIES, self.slot / "build" / app.RUNNER,
                 self.slot / "game/entries.txt", self.unit.with_name("table.cpp"),
                 self.unit.with_name("units.hpp")]
        if os.name == "nt":
            files.extend(self.slot / "build" / (name + ".dll") for name in
                         ("libwinpthread-1", "SDL2", "dxcompiler", "dxil"))
        for path in files:
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(b"complete")
        (self.slot / "game/translation.json").write_text(json.dumps({
            "units": {f.name: app.fingerprint(f) for f in self.unit.parent.iterdir()}}))
        app.publish(self.slot)
        self.assertTrue(app.valid(self.slot))

    def test_damage_and_interrupted_publish(self):
        for path in (self.unit, self.lib, self.slot / "build" / app.RUNNER,
                     self.slot / "game" / app.DEPENDENCIES):
            path.write_bytes(b"corrupt!")
            self.assertFalse(app.valid(self.slot))
            path.unlink()
            self.assertFalse(app.valid(self.slot))
            path.write_bytes(b"complete")
        ready = self.slot / "ready.json"
        ready.rename(self.slot / "ready.tmp")
        self.assertFalse(app.valid(self.slot))
        ready.write_bytes(b'{"game":')
        self.assertFalse(app.valid(self.slot))

    def test_upgrade_copy_needs_original_logs_receipt_and_independent_files(self):
        from tools import check_upgrade

        for name in ("warm.log", "motegi.log", "reload.log"):
            (self.slot / name).write_text(name)
        with tempfile.TemporaryDirectory() as tmp, patch.object(check_upgrade, "verify_preparation") as check:
            slot = Path(tmp).resolve() / "copy"
            shutil.copytree(self.slot, slot)
            check_upgrade.verify_copy(slot, self.slot)
            check.assert_called_once_with(self.slot.resolve())
            with self.assertRaisesRegex(RuntimeError, "separate"):
                check_upgrade.verify_copy(slot, slot)
            for name in ("warm.log", "motegi.log", "reload.log", "ready.json"):
                path = slot / name
                path.write_bytes(path.read_bytes() + b" ")
                with self.assertRaisesRegex(RuntimeError, "differs"):
                    check_upgrade.verify_copy(slot, self.slot)
                shutil.copyfile(self.slot / name, path)
            extra = slot / "vu" / ("deadbeef-extra" + app.LIB)
            extra.write_bytes(b"unexpected")
            with self.assertRaisesRegex(RuntimeError, "Vector cache"):
                check_upgrade.verify_copy(slot, self.slot)
            extra.unlink()
            unit = slot / self.unit.relative_to(self.slot)
            unit.write_bytes(b"changed")
            with self.assertRaisesRegex(RuntimeError, "Incomplete"):
                check_upgrade.verify_copy(slot, self.slot)
            unit.unlink()
            unit.hardlink_to(self.unit)
            with self.assertRaisesRegex(RuntimeError, "independent"):
                check_upgrade.verify_copy(slot, self.slot)
            self.assertTrue(app.valid(self.slot))

    def test_interactive_exit_and_frame_limit_are_distinct(self):
        log = self.slot / "session.log"
        for reason in ("window closed", "quit from the quick menu", "Exit", "frame limit reached"):
            frames = 600 if reason == "frame limit reached" else None
            report = f"[ee] halted: {reason}\r\n[ee] stopped after 600 frames, 123 cycles: {reason}\r\n".encode()
            log.write_bytes(b"[run] name with non-UTF8 byte \xff\n" + report)
            app.check_game_exit(log, frames)
            for other in (601, None if frames else 600):
                with self.assertRaises(RuntimeError):
                    app.check_game_exit(log, other)
            for invalid in (report * 2, report + b"[ee] stopped after ?", b"", b"[ee] halted: " + reason.encode()):
                log.write_bytes(invalid)
                with self.assertRaises(RuntimeError):
                    app.check_game_exit(log, frames)

    def test_zero_exit_after_missing_ee_code_never_confirms_an_api(self):
        args = SimpleNamespace(data_dir=self.slot, api="auto", controls="classic", size=None, scale=None,
                               fullscreen=False, quick_start=False, vsync=None, presentation="standard",
                               disc="test.iso", widescreen=False, no_card=False, frames=None, known_disc=True)
        pending = self.slot / "api-retry.txt"
        pending.write_text("vulkan")
        for reason in ("missing code at 0x00000000 (ra 0x005048B4)", "missing code at 0x00000000 (ra 0x00000000)",
                       "deadlock: every thread waits and no event is pending", "a quick load failed and could not be undone"):
            for end in (reason, "window closed"):
                def guest(slot, cmd, log, requested, env, cwd, note):
                    log.write_text(note + "[gpu] graphics API: Vulkan (test)\n[pace] 600 new pictures\n"
                                   f"[ee] halted: {reason}\n[ee] stopped after 6048 frames, 29730200141 cycles: {end}\n")
                    return subprocess.CompletedProcess(cmd, 0)

                with (patch.object(app, "run_guest", side_effect=guest) as run,
                      patch.object(app, "remember_api") as remember,
                      self.assertRaisesRegex(RuntimeError, r"stopped unexpectedly.*\.log")):
                    app.play(args, self.slot, "clang++")
                run.assert_called_once()
                remember.assert_not_called()
                self.assertEqual(pending.read_text(), "vulkan")
                self.assertTrue(app.valid(self.slot))

    def test_setup_routes_wait_for_progress(self):
        (self.slot / "ready.json").unlink()
        for program in (app.USA, app.EUROPE):
            if program != app.USA:
                (self.slot / "game" / app.USA).rename(self.slot / "game" / program)
            calls = []

            def guest(slot, cmd, log, requested, env, cwd, preparing):
                frames = int(cmd[cmd.index("--frames") + 1])
                self.assertEqual(env["PS2_VU_LIVE_JOBS"], "1" if program == app.USA else "2")
                calls.append((frames, preparing))
                log.write_text(f"[ee] stopped after {frames} frames, 123 cycles: frame limit reached\n")
                return subprocess.CompletedProcess(cmd, 0)

            with (patch.object(app, "run_guest", guest),
                  patch.object(app, "check_compiler", side_effect=[(1, None), (1, None), (0, None)])):
                app.warm(self.slot, "test.iso", "clang++", "software", 1 if program == app.USA else 6)
            self.assertEqual(calls, [(5100 if program == app.EUROPE else 4500, True), (6900, True), (1, True)])
            self.assertFalse((self.slot / "ready.json").exists())

    def test_fatal_halt_blocks_each_preparation_route_before_remembering_api(self):
        (self.slot / "ready.json").unlink()
        for failed in ("warm.log", "motegi.log", "reload.log"):
            def guest(slot, cmd, log, requested, env, cwd, preparing):
                frames = cmd[cmd.index("--frames") + 1]
                halt = "[ee] halted: missing code at 0x00000000\n" if log.name == failed else ""
                log.write_text(halt + f"[ee] stopped after {frames} frames, 123 cycles: frame limit reached\n")
                return subprocess.CompletedProcess(cmd, 0)

            with (self.subTest(failed=failed), patch.object(app, "run_guest", side_effect=guest) as run,
                  patch.object(app, "remember_api") as remember,
                  patch.object(app, "check_compiler", return_value=(1, None)),
                  self.assertRaisesRegex(RuntimeError, "EE halt")):
                app.warm(self.slot, "test.iso", "clang++", "auto")
            self.assertEqual(run.call_args.args[2].name, failed)
            self.assertEqual(remember.call_count, run.call_count - 1)
            self.assertFalse((self.slot / "ready.json").exists())

    def test_preparation_stops_only_without_progress(self):
        log = self.slot / "warm.log"
        work = self.slot / "vu/work/unit.o"
        work.parent.mkdir()

        def launch(active, finish):
            """Two-minute steps: progress until minute `active`, exit at minute `finish`."""
            clock = [0]
            with patch.object(app.subprocess, "Popen") as popen, patch.object(app, "time") as time:
                time.monotonic.side_effect = lambda: clock[0]
                child = popen.return_value.__enter__.return_value

                def wait(timeout):
                    clock[0] += 120
                    if finish is not None and clock[0] >= finish * 60:
                        return 0
                    if clock[0] <= active * 60:
                        # Alternate between a log line and compiler output.
                        path = work if clock[0] % 240 else log
                        with path.open("ab") as stream:
                            stream.write(b"x")
                    raise subprocess.TimeoutExpired(["runner"], timeout)

                child.wait.side_effect = wait
                try:
                    return app.run_guest(self.slot, ["runner"], log, "software", {}, self.slot, preparing=True), clock[0]
                finally:
                    popen.assert_called_once()
                    self.assertEqual(child.kill.call_count, int(finish is None))

        for active, finish in ((0, 58), (300, 358)):
            with self.subTest(active=active):
                result, elapsed = launch(active, finish)
                self.assertEqual((result.returncode, elapsed), (0, finish * 60))
        for active in (0, 300):
            with self.subTest(stopped_after=active), self.assertRaises(subprocess.TimeoutExpired) as failure:
                launch(active, None)
            self.assertEqual(failure.exception.timeout, app.IDLE_LIMIT)

    def test_laguna_progress_survives_the_old_half_hour_deadline(self):
        # Windows CPU GS, December 26. The old launcher killed this 69-program
        # warm-up at 1800.38 s. Replay only the observed writes; the two
        # endings (normal exit and a hung process) are synthetic.
        batches = [(114.2, 2), (221.6, 4), (334.5, 24), (391.1, 12), (668.8, 3), (683.8, 2),
                   (1288.4, 5), (1332.2, 9), (1533.9, 2), (1658.4, 2), (1733.9, 4)]
        for finish in (1805, None):
            now = 0
            log = self.slot / "warm.log"
            log.write_bytes(b"")
            pending = batches.copy()

            def wait(timeout):
                nonlocal now
                self.assertEqual(timeout, 5)
                now += timeout
                if now > 5335:
                    self.fail("An unchanged log kept a hung runner alive")
                while pending and pending[0][0] <= now:
                    at, count = pending.pop(0)
                    with log.open("a") as out:
                        print(f"[vu-live +{at}s] {count} new vector programs compiled in 1.0 s, switched in", file=out)
                if now == finish:
                    return 0
                raise subprocess.TimeoutExpired(["runner"], timeout)

            child = SimpleNamespace(args=["runner"], wait=wait)
            with self.subTest(finish=finish), patch.object(app, "time") as clock:
                clock.monotonic.side_effect = lambda: now
                if finish:
                    self.assertEqual(app.wait_preparation(child, log, self.slot / "vu"), 0)
                    self.assertEqual(now, finish)
                else:
                    with self.assertRaises(subprocess.TimeoutExpired):
                        app.wait_preparation(child, log, self.slot / "vu")
                    self.assertEqual(now, 1735 + 3600)
                self.assertFalse(pending)

    def test_disc_contents_are_compared_once_and_only_warn(self):
        image = self.slot / "disc \u00e4.iso"
        data = bytes(range(256)) * 20
        disc = fixture_disc(data)
        start = 19 * 2048
        image.write_bytes(disc)
        self.assertEqual(app.volume(image), (start, len(data)))
        with patch.dict(app.VOLUMES, {app.USA: app.hashlib.sha256(data).hexdigest()}):
            self.assertIsNone(app.known_disc(self.slot, image, app.USA, False))
            self.assertTrue(app.known_disc(self.slot, image, app.USA, True))
            other = self.slot / "second.iso"
            other.write_bytes(fixture_disc())
            self.assertFalse(app.known_disc(self.slot, other, app.EUROPE, True))
            with patch.object(app, "volume", side_effect=AssertionError("read again")):
                self.assertTrue(app.known_disc(self.slot, image, app.USA, True))
                self.assertTrue(app.known_disc(self.slot, image, app.USA, False))
                self.assertIs(app.known_disc(self.slot, other, app.EUROPE, False), False)
            for damage in (start, start + len(data) - 1):
                broken = bytearray(disc)
                broken[damage] ^= 1
                image.write_bytes(broken)
                os.utime(image, ns=(damage, damage))
                self.assertIs(app.known_disc(self.slot, image, app.USA, True), False)
                self.assertIs(app.known_disc(self.slot, image, app.USA, False), False)
            image.write_bytes(disc[:start + 100])  # a cut image
            with self.assertRaisesRegex(RuntimeError, "empty or truncated"):
                app.known_disc(self.slot, image, app.USA, True)
            self.assertIsNone(app.known_disc(self.slot, image, app.USA, False))

    def test_disc_change_or_short_read_does_not_cache_a_warning(self):
        image = self.slot / "changing.iso"
        image.write_bytes(fixture_disc())
        original = app.volume(image)

        def moved(path):
            now = path.stat().st_mtime_ns + 2_000_000_000
            os.utime(path, ns=(now, now))
            return original

        def shrunk(path):
            path.write_bytes(path.read_bytes()[:original[0]+1])
            return original

        for change, message in ((moved, "image changed"), (shrunk, "Incomplete read")):
            with self.subTest(message=message), patch.object(app, "volume", side_effect=change):
                with self.assertRaisesRegex(RuntimeError, message):
                    app.known_disc(self.slot, image, app.USA, True)
                self.assertFalse(list(self.slot.glob("disc-contents-*")))

    def test_failed_comparison_preserves_other_files_and_can_retry(self):
        image = self.slot / "test.iso"
        image.write_bytes(fixture_disc())
        record = self.slot / f"disc-contents-{app.USA}.json"
        stale = record.with_suffix(".tmp")
        stale.write_bytes(b"earlier attempt")
        record.mkdir()
        before = set(self.slot.iterdir())
        with self.assertRaises(OSError):
            app.known_disc(self.slot, image, app.USA, True)
        self.assertEqual(set(self.slot.iterdir()), before)
        self.assertIsNone(app.known_disc(self.slot, image, app.USA, False))
        record.rmdir()
        self.assertIs(app.known_disc(self.slot, image, app.USA, True), False)
        self.assertIs(app.known_disc(self.slot, image, app.USA, False), False)
        self.assertEqual(stale.read_bytes(), b"earlier attempt")
        self.assertEqual(set(self.slot.iterdir()), before)

    def test_disc_volume_follows_records_across_sector_padding(self):
        image = self.slot / "layout.iso"
        disc = bytearray(fixture_disc())
        # Match the real reader's refusal of a missing game volume. Synthetic
        # package tests now include an actual entry, even with a stub reader.
        image.write_bytes(disc.replace(b"TT.VOL;1", b"TT.VOX;1"))
        with self.assertRaisesRegex(RuntimeError, "No TT.VOL"):
            app.known_disc(self.slot, image, app.USA, True)
        self.assertFalse(list(self.slot.glob("disc-contents-*")))
        at = 18 * 2048 + 68
        entry = disc[at:at+42]
        disc[at+32:at+42] = b"\x09XTT.VOL;1"
        image.write_bytes(disc)
        with self.assertRaisesRegex(RuntimeError, "No TT.VOL"):
            app.volume(image)
        # The packaged reader asks for TT.VOL;1 even when a separate
        # unversioned file comes first.
        disc[at+32:at+42] = b"\x06TT.VOL\0\0\0"
        disc[19*2048:19*2048] = bytes(2048)
        struct.pack_into("<I", disc, 16*2048 + 156 + 10, 4096)
        struct.pack_into("<I", entry, 2, 20)
        entry[33:41] = b"tt.vol;1"
        disc[19*2048:19*2048+42] = entry
        image.write_bytes(disc)
        self.assertEqual(app.volume(image), (20 * 2048, len(b"Synthetic volume")))
        image.write_bytes(disc[:19*2048+42])
        with self.assertRaisesRegex(RuntimeError, "Truncated ISO root"):
            app.volume(image)
        disc[19*2048+25] = 2
        image.write_bytes(disc)
        with self.assertRaisesRegex(RuntimeError, "TT.VOL is a directory"):
            app.volume(image)
        disc[19*2048+25] = 0
        disc[at] = 2
        image.write_bytes(disc)
        with self.assertRaisesRegex(RuntimeError, "Invalid ISO root"):
            app.volume(image)

    def test_disc_read_failure_precedes_build_and_publication(self):
        setup = self.slot / "setup"
        setup.mkdir()
        tool = self.slot / "reader"
        tool.touch()
        image = self.slot / "test.iso"
        image.write_bytes(fixture_disc())
        args = SimpleNamespace(setup_dir=setup, gt4=None, disc_tool=tool, direct=False, disc=image)

        def reader(cmd, disc, output):
            self.assertEqual((cmd, disc), (tool, image))
            (Path(output) / app.USA).write_bytes(b"fixture")
            (Path(output) / app.DEPENDENCIES).write_text("fixture")

        with (patch.object(app, "run", reader),
              patch.object(app.shutil, "which", return_value="clang++"),
              patch.object(app, "volume", side_effect=OSError("test read error")),
              patch.object(app, "compile_runner") as build, patch.object(app, "publish") as publish):
            with self.assertRaisesRegex(OSError, "test read error"):
                app.setup_locked(args)
            build.assert_not_called()
            publish.assert_not_called()
        self.assertEqual(list(setup.iterdir()), [])

    def test_play_has_no_limit(self):
        with patch.object(app.subprocess, "run") as launch:
            launch.return_value = subprocess.CompletedProcess(["runner"], 0)
            app.run_guest(self.slot, ["runner"], self.slot / "play.log", "software", {}, self.slot)
            launch.assert_called_once()
            self.assertNotIn("timeout", launch.call_args.kwargs)

    def test_setup_timeout_keeps_the_log_and_does_not_publish(self):
        (self.slot / "ready.json").unlink()

        def timeout(slot, cmd, log, *args, **kwargs):
            log.write_bytes(b"partial")
            raise subprocess.TimeoutExpired(cmd, app.IDLE_LIMIT)

        with patch.object(app, "run_guest", timeout):
            with self.assertRaisesRegex(RuntimeError, r"no progress for 60 minutes during warm\.log.*--prepare"):
                app.warm(self.slot, "test.iso", "clang++", "auto")
        self.assertEqual((self.slot / "warm.log").read_bytes(), b"partial")
        self.assertFalse((self.slot / "ready.json").exists())

    def test_repack_reuses_code_but_a_source_change_invalidates_it(self):
        archive = self.slot / "runtime.zip"

        def revision(compression, names):
            with zipfile.ZipFile(archive, "w", compression=compression) as bundle:
                for name, value in names:
                    bundle.writestr(name, value)
            with patch.object(app.backend, "BUNDLE", archive):
                return app.backend.revision()

        sources = [("runtime/src/kernel.cpp", "a"), ("host/window.cpp", "b")]
        before = revision(zipfile.ZIP_STORED, sources)
        self.assertEqual(before, revision(zipfile.ZIP_DEFLATED, reversed(sources)))
        self.assertNotEqual(before, revision(zipfile.ZIP_STORED, [sources[0], ("host/window.cpp", "c")]))
        self.assertNotEqual(before, revision(zipfile.ZIP_STORED, [sources[0], ("host/other.cpp", "b")]))

    def test_partial_receipt_cannot_hide_a_lost_unit(self):
        receipt = self.slot / "ready.json"
        data = json.loads(receipt.read_text())
        del data["game/generated/" + self.unit.name]
        self.unit.unlink()
        receipt.write_text(json.dumps(data))
        self.assertFalse(app.valid(self.slot))

    def test_bad_download_never_replaces_cache_and_retry_recovers(self):
        sdk = self.slot / "sdk.zip"
        sdk.write_bytes(b"partial")
        expected = app.fingerprint(self.unit)

        def download(command, check):
            Path(command[command.index("-o") + 1]).write_bytes(payload)

        with patch.object(app.backend.subprocess, "run", side_effect=download) as curl:
            payload = b"bad response"
            with self.assertRaisesRegex(RuntimeError, "SHA-256"):
                app.backend.fetch(self.slot, sdk.name, "test", expected)
            self.assertEqual(sdk.read_bytes(), b"partial")
            payload = self.unit.read_bytes()
            for _ in range(2):
                self.assertEqual(app.backend.fetch(self.slot, sdk.name, "test", expected).read_bytes(), payload)
            self.assertEqual(curl.call_count, 2)

    def test_second_process_waits_and_abandoned_lock_recovers(self):
        code = ("from tools.desktop import locked, Path, sys\n"
                "print('ready', flush=True)\n"
                "with locked(Path(sys.argv[1])): print('entered', flush=True)")
        def child():
            return subprocess.Popen([sys.executable, "-B", "-c", code, str(self.slot)],
                                    stdout=subprocess.PIPE, text=True)
        with app.locked(self.slot):
            with child() as proc:
                try:
                    self.assertEqual(proc.stdout.readline().strip(), "ready")
                    with self.assertRaises(subprocess.TimeoutExpired):
                        proc.wait(timeout=0.25)
                finally:
                    proc.kill()
        with child() as proc:
            self.assertEqual(proc.communicate(timeout=90)[0], "ready\nentered\n")

        # Simulate the long Windows wait on all platforms. The owner
        # finishes Laguna after 1,204 s, then needs 2,100 s for Motegi.
        slot = self.slot / ("a" * 20)
        slot.mkdir()
        (slot / "warm.log").write_bytes(b"old")

        def compete(events, release):
            elapsed = 0

            def acquire():
                if elapsed < release:
                    raise PermissionError

            def advance(delay):
                nonlocal elapsed
                self.assertEqual(delay, 0.5)
                self.assertTrue(events, "wait continued past the last deadline")
                elapsed, name = events.pop(0)
                if name:
                    with (slot / name).open("ab") as log:
                        log.write(b"batch\n")

            with patch.object(app, "time") as clock:
                clock.monotonic.side_effect = lambda: elapsed
                clock.sleep.side_effect = advance
                app.wait_windows(self.slot, acquire)
            self.assertEqual(elapsed, release)

        compete([(1204, "motegi.log"), (1800, None), (3304, "reload.log"), (3305, None)], 3305)
        with self.assertRaises(TimeoutError):
            compete([(1800, "play.log")], 1801)
        with self.assertRaises(TimeoutError):
            compete([(1800, "warm.log"), (5400, None)], 5401)
        with self.assertRaises(TimeoutError):
            compete([(1800, "warm.log"), (5400, "motegi.log"), (9000, "reload.log"),
                     (10800, "reload.log")], 10801)

    def test_windows_waiter_recognises_unpublished_compiler_output(self):
        # A long VU compilation can update work files without completing
        # a batch. During gameplay the same cache can grow under a ready slot.
        slot = self.slot / ("b" * 20)
        work = slot / "vu/work-1/unit.o"
        work.parent.mkdir(parents=True)
        (slot / "warm.log").write_bytes(b"running")
        for ready, output in ((False, work), (False, slot / "vu" / self.lib.name),
                              (True, work), (True, slot / "vu" / self.lib.name)):
            with self.subTest(ready=ready, file=output.name), patch.object(app, "time") as clock:
                marker = slot / "ready.json"
                if ready:
                    marker.touch()
                output.write_bytes(b"old")
                stamp = output.stat().st_mtime_ns
                elapsed = 0

                def acquire():
                    if elapsed < 1801:
                        raise PermissionError

                def advance(delay):
                    nonlocal elapsed
                    if elapsed == 0:
                        output.write_bytes(b"new")
                        os.utime(output, ns=(stamp, stamp + 10_000_000_000))
                        elapsed = 1800
                    else:
                        elapsed = 1801

                clock.monotonic.side_effect = lambda: elapsed
                clock.sleep.side_effect = advance
                if ready:
                    with self.assertRaises(TimeoutError):
                        app.wait_windows(self.slot, acquire)
                    self.assertEqual(elapsed, 1800)
                else:
                    app.wait_windows(self.slot, acquire)
                    self.assertEqual(elapsed, 1801)

    def test_auto_recovery_and_manual_override(self):
        log = self.slot / "warm.log"
        log.write_text("[gpu] graphics API: Vulkan (Direct3D 12 could not be used, see above)\n")
        with patch.object(app.os, "name", "nt"):
            app.remember_api(self.slot, log, "auto")
        self.assertEqual(app.environment(self.slot, "clang++", "auto")["PS2_GPU_BACKEND"], "vulkan")
        self.assertEqual(app.environment(self.slot, "clang++", "dx12")["PS2_GPU_BACKEND"], "dx12")
        self.assertNotIn("PS2_GPU_BACKEND", app.environment(self.slot, "clang++", "software"))
        with patch.object(app.os, "name", "nt"):
            log.write_text("[gpu] graphics API: Direct3D 12 (Vulkan could not be used, see above)\n")
            app.remember_api(self.slot, log, "dx12")
            self.assertEqual((self.slot / "api.txt").read_text(), "vulkan")
            app.remember_api(self.slot, log, "auto")
            self.assertEqual((self.slot / "api.txt").read_text(), "dx12")
            log.write_text("[gs] WebGPU unavailable, using the software renderer\n")
            app.remember_api(self.slot, log, "auto")
            self.assertFalse((self.slot / "api.txt").exists())

    def test_device_loss_requires_specific_error_and_successful_retry(self):
        log = self.slot / "session.log"
        preference = self.slot / "api.txt"
        pending = self.slot / "api-retry.txt"
        preference.write_text("vulkan")
        prefix = ("[gpu] graphics API: Vulkan (the default on Windows)\n"
                  "Error in wgpuSurfaceGetCurrentTexture: Validation Error\n\nCaused by:\n  ")
        with patch.object(app.os, "name", "nt"):
            log.write_text(prefix + "Other validation failure\n")
            self.assertIsNone(app.device_loss(self.slot, log, "auto"))
            log.write_text(prefix + "Parent device is lost\n")
            self.assertIn("--api dx12", app.device_loss(self.slot, log, "vulkan"))
            self.assertFalse(pending.exists())
            self.assertEqual(preference.read_text(), "vulkan")
            self.assertIn("Auto will try dx12", app.device_loss(self.slot, log, "auto"))
            self.assertFalse(preference.exists())
            self.assertEqual(app.environment(self.slot, "clang++", "auto")["PS2_GPU_BACKEND"], "dx12")
            self.assertEqual(app.environment(self.slot, "clang++", "vulkan")["PS2_GPU_BACKEND"], "vulkan")
            log.write_text("[gpu] graphics API: Direct3D 12 (asked for by PS2_GPU_BACKEND)\n")
            app.remember_api(self.slot, log, "auto")
            self.assertFalse(preference.exists())
            with log.open("a") as out:
                out.write("[pace] 594 new pictures in 600 refreshes\n")
            app.remember_api(self.slot, log, "dx12")
            self.assertTrue(pending.exists())
            app.remember_api(self.slot, log, "auto")
            self.assertEqual(preference.read_text(), "dx12")
            self.assertFalse(pending.exists())

    def test_driver_fault_before_selection_and_during_play(self):
        log = self.slot / "session.log"
        preference = self.slot / "api.txt"
        pending = self.slot / "api-retry.txt"
        fault = "[crash] at: nvwgf2umx.dll+0x80EC56\n"
        early = fault + "[crash] game: not started yet\n"
        late = "[gpu] graphics API: Direct3D 12 (the default on Windows)\n" + fault
        with patch.object(app.os, "name", "nt"):
            preference.write_text("dx12")
            for other in (early.replace("nvwgf2umx", "other"), "[env] PS2_GS=cpu\n" + early,
                          "[env] PS2_GPU_BACKEND=vulkan\n" + early, fault,
                          late.replace("Direct3D 12", "Vulkan"), late + "[gs] WebGPU unavailable\n"):
                log.write_text(other)
                self.assertIsNone(app.device_loss(self.slot, log, "auto", 0xC0000005))
            for text in (early, late):
                log.write_text(text)
                self.assertIsNone(app.device_loss(self.slot, log, "auto", 1))
                self.assertIsNone(app.device_loss(self.slot, log, "software", 0xC0000005))
                self.assertIn("--api vulkan", app.device_loss(self.slot, log, "dx12", 0xC0000005))
                self.assertEqual(preference.read_text(), "dx12")
                self.assertFalse(pending.exists())
                self.assertIn("Auto will try vulkan", app.device_loss(self.slot, log, "auto", -1073741819))
                self.assertFalse(preference.exists())
                self.assertEqual(pending.read_text(), "vulkan")
                self.assertEqual(app.environment(self.slot, "clang++", "auto")["PS2_GPU_BACKEND"], "vulkan")
                log.write_text("[gpu] graphics API: Vulkan (asked for by PS2_GPU_BACKEND)\n"
                               "[pace] 594 new pictures in 600 refreshes\n")
                app.remember_api(self.slot, log, "auto")
                self.assertEqual(preference.read_text(), "vulkan")
                preference.write_text("dx12")

    def test_auto_retries_only_before_boot_and_preserves_the_failure(self):
        log = self.slot / "session.log"
        pending = self.slot / "api-retry.txt"
        preference = self.slot / "api.txt"
        preference.write_text("dx12")
        command = ["runner", app.USA, "--memcard", "copy.ps2"]
        early = b"[crash] at: nvwgf2umx.dll+0x80EC56\r\n[crash] game: not started yet\r\n"
        ready = b"[gpu] graphics API: Vulkan (asked for by PS2_GPU_BACKEND)\n[pace] 594 new pictures\n"

        def invoke(request, first, code, second=ready, second_code=0):
            calls = []

            def child(argv, *, env, stdin, stdout, cwd, stderr):
                self.assertEqual((argv, cwd), (command, self.slot))
                self.assertEqual(env["PS2_KEYS"], "keys.ini")
                calls.append(env.get("PS2_GPU_BACKEND"))
                stdout.write(first if len(calls) == 1 else second)
                return subprocess.CompletedProcess(argv, code if len(calls) == 1 else second_code)

            settings = dict(app.environment(self.slot, "clang++", request), PS2_KEYS="keys.ini")
            with patch.object(app.os, "name", "nt"), patch.object(app.subprocess, "run", child):
                result = app.run_guest(self.slot, command, log, request, settings, self.slot)
            return result.returncode, calls

        for request, text, code in [
                ("dx12", early, 0xC0000005), ("software", early, 0xC0000005),
                ("auto", early, 1), ("auto", early, 0),
                ("auto", early.replace(b"nvwgf2umx", b"unrelated"), 0xC0000005),
                ("auto", early.replace(b"not started yet", b"frame 5"), 0xC0000005),
                *(("auto", marker + b"\n" + early, 0xC0000005) for marker in
                  (b"[mc] card in slot 1", b"[state] loaded frame 360", b"[pace] 12 new pictures",
                   b"[ee] stopped", b"[crash] game: frame 5", b"[gpu] graphics API: Vulkan (default)"))]:
            with self.subTest(request=request, text=text, code=code):
                result, calls = invoke(request, text, code)
                self.assertEqual((result, len(calls), log.read_bytes()), (code, 1, text))
                self.assertFalse(pending.exists())
        self.assertEqual(invoke("auto", early, -1073741819, early, 7), (7, ["dx12", "vulkan"]))
        self.assertEqual(pending.read_text(), "vulkan")
        self.assertEqual(preference.read_text(), "dx12")
        self.assertEqual(invoke("auto", early, 0xC0000005), (0xC0000005, ["vulkan"]))
        pending.unlink()
        selected = b"[gpu] graphics API: Direct3D 12 (default)\n" + early
        self.assertEqual(invoke("auto", selected, 0xC0000005), (0, ["dx12", "vulkan"]))
        self.assertCountEqual([p.read_bytes() for p in self.slot.glob("session-dx12-*.txt")], [early, selected])
        self.assertEqual(log.read_bytes(), ready)
        with patch.object(app.os, "name", "nt"):
            app.remember_api(self.slot, log, "auto")
        self.assertEqual(preference.read_text(), "vulkan")
        self.assertFalse(pending.exists())

    def test_region_specific_receipt_and_ambiguous_folder(self):
        game = self.slot / "game"
        (game / app.USA).rename(game / app.EUROPE)
        self.assertFalse(app.valid(self.slot))
        app.publish(self.slot)
        self.assertTrue(app.valid(self.slot))
        (game / app.USA).write_bytes(b"complete")
        self.assertFalse(app.valid(self.slot))
        with self.assertRaisesRegex(ValueError, "exactly one"):
            app.publish(self.slot)
