import tempfile
import unittest
from pathlib import Path

from tools.probe import verify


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

    def test_reference_detects_one_changed_pixel(self):
        verify(self.folder, 60)
        reference = self.folder / "baseline"
        (self.folder / "SHA256SUMS").rename(reference)
        self.picture.write_bytes(self.picture.read_bytes()[:-1] + b"\xfe")
        with self.assertRaisesRegex(RuntimeError, "frame_00060"):
            verify(self.folder, 60, reference)

    def test_truncated_or_flat_video_does_not_pass(self):
        for pixels in (b"\x00\x01", b"\x00\x77\x99" * 2):
            with self.subTest(pixels=pixels):
                self.picture.write_bytes(b"P6\n2 1\n255\n" + pixels)
                with self.assertRaises(RuntimeError):
                    verify(self.folder, 60)
