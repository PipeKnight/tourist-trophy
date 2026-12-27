import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from tools import desktop as app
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

    def test_longer_setup_route_uses_bounded_measured_deadline(self):
        (self.slot / "ready.json").unlink()
        for program, elapsed, limit in ((app.USA, 120, 1800), (app.USA, 1204, 3600),
                                        (app.EUROPE, 1020, 2760)):
            if program != app.USA:
                (self.slot / "game" / app.USA).rename(self.slot / "game" / program)
            calls = []

            def guest(slot, cmd, log, requested, env, cwd, timeout):
                frames = int(cmd[cmd.index("--frames") + 1])
                calls.append((frames, timeout))
                if frames == 6900 and timeout < 2100 and elapsed == 1204:
                    raise subprocess.TimeoutExpired(cmd, timeout)
                log.write_text(f"[ee] stopped after {frames} frames, 123 cycles: frame limit reached\n")
                return subprocess.CompletedProcess(cmd, 0)

            with (patch.object(app, "run_guest", guest), patch.object(app, "time") as clock,
                  patch.object(app, "check_compiler", side_effect=[(1, None), (1, None), (0, None)])):
                clock.monotonic.side_effect = [0, elapsed]
                app.warm(self.slot, "test.iso", "clang++", "software")
            self.assertEqual(calls, [(5100 if program == app.EUROPE else 4500, 1800), (6900, limit), (1, 1800)])
            self.assertFalse((self.slot / "ready.json").exists())

    def test_only_recent_finished_batches_extend_first_track_once(self):
        log = self.slot / "warm.log"
        line = b"[vu-live +1733.9s] 4 new vector programs compiled in 75.1 s (4 with jump targets), switched in\r\n"

        def launch(text, finish, *, extend):
            with patch.object(app.subprocess, "Popen") as popen:
                child = popen.return_value.__enter__.return_value

                def wait(timeout):
                    self.assertEqual(timeout, 1800)
                    if child.wait.call_count == 1:
                        log.write_bytes(text)
                    elif finish:
                        return 0
                    raise subprocess.TimeoutExpired(["runner"], timeout)

                child.wait.side_effect = wait
                try:
                    return app.run_guest(self.slot, ["runner"], log, "software", {}, self.slot, timeout=1800)
                finally:
                    popen.assert_called_once()
                    self.assertEqual(child.wait.call_count, 2 if extend else 1)
                    self.assertEqual(child.kill.call_count, int(not finish))
                    self.assertEqual(log.read_bytes(), text)

        for text in (line, line.replace(b"1733.9", b"1200.0"),
                     line.replace(b"1733.9", b"1800.0").replace(b"\r\n", b"\n")):
            with self.subTest(text=text):
                self.assertEqual(launch(text, True, extend=True).returncode, 0)
        with self.assertRaises(subprocess.TimeoutExpired) as failure:
            launch(line, False, extend=True)
        self.assertEqual(failure.exception.timeout, 3600)
        for text in (b"", line[:-2], line.replace(b"1733.9", b"1199.9"),
                     line.replace(b"1733.9", b"1800.1"), line.replace(b"switched in", b"failed"),
                     line.replace(b"75.1 s", b"error"), line.replace(b"4 new", b"0 new")):
            with self.subTest(text=text), self.assertRaises(subprocess.TimeoutExpired) as failure:
                launch(text, False, extend=False)
            self.assertEqual(failure.exception.timeout, 1800)

    def test_only_first_track_can_use_grace_period(self):
        for name in ("motegi.log", "reload.log"):
            log = self.slot / name
            with patch.object(app.subprocess, "run") as launch:
                launch.return_value = subprocess.CompletedProcess(["runner"], 0)
                app.run_guest(self.slot, ["runner"], log, "software", {}, self.slot, timeout=1800)
                launch.assert_called_once()
                self.assertEqual(launch.call_args.kwargs["timeout"], 1800)

    def test_setup_timeout_keeps_the_log_and_does_not_publish(self):
        (self.slot / "ready.json").unlink()

        def timeout(slot, cmd, log, *args, **kwargs):
            log.write_bytes(b"partial")
            raise subprocess.TimeoutExpired(cmd, kwargs["timeout"])

        with patch.object(app, "run_guest", timeout):
            with self.assertRaisesRegex(RuntimeError, r"1800 seconds during warm\.log.*--prepare"):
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

            def child(argv, *, env, stdout, cwd, timeout, stderr):
                self.assertEqual((argv, cwd, timeout), (command, self.slot, 1800))
                self.assertEqual(env["PS2_KEYS"], "keys.ini")
                calls.append(env.get("PS2_GPU_BACKEND"))
                stdout.write(first if len(calls) == 1 else second)
                return subprocess.CompletedProcess(argv, code if len(calls) == 1 else second_code)

            settings = dict(app.environment(self.slot, "clang++", request), PS2_KEYS="keys.ini")
            with patch.object(app.os, "name", "nt"), patch.object(app.subprocess, "run", child):
                result = app.run_guest(self.slot, command, log, request, settings, self.slot, timeout=1800)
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
