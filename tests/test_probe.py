import tempfile
import unittest
from pathlib import Path

from tools.probe import LIB, check_compiler, verify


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

    def test_zero_exit_with_dispatch_halt_does_not_pass(self):
        self.log.write_bytes(b"[ee] stopped after 60 frames, 294912000 cycles: missing code at 0x00202FB0\n")
        with self.assertRaisesRegex(RuntimeError, "halt"):
            verify(self.folder, 60)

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
