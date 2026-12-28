import tempfile
import unittest
import wave
from pathlib import Path

from tools import desktop  # make standalone imports available
from tools.check_quick_saves import verify_chip
from tools.field_audio import active_tail, check_span, field_offsets, resume_tail


def recording(pal, start=0, stop=600):
    # 32-frame batches. Vary phase and leave the first eight fields empty.
    def batches(frame):
        return max(0, ((frame - 8) * (4800 if pal else 4004) + 71) // 160)

    fields = {}
    for frame in range(start+1, stop+1):
        n = batches(frame) - batches(frame - 1)
        sound = frame.to_bytes(4, "little") * (32*n)
        events = f"1 32 0 {frame-1}\n" * n + f"1 100000 0 {frame}\n"
        fields[frame] = (sound, events)
    return fields


def play(fields, order):
    audio, log = zip(*(fields[n] for n in order))
    return b"".join(audio), "".join(log)


def write(folder, sound, log=None):
    folder.mkdir(exist_ok=True)
    with wave.open(str(folder / "chip.wav"), "wb") as w:
        w.setparams((2, 2, 48000, 0, "NONE", ""))
        w.writeframes(sound)
    if log is not None:
        (folder / "pushes.txt").write_text(log)


class FieldAudio(unittest.TestCase):
    def test_quick(self):
        for pal, save in ((False, 300), (True, 360)):
            with self.subTest(pal=pal), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                fields = recording(pal)
                sound, rows = play(fields, fields)
                for action in ("save", "rollback"):
                    write(root / action, sound, rows)
                    verify_chip(root / action, action, save, pal)
                tail, _ = play(fields, range(save+1, 601))
                write(root / "load", tail)
                verify_chip(root / "load", "load", save, pal)
                if not pal:
                    write(root / "load", sound[-4*800*(600-save):])
                    with self.assertRaises(ValueError):
                        verify_chip(root / "load", "load", save, pal)
                audio, rows = play(fields, [*range(1, 481), *range(save+1, 601)])
                for action in ("rewind", "threaded"):
                    write(root / action, audio, rows)
                    verify_chip(root / action, action, save, pal)
                    damaged = rows.replace("1 100000 0 480\n", "", 1)
                    write(root / action, audio, damaged)
                    with self.assertRaises(ValueError):
                        verify_chip(root / action, action, save, pal)
                    write(root / action, bytes(128) + audio[128:], rows)
                    with self.assertRaises(ValueError):
                        verify_chip(root / action, action, save, pal)

    def test_headless_boundaries(self):
        for first, pal in ((4050, False), (4290, True)):
            save, load, last = first+120, first+180, first+240
            fields = recording(pal, first, last)
            continuous, rows = play(fields, fields)
            offsets = field_offsets(rows.splitlines(), continuous, first=first, last=last)
            prefix, _ = play(fields, range(first+1, load+1))
            tail, _ = play(fields, range(save+1, last+1))
            args = dict(first=first, save=save, load=load, last=last, pal=pal)
            self.assertEqual(active_tail(continuous, offsets, start=save, last=last, pal=pal), tail)
            self.assertEqual(resume_tail(prefix+tail, prefix, **args), tail)
            for bad in (prefix[::-1], bytes(len(prefix)), prefix[:-256], prefix[:-1]):
                with self.assertRaises(ValueError):
                    resume_tail(bad+tail if not any(bad) else prefix+tail, bad, **args)
            with self.assertRaises(ValueError):
                check_span(tail, first=save, last=last, pal=not pal)

    def test_clock_and_trace(self):
        fields = recording(False)
        sound, rows = play(fields, fields)
        for bad in (rows[:-20], rows + rows, rows.replace("1 32", "nan 32", 1),
                    rows.replace("1 32", "1 64", 1), rows.replace("1 32 0", "1 32 -1", 1)):
            with self.assertRaises(ValueError):
                field_offsets(bad.splitlines(), sound, first=0, last=600)
        offsets = field_offsets(rows.splitlines(), sound, first=0, last=600)
        offsets[452] += 256
        with self.assertRaises(ValueError):
            active_tail(sound, offsets, start=300, last=600, pal=False)
