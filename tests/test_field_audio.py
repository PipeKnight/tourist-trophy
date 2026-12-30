import hashlib
import json
import random
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from tools import desktop  # make standalone imports available
from tools import check_movie
from tools import check_audio_resume, check_race_audio
from tools.check_video import check_gain, menu_audio
from tools.routes import verify_music
from tools.retail_clocks import V13_CYCLES, check_cycles
from tools.check_quick_saves import verify_chip
from tools.field_audio import active_tail, check_span, field_offsets, movie_positions, race_reference, resume_tail, verify_race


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
    def test_reference_scope(self):
        for program,old,new in ((desktop.USA,2949134438,2952069840),
                                (desktop.EUROPE,3538960588,3538945200)):
            with self.subTest(program=program), patch.dict(V13_CYCLES, {}, clear=True):
                def stop(n):
                    return f"[ee] stopped after 600 frames, {n} cycles: frame limit reached\n"
                self.assertEqual(check_cycles(stop(old),program,"card",600,release="0.1"),old)
                for n in (old,new):
                    with self.assertRaisesRegex(RuntimeError,"Unverified v13"):
                        check_cycles(stop(n),program,"card",600)
                V13_CYCLES[program,"card",600] = new
                self.assertEqual(check_cycles(stop(new),program,"card",600),new)
                for n in (old,new-1,new+1):
                    with self.assertRaisesRegex(RuntimeError,"Unexpected"):
                        check_cycles(stop(n),program,"card",600)
                other = desktop.USA if program==desktop.EUROPE else desktop.EUROPE
                for p,route in ((other,"card"),(program,"warm.log")):
                    with self.assertRaisesRegex(RuntimeError,"Unverified v13"):
                        check_cycles(stop(new),p,route,600)
                for text in (stop(new)*2, stop(new).replace("600 frames","601 frames"),
                             stop(new).replace("frame limit reached","missing entry")):
                    with self.assertRaises(ValueError):
                        check_cycles(text,program,"card",600)

    def test_laguna_workloads(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fields = recording(False, 4050, 4590)
            sound, events = play(fields, fields)
            write(root, sound, events)
            cycles = 22583334276
            log = ("[run] started with: ps2run SCUS_975.02 --ntsc --load-state checkpoint.state --no-record\n"
                   "[state] loaded frame 4050\n[pace] 540 new pictures in 540 refreshes\n"
                   f"[ee] stopped after 4590 frames, {cycles} cycles: frame limit reached\n")
            (root/"boot.log").write_text(log)
            data, offsets, actual = check_race_audio.capture(root, [])
            self.assertEqual((data.tobytes(),offsets[4590],actual), (sound,len(sound),cycles))
            with self.assertRaises(RuntimeError):
                check_race_audio.capture(root, [], release="0.1")
            with self.assertRaises(RuntimeError):
                check_race_audio.capture(root, ["4100:square:480"])
            sha = hashlib.sha256(sound).hexdigest()
            stats = dict(chip_sha256=sha, chip_s=round(len(sound)/192000,4))
            with patch.dict(check_audio_resume.V13_RIDES, {}, clear=True):
                with self.assertRaisesRegex(RuntimeError, "Unverified v13"):
                    check_audio_resume.workload(root,log,stats)
                check_audio_resume.V13_RIDES["pressure"] = (cycles,sha)
                check_audio_resume.workload(root,log,stats)
                with self.assertRaisesRegex(RuntimeError,"Different guest"):
                    check_audio_resume.workload(root,log.replace(str(cycles),"22560841697"),stats)
                with self.assertRaisesRegex(RuntimeError,"Different guest"):
                    check_audio_resume.workload(root,log,stats,reference=check_audio_resume.race_reference("pressure", 12, release="1.0"))
                for bad in (dict(stats, chip_sha256="bad"),dict(stats, chip_s=9)):
                    with self.assertRaisesRegex(RuntimeError,"Chip recording"):
                        check_audio_resume.workload(root,log,bad)

    def test_music_windows(self):
        for pal in (False, True):
            with self.subTest(pal=pal), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                fields = recording(pal, stop=4560)
                size = sum(len(sound) for sound, _ in fields.values())
                start = sum(len(fields[i][0]) for i in range(1,3361))
                quiet_end = sum(len(fields[i][0]) for i in range(1,4381)) + 192000
                events = "".join(log for _, log in fields.values())
                del fields
                # DC levels only. Make the final 32 frames of the last quiet
                # window and the boundary of the last active second observable.
                data = bytearray(size)
                data[start:start+12*192000] = b"\x00\x04\x00\x02" * (12*48000)
                write(root, data, events)
                verify_music(root,4560,pal=pal)
                data[start+11*192000:start+12*192000] = bytes(192000)
                write(root, data)
                with self.assertRaisesRegex(RuntimeError, "second 12"):
                    verify_music(root,4560,pal=pal)
                data[quiet_end-128:quiet_end] = b"\xff\x01\x00\x00"*32
                write(root, data)
                with self.assertRaisesRegex(RuntimeError, "quiet music player"):
                    verify_music(root,4560,pal=pal)

    def test_menu_audio(self):
        for pal, first in ((False,4050), (True,4290)):
            with self.subTest(pal=pal), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                fields = recording(pal, first, first+390)
                sound, events = play(fields, fields)
                for db in range(0, 15, 3):
                    gain = round(16000 * 10**(-db/20))
                    data = sound[:40000] + gain.to_bytes(2, "little")*((len(sound)-40000)//2)
                    write(root/f"headroom-{db}", data, events)
                check_gain(root, first, pal, 13)
                if not pal:
                    with self.assertRaises(RuntimeError):
                        menu_audio(root/"headroom-0", first, pal, 12)
                moved = events.replace(f"1 32 0 {first}\n", "", 1).replace(
                    f"1 32 0 {first+1}\n", f"1 32 0 {first+1}\n"*2, 1)
                write(root/"headroom-12", data, moved)
                with self.assertRaises((ValueError,RuntimeError)):
                    check_gain(root, first, pal, 13)
                write(root/"headroom-12", sound, events)
                with self.assertRaisesRegex(RuntimeError, "12 dB"):
                    check_gain(root, first, pal, 13)

    def test_movie_report(self):
        # Only the 36 marked windows carry signal. A lost window must fail
        # even if the remaining 35 match and the clock is perfect.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for pal, step in ((False, 60), (True, 50)):
                frames = 46*step
                pictures = frames - (5 if pal else 6)
                program = desktop.EUROPE if pal else desktop.USA
                sound, events = play(recording(pal, stop=frames), range(1, frames+1))
                offsets = movie_positions(events.splitlines(), sound, pal=pal)
                samples = bytearray(len(sound))
                for n, at in offsets.items():
                    samples[at:at+2048] = random.Random(n).randbytes(2048)
                write(root, samples, events)
                rate = 50 if pal else 60000/1001
                (root/"boot.log").write_text(
                    f"[run] started with: test {program} --disc test.iso {desktop.video_mode(program)} --frames {frames} --memcard qa.ps2 --no-record --window\n"
                    "[env] PS2_ variables set: PS2_AUDIO_DUMP=mixed.wav PS2_AUDIO_HEARD=heard.wav PS2_AUDIO_PUSHLOG=pushes.txt "
                    "PS2_DUMP_AUDIO=chip.wav PS2_EE_LIVE=0 PS2_FRAME_LOG=frames.txt PS2_NO_LIMIT=0 PS2_PRESENT_TRACE=presents.txt\n"
                    "[mc] card in slot 1: qa.ps2\n[mc] card use so far: 391 page reads, 0 page writes, 0 block erases\n"
                    f"[ipu] commands: 1:0 2:1234567\n[pace] {pictures} new pictures in {frames} refreshes (one every 1.00); "
                    f"gaps of 1 refresh {pictures-1}, 2 0, 3 0, 4 or more 0;\n"
                    f"[ee] stopped after {frames} frames, 123456 cycles: frame limit reached\n")
                (root/"frames.txt").write_text("frame wall_ms\n" + "".join(
                    f"{n} {1000/rate}\n" for n in range(2, frames+1)))
                stats = dict(frames=frames, intervals=frames-1, wall_s=(frames-1)/rate, pictures=pictures, chip_sha256="fixture",
                             underruns=0, shutdown_s=0, presents=0, presenter="SDL")
                for name in ("mixed", "heard"):
                    (root/f"{name}.wav").write_bytes((root/"chip.wav").read_bytes())
                with patch.object(check_movie, "verify"), patch.object(check_movie, "timing", return_value=stats), \
                     patch.object(check_movie, "presentation_fault", return_value=None), \
                     patch.object(check_movie, "interruptions", return_value=[]), \
                     patch.dict(check_movie.V13_MOVIES, {}, clear=True):
                    with self.assertRaisesRegex(RuntimeError, "Unverified v13"):
                        check_movie.movie(root)
                    check_movie.V13_MOVIES[program] = "fixture"
                    check_movie.movie(root)
                    report = json.loads((root/"movie.json").read_text())
                    self.assertEqual(report["chip_offset_bytes"], {str(k): v for k,v in offsets.items()})
                    self.assertEqual(report["field_rate"], rate)
                    self.assertLess(report["range_ms"], 1.)
                    with (root/"heard.wav").open("r+b") as f:
                        f.seek(44 + offsets[20*step])
                        f.write(bytes(2048))
                    with self.assertRaisesRegex(RuntimeError, "Missing one or more"):
                        check_movie.movie(root)

    def test_movie_positions(self):
        for pal, step in ((False, 60), (True, 50)):
            last = step*46
            fields = recording(pal, stop=last)
            samples, events = play(fields, fields)
            offsets = movie_positions(events.splitlines(), samples, pal=pal)
            self.assertEqual(len(offsets), 36)
            for frame, at in offsets.items():
                self.assertEqual(int.from_bytes(samples[at:at+4], "little"), frame+1)
                legacy = len(samples) - (last-frame)*(48000//step)*4
                self.assertEqual(at == legacy, pal)
            with self.assertRaises(ValueError):
                movie_positions(events.splitlines(), samples, pal=not pal)

    def test_restored_race(self):
        for pal, first, last in ((False, 4050, 4590), (True, 4290, 5090)):
            with self.subTest(pal=pal), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                source, restored = root/"continuous", root/"load"
                fields = recording(pal, stop=last)
                tail, rows = play(fields, range(first+1, last+1))
                write(source, *play(fields, fields))
                stop = f"[ee] stopped after {last} frames, 123456 cycles: frame limit reached\n"
                (source/"checkpoint.state").write_bytes(bytes(3073))
                saved = f"[state] saved frame {first} to checkpoint.state (3 KB)\n"
                load = f"[state] loaded frame {first}\n"
                (source/"boot.log").write_text(saved+stop)
                ref = race_reference(source, first, last, pal)
                self.assertEqual(ref[:2], (123456, tail))
                self.assertEqual(len(ref[2]), last-first)
                write(restored, tail)
                log = restored/"boot.log"
                log.write_text(load+stop)
                digest = verify_race(restored, ref, first, last, window=False)
                write(restored, tail, rows)
                self.assertEqual(verify_race(restored, ref, first, last, window=True), digest)
                for bad in (load+load+stop, load+stop+stop, load+stop.replace("123456", "123455"),
                            load+stop.replace(str(last), str(last+1)), load+stop+"[state] quick load other\n"):
                    log.write_text(bad)
                    with self.assertRaises(ValueError):
                        verify_race(restored, ref, first, last, window=True)
                log.write_text(load+stop)
                # Preserve both total length and waveform but move a batch to the next field.
                moved = rows.replace(f"1 32 0 {first}\n", "", 1).replace(
                    f"1 32 0 {first+1}\n", f"1 32 0 {first+1}\n"*2, 1)
                write(restored, tail, moved)
                with self.assertRaises(ValueError):
                    verify_race(restored, ref, first, last, window=True)
                write(restored, tail[128:]+tail[:128], rows)
                with self.assertRaises(ValueError):
                    verify_race(restored, ref, first, last, window=False)
                for bad in (load+saved+stop, saved.replace("3 KB", "4 KB")+stop,
                            saved+saved+stop, saved.replace("checkpoint.state", "other.state")+stop):
                    (source/"boot.log").write_text(bad)
                    with self.assertRaises(ValueError):
                        race_reference(source, first, last, pal)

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
