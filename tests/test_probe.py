import tempfile
import unittest
from pathlib import Path

from tools.probe import LIB, check_capture_times, check_compiler, verify


class BootChecks(unittest.TestCase):
    def setUp(self):
        private = tempfile.TemporaryDirectory()
        self.addCleanup(private.cleanup)
        self.folder = Path(private.name)
        self.log = self.folder / "boot.log"
        self.log.write_bytes(b"[ee] stopped after 60 frames, 294912000 cycles: frame limit reached\r\n")
        self.picture = self.folder / "frame_00060.ppm"
        self.picture.write_bytes(b"P6\n2 1\n255\n\x00\x00\x00\xff\xff\xff")

    def test_completed_run_records_captures(self):
        verify(self.folder, 60)
        self.assertIn(self.picture.name, (self.folder / "SHA256SUMS").read_text())
        first = "[capture] frame 480 us since main: begin 20 display 51 open 51 write 53 close 54\r\n"
        second = "[capture] frame 360 us since main: begin 60 display 70 open 71 write 72 close 73\n"
        check_capture_times(first + second, [480, 360])
        check_capture_times("", [])
        for bad in (first, second + first, first * 2, first + second.replace("begin 60", "begin 53"),
                    first + second.replace("open 71", "open 73"), first + second[:-2],
                    first + second + "[capture] Failed to write /frame_00420.ppm\n"):
            with self.subTest(trace=bad), self.assertRaises(RuntimeError):
                check_capture_times(bad, [480, 360])

    def test_zero_exit_with_dispatch_halt_does_not_pass(self):
        self.log.write_bytes(b"[ee] stopped after 60 frames, 294912000 cycles: missing code at 0x00202FB0\n")
        with self.assertRaisesRegex(RuntimeError, "halt"):
            verify(self.folder, 60)

    def test_only_one_frame_limit_report_without_prior_failure(self):
        stop = self.log.read_bytes()
        normal = b"[ee] halted: frame limit reached\r\n"
        self.log.write_bytes(b"[run] name \xff\r\n" + normal + stop)
        verify(self.folder, 60, captures=False)
        for bad in (stop * 2, stop + b"[ee] stopped after ?", b"prefix " + stop,
                    b"[ee] halted: missing code at 0x00000000\n" + normal + stop,
                    stop + b"[ee] halted: deadlock\n", stop.replace(b"reached", b"reached?")):
            self.log.write_bytes(bad)
            with self.subTest(log=bad), self.assertRaises(RuntimeError):
                verify(self.folder, 60)
            self.assertFalse((self.folder / "SHA256SUMS").exists())

    def test_replay_halt_requires_explicit_mode_and_one_complete_chain(self):
        chain = b"[replay] same to the end: frames 4050 to 4590, 36 checkpoints all equal\r\n"
        end = (b"[ee] halted: the replay is over\r\n"
               b"[ee] stopped after 4590 frames, 22560842075 cycles: frame limit reached\r\n")
        self.log.write_bytes(chain + end)
        verify(self.folder, 4590, captures=False, replay=True)
        with self.assertRaisesRegex(RuntimeError, "EE halt"):
            verify(self.folder, 4590, captures=False)
        for bad in (b"", chain * 2, chain.replace(b"36", b"35"), chain.replace(b"4590", b"4589"),
                    chain + b"[ee] halted: missing code\n"):
            self.log.write_bytes(bad + end)
            with self.subTest(chain=bad), self.assertRaises(RuntimeError):
                verify(self.folder, 4590, captures=False, replay=True)

    def test_misses_are_independent_of_reported_halt(self):
        (self.folder / "misses.txt").write_text("0x00202FB0\n")
        with self.assertRaisesRegex(RuntimeError, "Missing EE"):
            verify(self.folder, 60)

    def test_completed_frame_budget_with_pending_compilation(self):
        with self.log.open("ab") as log:
            log.write(b"[vu-live] setup did not finish compiling the queued programs\n")
        with self.assertRaisesRegex(RuntimeError, "background compilation"):
            verify(self.folder, 60, captures=False)

    def test_partial_vector_cache_cannot_pass_as_warm(self):
        for name in ("first", "last"):
            (self.folder / f"12345678-{name}{LIB}").write_bytes(b"library")
        cold = ("[vu-live +1.0s] 2 new vector programs compiled in 0.9 s, switched in\n"
                "[vu-live +3.0s] 3 new vector programs compiled in 2.0 s, switched in\n")
        programs, _ = check_compiler(cold, self.folder, True)
        with self.assertRaisesRegex(RuntimeError, "incomplete vector compilation"):
            check_compiler(cold[:-6], self.folder, True)
        for count, files in ((4, 2), (5, 1)):
            with self.subTest(count=count, files=files), self.assertRaises(RuntimeError):
                check_compiler(f"[vu-live +0.0s] loaded {count} compiled vector programs from {files} files in vu\n",
                               self.folder, False, programs)

    def test_completed_batches_and_single_reload(self):
        (self.folder / f"12345678-vector{LIB}").write_bytes(b"library")
        line = ("[vu-live +1733.9s] 4 new vector programs compiled in 75.1 s "
                "(4 with jump targets; generate 1.1, compile 71.2, link 2.6), switched in\r\n")
        self.assertEqual(check_compiler(line, self.folder, True), (4, 1733.9))
        for bad in (line.replace("75.1 s", "error"), line.replace("1733.9", "1.2.3"),
                    line.replace("4 new", "0 new"), line[:-1], line + line,
                    line.replace("link 2.6", "link failed")):
            with self.subTest(bad=bad), self.assertRaisesRegex(RuntimeError, "incomplete vector compilation"):
                check_compiler(bad, self.folder, True)
        loaded = "[vu-live +0.0s] loaded 4 compiled vector programs from 1 files in vu\r\n"
        self.assertEqual(check_compiler(loaded, self.folder, False, 4), (0, None))
        for bad in (loaded + loaded, loaded + loaded.replace("4 compiled", "2 compiled"),
                    loaded[:-1], loaded.replace("in vu", "in "), loaded.replace("in vu", "in   ")):
            with self.subTest(bad=bad), self.assertRaisesRegex(RuntimeError, "cache load report"):
                check_compiler(bad, self.folder, False, 4)
        # A work folder that Windows did not let go of, beside its finished library, and one of a batch that never ended.
        (self.folder / "work-vector/src").mkdir(parents=True)
        self.assertEqual(check_compiler(line, self.folder, True), (4, 1733.9))
        self.assertEqual(check_compiler(loaded, self.folder, False, 4), (0, None))
        (self.folder / "work-other").mkdir()
        with self.assertRaisesRegex(RuntimeError, "Incomplete vector cache"):
            check_compiler(line, self.folder, True)
        (self.folder / "work-other").rmdir()
        for name in (f"12345678-folder{LIB}", f"badstamp-batch{LIB}"):
            entry = self.folder / name
            if "folder" in name:
                entry.mkdir()
            else:
                entry.write_bytes(b"not a VU library")
            with self.assertRaisesRegex(RuntimeError, "Incomplete vector cache"):
                check_compiler(loaded.replace("1 files", "2 files"), self.folder, False, 4)
            if entry.is_dir():
                entry.rmdir()
            else:
                entry.unlink()

    def test_reference_detects_one_changed_pixel(self):
        verify(self.folder, 60)
        reference = self.folder / "baseline"
        (self.folder / "SHA256SUMS").rename(reference)
        self.picture.write_bytes(self.picture.read_bytes()[:-1] + b"\xfe")
        with self.assertRaisesRegex(RuntimeError, "frame_00060"):
            verify(self.folder, 60, reference)

    def test_second_track_must_reuse_the_first_and_complete_every_new_batch(self):
        first = self.folder / f"12345678-first{LIB}"
        second = self.folder / f"12345678-second{LIB}"
        first.write_bytes(b"first")
        previous = {first}
        second.write_bytes(b"second")
        loaded = "[vu-live +0.0s] loaded 69 compiled vector programs from 1 files in vu\n"
        added = "[vu-live +3.0s] 6 new vector programs compiled in 2.0 s, switched in\n"
        count, _ = check_compiler(loaded + added, self.folder, False, 69, expanding_from=previous)
        self.assertEqual(count, 6)
        worker = "[vu-live +0.0s] compiling vector programs the build does not know with clang++, into vu\r\n"
        check_compiler(loaded + worker + added, self.folder, False, 69, expanding_from=previous)
        for bad in (added + loaded, worker + loaded + added, loaded + added + worker,
                    loaded + worker + worker + added, loaded + worker.replace("+0.0s", "+x") + added,
                    loaded + worker.replace("into vu", "into other/vu") + added):
            with self.subTest(bad=bad), self.assertRaisesRegex(RuntimeError, "preceded|directories|worker"):
                check_compiler(bad, self.folder, False, 69, expanding_from=previous)
        with self.assertRaises(RuntimeError):
            check_compiler(loaded, self.folder, False, 69, expanding_from=previous)
        with self.assertRaises(RuntimeError):
            check_compiler(loaded + added, self.folder, False, 69)
        first.rename(first.with_name(f"12345678-other{LIB}"))
        with self.assertRaises(RuntimeError):
            check_compiler(loaded + added, self.folder, False, 69, expanding_from=previous)

    def test_truncated_or_flat_video_does_not_pass(self):
        for pixels in (b"\x00\x01", b"\x00\x77\x99" * 2):
            with self.subTest(pixels=pixels):
                self.picture.write_bytes(b"P6\n2 1\n255\n" + pixels)
                with self.assertRaises(RuntimeError):
                    verify(self.folder, 60)
