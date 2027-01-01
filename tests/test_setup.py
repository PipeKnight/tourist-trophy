import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import time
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

        for name in ("warm.log", "motegi.log", "programs.log", "reload.log"):
            (self.slot / name).write_text(name)
        with tempfile.TemporaryDirectory() as tmp, patch.object(check_upgrade, "verify_preparation") as check:
            slot = Path(tmp).resolve() / "copy"
            shutil.copytree(self.slot, slot)
            check_upgrade.verify_copy(slot, self.slot)
            check.assert_called_once_with(self.slot.resolve())
            with self.assertRaisesRegex(RuntimeError, "separate"):
                check_upgrade.verify_copy(slot, slot)
            for name in ("warm.log", "motegi.log", "programs.log", "reload.log", "ready.json"):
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

            def guest(slot, cmd, log, requested, env, cwd, look):
                frames = int(cmd[cmd.index("--frames") + 1])
                self.assertEqual(env["PS2_VU_LIVE_JOBS"], "1" if program == app.USA else "6")
                calls.append(frames)
                log.write_text(f"[ee] stopped after {frames} frames, 123 cycles: frame limit reached\n")
                return subprocess.CompletedProcess(cmd, 0)

            with (patch.object(app, "run_guest", guest),
                  patch.object(app, "check_compiler", side_effect=[(1, None), (1, None), (5, None), (0, None)])):
                app.warm(self.slot, "test.iso", "clang++", "software", 1 if program == app.USA else 6)
            self.assertEqual(calls, [5100 if program == app.EUROPE else 4500, 6900, 1, 1])
            self.assertFalse((self.slot / "ready.json").exists())

    def test_fatal_halt_blocks_each_preparation_route_before_remembering_api(self):
        (self.slot / "ready.json").unlink()
        for failed in ("warm.log", "motegi.log", "programs.log", "reload.log"):
            def guest(slot, cmd, log, requested, env, cwd, look):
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
            with patch.object(app.subprocess, "Popen") as popen, patch.object(app, "time") as time, \
                    patch.object(app.together, "end") as end:
                time.monotonic.side_effect = lambda: clock[0]
                child = popen.return_value
                child.poll.side_effect = lambda: 0 if finish is not None and clock[0] >= finish * 60 else None

                def wait(timeout=None):
                    if timeout is None:
                        return 0  # the part was ended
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
                    return app.run_guest(self.slot, ["runner"], log, "software", {}, self.slot, look=lambda: None), clock[0]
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

    def test_pictures_count_as_progress(self):
        # Under Wine on a busy computer, 1 January 2027: 3,800 pictures of the race in Motegi took an hour. No program was
        # missing any more, so the log stayed as it was, and the setup gave up at picture 5,800 of 6,900.
        for last, finish in ((6900, 7300), (5800, None)):
            now = 0
            log = self.slot / "motegi.log"
            log.write_bytes(b"all programs are there\n")

            def wait(timeout):
                nonlocal now
                now += timeout
                if now > 20000:
                    self.fail("A race that stands still kept the setup alive")
                if now == finish:
                    return 0
                raise subprocess.TimeoutExpired(["runner"], timeout)

            child = SimpleNamespace(args=["runner"], wait=wait)
            with self.subTest(last=last), patch.object(app, "time") as clock:
                clock.monotonic.side_effect = lambda: now
                reached = lambda: min(now // 100 * 100, last)
                if finish:
                    self.assertEqual(app.wait_preparation(child, log, self.slot / "vu", reached), 0)
                else:
                    with self.assertRaises(subprocess.TimeoutExpired):
                        app.wait_preparation(child, log, self.slot / "vu", reached)
                    self.assertEqual(now, last + 3600)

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
                    self.assertEqual(app.wait_preparation(child, log, self.slot / "vu", lambda: None), 0)
                    self.assertEqual(now, finish)
                else:
                    with self.assertRaises(subprocess.TimeoutExpired):
                        app.wait_preparation(child, log, self.slot / "vu", lambda: None)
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

        def download(command):
            Path(command[command.index("-o") + 1]).write_bytes(payload)

        with patch.object(app.backend.together, "run", side_effect=download) as curl:
            payload = b"bad response"
            with self.assertRaisesRegex(RuntimeError, "SHA-256"):
                app.backend.fetch(self.slot, sdk.name, "test", expected)
            self.assertEqual(sdk.read_bytes(), b"partial")
            payload = self.unit.read_bytes()
            for _ in range(2):
                self.assertEqual(app.backend.fetch(self.slot, sdk.name, "test", expected).read_bytes(), payload)
            self.assertEqual(curl.call_count, 2)

    def test_second_start_waits_for_a_setup_but_not_for_a_game(self):
        hold = ("from tools.desktop import locked, Path, sys\n"
                "with locked(Path(sys.argv[1])) as playing:\n"
                " playing() if sys.argv[2] == 'game' else None\n"
                " print('up', flush=True)\n sys.stdin.read()")
        def child(kind):
            return subprocess.Popen([sys.executable, "-B", "-c", hold, str(self.slot), kind],
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        with child("game") as game:
            self.assertEqual(game.stdout.readline(), "up\n")
            with self.assertRaisesRegex(app.AlreadyRunning, "already running"), app.locked(self.slot):
                pass
            game.kill()
        # The killed one leaves its note behind. That must not refuse the next start, and a setup is waited for.
        self.assertEqual((self.slot / "holder.txt").read_text(), "game")
        with child("setup") as other:
            self.assertEqual(other.stdout.readline(), "up\n")
            with child("setup") as second:
                self.assertRegex(second.stdout.readline(), "^progress 0.00 Another .* waiting for it\n$")
                other.stdin.close()
                self.assertEqual(second.stdout.readline(), "up\n")
                second.stdin.close()
        self.assertFalse((self.slot / "holder.txt").exists())

    def test_picture_format_changes_only_the_known_programs(self):
        fmt = app.picture_format
        for name in (app.USA, app.EUROPE):
            places = {address - fmt.LOADED + fmt.IN_FILE: change for address, change in fmt.PLACES[name].items()}
            game = bytearray(max(places) + 4)
            self.assertEqual(fmt.changed(name, bytes(game)), game)  # another program under the same name
            self.assertEqual(fmt.changed(name, bytes(800)), bytes(800))
            for place, (old, _) in places.items():
                struct.pack_into("<I", game, place, old)
            result = fmt.changed(name, bytes(game))
            self.assertEqual({place: struct.unpack_from("<I", result, place)[0] for place in places}, {place: new for place, (_, new) in places.items()})
            struct.pack_into("<I", game, max(places), 0)
            with self.assertRaisesRegex(RuntimeError, "not the program I know"):
                fmt.changed(name, bytes(game))
        self.assertEqual(fmt.changed("other", b"x"), b"x")

    def test_second_start_ends_with_a_message(self):
        with patch.object(app, "main", side_effect=app.AlreadyRunning):
            source = Path(app.__file__).read_text(encoding="utf-8")
            tail = compile(source[source.index('if __name__ == "__main__"'):], "tail", "exec")
            with self.assertRaises(SystemExit) as stop, contextlib.redirect_stderr(io.StringIO()) as said:
                exec(tail, dict(vars(app), __name__="__main__"))
        self.assertEqual((stop.exception.code, said.getvalue()),
                         (3, "Tourist Trophy: The game is already running. Close it before you start it again.\n"))

    def test_a_game_without_its_start_program_keeps_its_card(self):
        card = self.slot / "TouristTrophy.ps2"
        self.assertFalse(app.card_in_use(card))
        Path(f"{card}.lock").touch()  # a crash left it behind
        self.assertFalse(app.card_in_use(card))
        if os.name == "nt":  # what Windows says while the game holds the file
            with patch("builtins.open", side_effect=PermissionError(13, "Permission denied")):
                self.assertTrue(app.card_in_use(card))
        else:
            import fcntl
            with open(f"{card}.lock", "w") as game:
                fcntl.flock(game, fcntl.LOCK_EX)
                self.assertTrue(app.card_in_use(card))
            self.assertFalse(app.card_in_use(card))

    def test_the_build_shows_its_steps(self):
        lines = ("[0/2] Re-checking globbed directories...", "[1/300] a", "[2/300] b", "[3/300] c", "a warning", "[300/300] d")
        with contextlib.redirect_stdout(io.StringIO()) as said:
            app.follow([sys.executable, "-c", f"print(*{lines!r}, sep='\\n')"], 0.06, 0.52, "Compiling the game")
        self.assertEqual(said.getvalue().splitlines(), [
            lines[0], "progress 0.07 Compiling the game, 3 of 300", "a warning", "progress 0.58 Compiling the game, 300 of 300"])
        with self.assertRaises(subprocess.CalledProcessError):
            app.follow([sys.executable, "-c", "raise SystemExit(1)"], 0, 1, "Compiling the game")

    def test_vector_programs_and_pictures_are_counted(self):
        work = self.slot / "vu/work-1/src"
        work.mkdir(parents=True)
        code = "static void helper(Vu0Regs &r, std::uint8_t *mem) {\nvoid p1(Vu0Regs &r, std::uint8_t *mem) {\n}\n"
        for name in ("vu1_0", "vu1_1"):
            (work / f"{name}.cpp").write_text(code)
        (work / "vu1_0.o").touch()
        known, log = {}, "[vu-live] 12 new vector programs compiled in 3.1 s\n"
        self.assertEqual(app.programs_made(self.slot / "vu", log, known), 13)
        (work / "vu1_0.cpp").unlink()  # each file is read once
        self.assertEqual(app.programs_made(self.slot / "vu", log, known), 13)
        for number in (100, 200, 300):
            (work / f"frame_{number:05d}.ppm").touch()
        self.assertEqual(app.picture_reached(work), 300)
        self.assertEqual([p.name for p in work.glob("*.ppm")], ["frame_00300.ppm"])

    def test_a_closed_setup_leaves_nothing_behind(self):
        part = ("import subprocess,sys,time;subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)'],"
                f"start_new_session={os.name != 'nt'},stdout=subprocess.DEVNULL)\n"
                "while True: print('line',flush=True);time.sleep(0.01)")  # as Ninja with a compiler of its own process group
        setup = (f"import subprocess,sys;sys.path.insert(0,{str(Path(app.__file__).parent)!r});import together\n"
                 f"with together.started([sys.executable,'-c',{part!r}],stdout=subprocess.PIPE) as p:\n for line in p.stdout: print('up',flush=True)")
        with subprocess.Popen([sys.executable, "-c", setup], stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL) as process:
            self.assertEqual(process.stdout.readline().strip(), b"up")
            process.kill()
            start = time.monotonic()
            process.stderr.read()  # ends when the last program that holds the pipe is gone
            self.assertLess(time.monotonic() - start, 20)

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
