import argparse
import contextlib
import hashlib
import io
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
from tools.check_hardware import check_capture_settings, check_checkpoint_boot
from tools.check_install import (check_concurrent_logs, check_play_settings, check_route, check_setup_logs,
                                 comparison_files, disc_record, easy_setup,
                                 preserve_preparation, verify_libraries, verify_preparation, verify_session)
from tools.check_runtime import launcher_arguments
from tools.probe import PROGRAMS
from tools import check_motegi, check_movie, check_quick_saves, check_race_audio, check_resume_input, check_upgrade
from tools.check_timing import (check_geometry, check_race_display, check_restored_ride, checkpoint_version, laguna_recording,
                                native_captures, race_dispatches, race_reference, shader_startup, speed_fault)
from tools.check_regions import expected_records
from tools.routes import (LAGUNA, PAL_DRIVE, PAL_TSUKUBA, audio_gaps, cardless_motegi, diagnostic_frames,
                          presentation, timing, verify_route_card, verify_save)
from retail_clocks import Observations, V13_CYCLES, check_cycles


class PackageEntries(unittest.TestCase):
    def test_guest_time_uses_measured_intervals_and_both_speed_limits(self):
        for hz in (50, 60):
            for elapsed in (9.9, 10, 10.1):
                self.assertIsNone(speed_fault(hz * 10, elapsed, hz))
            for elapsed in (9.89999, 10.10001):
                self.assertIn("guest seconds", speed_fault(hz * 10, elapsed, hz))
            for elapsed in (0, -1, float("inf"), float("nan")):
                with self.assertRaises(RuntimeError):
                    speed_fault(hz * 10, elapsed, hz)
        # A smooth 49 FPS Laguna or 44 FPS Tsukuba still runs slowly.
        for intervals, wall, hz, ok in ((539, 9.00285, 60, True), (539, 10.99924, 60, False),
                                        (799, 16.05588, 50, True), (799, 18.12227, 50, False),
                                        (2759, 45.98425, 60, True), (2299, 47.60433, 50, False),
                                        (18839, 313.97920, 60, True), (16649, 338.70798, 50, False)):
            with self.subTest(intervals=intervals, wall=wall):
                self.assertEqual(speed_fault(intervals, wall, hz) is None, ok)

    def test_fxc_default_changed_independently_of_the_guest_clock(self):
        fxc = "[gpu] Direct3D 12 shader compiler: FXC (PS2_DX12_COMPILER=fxc|dxc picks)\n"
        dxc = fxc.replace("FXC", "DXC")
        two = "[gpu] prepared 2x programs\n"
        for old in (False, True):
            for quick in (False, True):
                for report, compiler in ((fxc, "fxc"), (dxc, "dxc")):
                    prewarm = not quick and (old or compiler == "dxc")
                    text = report + (two if prewarm else "")
                    expected = compiler.upper(), ["2x"] if prewarm else []
                    self.assertEqual(shader_startup(text, "dx12", quick, old_fxc=old), expected)
                    for bad in (text + report, text.replace(report, ""), text + dxc, text + two,
                                text.replace(report, dxc if report == fxc else fxc),
                                report + ("" if prewarm else two), text + "[gpu] prepared bad\n"):
                        with self.assertRaises(RuntimeError):
                            shader_startup(bad, "dx12", quick, compiler=compiler, old_fxc=old)
                    with self.assertRaises(RuntimeError):
                        shader_startup(text, "vulkan", quick)

    def test_timed_display_requires_one_matching_mode_and_frame_cap(self):
        for api, name in (("vulkan", "Vulkan"), ("dx12", "Direct3D 12"), ("metal", "Metal")):
            adapter = f"[gpu] Device One on {name}\n"
            gpu = adapter if api == "metal" else adapter + f"[gpu] graphics API: {name} (forced)\n"
            if api == "dx12":
                gpu += "[gpu] Direct3D 12 shader compiler: DXC (PS2_DX12_COMPILER=fxc|dxc picks)\n"
            for mode in ("fifo", "immediate"):
                env = ("[env] PS2_ variables set: PS2_EE_LIVE=0 PS2_NO_LIMIT=0 PS2_SCALE=1 "
                       f"PS2_PRESENT_MODE={mode}")
                if api != "metal":
                    env += f" PS2_GPU_BACKEND={api}"
                for presenter, latency in (("sdl", 2), ("standard", None), ("standard", 2)):
                    if presenter == "sdl":
                        flags = " PS2_SDL_RENDERER=1"
                        window = "[window] presenting through SDL\n"
                        surface = f"[window] SDL driver test, vsync flag {int(mode == 'fifo')}\n"
                    else:
                        flags = f" PS2_FRAME_LATENCY={latency}" if latency else ""
                        window = "[window] presenting through WebGPU\n"
                        surface = (f"[gpu] presenting with {mode.title()} (the surface offers Fifo, Immediate), "
                                   f"frame latency {latency or 'default'}\n")
                    quick = mode == "fifo"
                    opts = dict(quick=quick, timer=quick, hitch_ms=None if quick else 100,
                                sampling="predecode" if quick else "direct", height=448 if quick else 512,
                                low_power=api == "dx12")
                    if opts["low_power"]:
                        flags += " PS2_GPU_LOW_POWER=1"
                    flags += " PS2_WINDOW_SIZE=1280x720"
                    flags += (" PS2_FRAME_TIMER=1 PS2_DECODE=1 PS2_PREWARM_STANDARD=0" if quick else
                              " PS2_FRAME_TIMER=0 PS2_DECODE=0 PS2_HITCH_LOG=100")
                    video = ("[video] requested 1280x720, SDL 1280x720, windowed\n"
                             f"[video] render 1x 640x{opts['height']}\n"
                             f"[startup] first {'SDL' if presenter == 'sdl' else 'WebGPU'} guest present returned 100.20 ms after main\n")
                    text = env + flags + "\n" + gpu + window + surface + video
                    if not quick:
                        text += "[gpu] prepared 2x programs\n"
                    args = api, "Device", presenter, mode, latency
                    self.assertEqual(check_race_display(text, *args, **opts), "Device One")
                    if api == "dx12":
                        fxc = text.replace(": DXC (", ": FXC (").replace("[gpu] prepared 2x programs\n", "")
                        fxc = fxc.replace("PS2_SCALE=1", "PS2_SCALE=1 PS2_DX12_COMPILER=fxc")
                        self.assertEqual(check_race_display(fxc, *args, **opts, compiler="fxc"), "Device One")
                        with self.assertRaises(RuntimeError):
                            check_race_display(fxc, *args, **opts)
                        with self.assertRaises(RuntimeError):
                            check_race_display(fxc.replace(": FXC (", ": DXC ("), *args, **opts, compiler="fxc")
                    if not quick:
                        full = text + "[gpu] prepared 3x programs\n[gpu] prepared 4x programs\n"
                        self.assertEqual(check_race_display(full, *args, **opts), "Device One")
                    for bad in (text + window, text + adapter, text + surface, text.replace(window, ""),
                                text.replace("PS2_SCALE=1", "PS2_SCALE=1 PS2_GPU_LOW_POWER=0"),
                                text.replace("PS2_SCALE=1", "PS2_SCALE=1 PS2_PREWARM_ULTRA=1"),
                                text + "[gpu] prepared 8x programs\n",
                                text + "[gpu] graphics API: Other\n", text.replace("NO_LIMIT=0", "NO_LIMIT=1"),
                                text.replace("EE_LIVE=0", "EE_LIVE=1"), text.replace("SCALE=1", "SCALE=2"),
                                text.replace(surface, surface.rstrip() + "0\n"), text.replace("MODE=", "MODE=x"),
                                text.replace("PS2_SCALE=1", "PS2_SCALE=1 PS2_GS=cpu"), text + video,
                                text.replace("SDL 1280x720", "SDL 960x720"), text + "[gpu] prepared 2x programs\n",
                                text.replace("first ", "first Other"), text.replace("PS2_DECODE=", "PS2_DECODE=x"),
                                text.replace("PS2_FRAME_TIMER=", "PS2_FRAME_TIMER=x"), text.replace("1x 640", "2x 640"),
                                text.replace("PS2_SCALE=1", "PS2_SCALE=1 PS2_HITCH_LOG=100")):
                        with self.subTest(args=args, log=bad), self.assertRaises(RuntimeError):
                            check_race_display(bad, *args, **opts)

    def test_frame_limit_does_not_hide_an_earlier_ee_failure(self):
        fatal = "[ee] halted: missing code at 0x00000000 (ra 0x005048B4)\n"
        end = "[ee] stopped after 600 frames, 2949134780 cycles: frame limit reached\n"
        self.assertEqual(check_resume_input.stop_cycles("[ee] halted: frame limit reached\n" + end, 600),
                         2949134780)
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "session.log"
            for halt in (fatal, "[ee] halted: the replay is over\n", "[ee] halted: window closed\n"):
                text = halt + end
                log.write_text(text)
                for check, args, kwargs in (
                        (verify_session, (log,), {}),
                        (check_resume_input.stop_cycles, (text, 600), {}),
                        (check_route, (text, desktop.USA, 600, 2949134780, 594, ()), {}),
                        (check_motegi.check_boot, (text, desktop.USA, (), 600, 2949134780), {"captures": False})):
                    with self.subTest(check=check.__name__, halt=halt), self.assertRaisesRegex(RuntimeError, "EE halt"):
                        check(*args, **kwargs)

    def test_explicit_graphics_api_and_presenter_survive_direct_launch(self):
        env = "[env] PS2_ variables set: PS2_EE_LIVE=0 PS2_PAD_PROFILE=racing-triggers"
        sdl = "[window] presenting through SDL\n"
        standard = "[window] presenting through WebGPU\n"
        cpu = env + " PS2_GS=cpu\n" + sdl
        check_play_settings(cpu, "software", "standard", "racing-triggers")
        check_play_settings(env + "\n" + sdl, "auto", "standard", "racing-triggers")
        with self.assertRaises(RuntimeError):
            check_play_settings(env + "\n" + standard, "auto", "standard", "racing-triggers")
        for api, name in (("vulkan", "Vulkan"), ("dx12", "Direct3D 12")):
            gpu = f"[gpu] NVIDIA RTX 4070 on {name}\n[gpu] graphics API: {name} (asked for by PS2_GPU_BACKEND)\n"
            request = env + f" PS2_GPU_BACKEND={api}"
            check_play_settings(request + "\n" + gpu + standard, api, "standard", "racing-triggers")
            check_play_settings(request + "\n" + gpu + standard, "auto", "standard", "racing-triggers")
            text = request + " PS2_SDL_RENDERER=1\n" + gpu + sdl
            check_play_settings(text, api, "sdl", "racing-triggers")
            for bad in (cpu, text + sdl, text.replace(sdl, standard), text.replace(gpu, ""),
                        text + f"[gpu] Device Two on {name}\n",
                        text.replace(request, request + " PS2_GS=cpu"), text.replace(request, request + " PS2_GPU_BACKEND=auto"),
                        text.replace("NVIDIA RTX 4070", "llvmpipe"), text.replace(gpu, gpu*2),
                        text.replace("racing-triggers", "classic"), text.replace("PS2_EE_LIVE=0", "PS2_EE_LIVE=1"),
                        text.replace(" PS2_SDL_RENDERER=1", ""), text.replace("PS2_PAD", "PS2_PAD_SCRIPT=x PS2_PAD"),
                        text.replace(f"API: {name}", "API: Metal"), text + "[gs] WebGPU unavailable\n"):
                with self.subTest(api=api, log=bad), self.assertRaises(RuntimeError):
                    check_play_settings(bad, api, "sdl", "racing-triggers")

    def test_auto_on_a_single_native_backend_uses_the_adapter_report(self):
        env = "[env] PS2_ variables set: PS2_EE_LIVE=0 PS2_PAD_PROFILE=classic\n"
        window = "[window] presenting through WebGPU\n"
        for name in ("Metal", "Vulkan"):
            adapter = f"[gpu] Device One () on {name}\n"
            log = env + adapter + window
            check_play_settings(log, "auto", "standard", "classic")
            for bad in (log + adapter, log + "[gs] WebGPU unavailable\n",
                        log.replace("Device One", "llvmpipe"),
                        log + "[gpu] graphics API: Direct3D 12 (forced)\n",
                        log.replace("classic", "classic PS2_GPU_BACKEND=dx12")):
                with self.subTest(log=bad), self.assertRaises(RuntimeError):
                    check_play_settings(bad, "auto", "standard", "classic")
        # Windows Auto can try an adapter before choosing another backend.
        fallback = ("[gpu] Device One on Direct3D 12\n[gpu] no device on Direct3D 12\n"
                    "[gpu] Device Two on Vulkan\n[gpu] graphics API: Vulkan (Direct3D 12 could not be used, see above)\n")
        check_play_settings(env + fallback + window, "auto", "standard", "classic")
        cpu = "[gs] WebGPU unavailable, using the software renderer\n[window] presenting through SDL\n"
        check_play_settings(env + fallback + cpu, "auto", "standard", "classic")
        with self.assertRaises(RuntimeError):
            check_play_settings(env + fallback + cpu.replace("SDL", "WebGPU"), "auto", "standard", "classic")

    def test_only_the_owner_can_scan_a_new_retail_volume(self):
        steps = [f"progress {0.02 + i / 10000:.2f} Checking the game data on the disc image, {i} %\n" for i in range(0, 101, 10)]
        scan = "".join(steps)
        owner = f"Verified reuse of {PROGRAMS} compiled vector programs\n"
        waiter = ("Another Tourist Trophy setup is still running; waiting for it\n"
                  "Reusing verified EE build and warmed VU cache\n")
        for log in (scan + owner, owner + scan):
            check_concurrent_logs([waiter, log], desktop.USA, scan=True)
            with self.assertRaisesRegex(RuntimeError, "no volume scan"):
                check_concurrent_logs([log, waiter], desktop.USA, scan=False)
        for bad in ("", scan * 2, "".join(steps[1:]), "".join(reversed(steps)), steps[-1]):
            with self.subTest(progress=bad), self.assertRaisesRegex(RuntimeError, "one complete volume scan"):
                check_concurrent_logs([owner + bad, waiter], desktop.USA, scan=True)
        with self.assertRaisesRegex(RuntimeError, "no volume scan"):
            check_concurrent_logs([owner + scan, waiter + steps[0]], desktop.USA, scan=True)

    def test_disc_snapshots_include_shared_and_regional_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            setup = Path(tmp).resolve()
            discs = {key: setup / (key + ".iso") for key in (desktop.USA, desktop.EUROPE)}
            shared = setup / "disc-contents.json"
            for key, disc in discs.items():
                disc.write_bytes(key.encode())
                record = dict(image=[str(disc), disc.stat().st_size, disc.stat().st_mtime_ns,
                                     desktop.VOLUMES[key]], known=True)
                shared.write_text(json.dumps(record))
            before = expected_records(setup, discs, discs, shared=True)
            self.assertEqual(comparison_files(setup), before)
            with self.assertRaises(RuntimeError):
                expected_records(setup, discs, reversed(discs), shared=True)
            for key, disc in discs.items():
                path = setup / f"disc-contents-{key}.json"
                path.write_text(json.dumps(dict(image=[str(disc), disc.stat().st_size, disc.stat().st_mtime_ns,
                                                       desktop.VOLUMES[key]], known=True)))
            both = before | expected_records(setup, discs, discs)
            self.assertEqual(comparison_files(setup), both)
            shared.write_bytes(shared.read_bytes() + b"\n")
            self.assertNotEqual(comparison_files(setup), both)
            shared.unlink()
            self.assertNotEqual(comparison_files(setup), both)
            regional = expected_records(setup, discs, discs)
            self.assertEqual(comparison_files(setup), regional)
            (setup / "disc-contents-US.tmp").touch()
            self.assertNotEqual(comparison_files(setup), regional)

    def test_race_audio_requires_one_unambiguous_route_and_clock(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            with wave.open(str(folder / "chip.wav"), "wb") as wav:
                wav.setparams((2, 2, 48000, 0, "NONE", ""))
                wav.writeframes(bytes(9 * 48000 * 4))
            log = folder / "boot.log"
            for release, cycles in (("0.1", 22560841697), ("1.0", 22560842075)):
                text = ("[run] started with: ps2run SCUS_975.02 --ntsc --load-state checkpoint.state "
                        "--press 4100:cross:480 --no-record\n[state] loaded frame 4050\n"
                        "[pace] 540 new pictures in 540 refreshes\n"
                        f"[ee] stopped after 4590 frames, {cycles} cycles: frame limit reached\n")
                log.write_text(text)
                presses = ["4100:cross:480"]
                self.assertEqual(len(check_race_audio.capture(folder, presses, release=release)[0]), 864000)
                with self.assertRaises(RuntimeError):
                    check_race_audio.capture(folder, presses, release="1.0" if release == "0.1" else "0.1")
                for bad in (text + text, text.replace("4050", "40500"), text.replace("540 new", "539 new"),
                            text.replace("cross", "square"), text.replace("--ntsc", "--ntsc --memcard card.ps2"),
                            text.replace("frame limit reached", "window closed"), text + "[mc] card in slot 2: x\n"):
                    log.write_text(bad)
                    with self.assertRaises((RuntimeError, ValueError)):
                        check_race_audio.capture(folder, presses, release=release)

    def test_retail_timeout_includes_suspension_but_must_be_positive(self):
        for tool, paths in ((check_resume_input, 4), (check_quick_saves, 7)):
            self.assertEqual(tool.launch_timeout("2400"), 2400)
            for value in ("0", "-1"):
                with self.assertRaises(argparse.ArgumentTypeError):
                    tool.launch_timeout(value)
                with patch("sys.stderr"), self.assertRaises(SystemExit) as failure:
                    tool.main(["."] * paths + ["--api", "software", "--timeout", value])
                self.assertEqual(failure.exception.code, 2)

    def test_resume_controls_require_the_same_save_and_one_live_load(self):
        for program, mode, first in ((desktop.USA, "--ntsc", 4050), (desktop.EUROPE, "--pal", 4290)):
            save = first + 120
            initial = Path("checkpoint.state")
            saved = Path("QA folder/states") / f"quick_test_f{save:06d}.state"
            for name, options in (("rewind", f"--no-record --press {first+50}:cross:71"),
                                  ("idle", "--no-record"), ("neutral", "--record neutral.inputs"),
                                  ("held", f"--no-record --press {save+1}:cross:120")):
                rewind = name == "rewind"
                state = initial if rewind else saved
                keys = f" PS2_TEST_KEYS={save}:save,{save+60}:load" if rewind else ""
                events = (f"[state] quick save {saved} (44.1 MB)\n"
                          f"[state] quick load {saved} (frame {save})\n")
                text = (f"[run] started with: ps2run {program} {mode} --disc My disc.iso --load-state {state.name} "
                        f"--game-dir {name} --quick-dir {name} --frames {first+240} --misses misses.txt "
                        f"--frame-every 15 --frames-dir . --rtc 1797969482 {options}\n"
                        f"[env] PS2_ variables set: PS2_DUMP_AUDIO=chip.wav PS2_EE_LIVE=0{keys}\n") + (events if rewind else "")
                check_resume_input.check_controls(text, program, name, initial, saved)
                bad = [text + text, text + events, text.replace(options, "--replay ride.inputs"),
                       text.replace("My disc.iso", "disc.iso --press 1:cross:1"),
                       text.replace("chip.wav", "other.wav"),
                       text.replace("chip.wav", "chip.wav PS2_DUMP_AUDIO=chip.wav"),
                       text.replace("PS2_EE_LIVE=0", "PS2_EE_LIVE=0 PS2_PAD_SCRIPT=pad.txt"),
                       text.replace(state.name, "wrong.state", 1)]
                if rewind:
                    bad.extend((text.replace(keys, ""), text.replace(events, ""),
                                text.replace("quick save ", "quick save other/"),
                                text.replace("quick load ", "quick load other/")))
                for log in bad:
                    with self.subTest(program=program, name=name, log=log), self.assertRaises(RuntimeError):
                        check_resume_input.check_controls(log, program, name, initial, saved)

    def test_resume_playback_uses_saved_clock_and_exact_capture_set(self):
        for program, start, step, old, current in (
                (desktop.USA, 4050, 800, 21086281697, 21086282075),
                (desktop.EUROPE, 4290, 960, 26719096367, 26719097138)):
            for release, cycles in (("0.1", old), ("1.0", current)):
                route = check_resume_input.resume_route(program, release=release)
                self.assertEqual(route, (start, step, cycles))
                for rewind in (True, False):
                    with self.subTest(program=program, release=release, rewind=rewind), tempfile.TemporaryDirectory() as tmp:
                        folder = Path(tmp)
                        loaded, count = (start, 300) if rewind else (start+120, 120)
                        pace = f"[pace] {count} new pictures in {count} refreshes\n"
                        log = (f"[state] loaded frame {loaded}\n{pace}"
                               f"[ee] stopped after {start+240} frames, {cycles} cycles: frame limit reached\n")
                        for n in range(loaded+15, start+241, 15):
                            (folder / f"frame_{n:05d}.ppm").write_bytes(str(n).encode())
                        with wave.open(str(folder / "chip.wav"), "wb") as wav:
                            wav.setparams((2, 2, 48000, 0, "NONE", ""))
                            wav.writeframes(bytes((count-120)*step*4) + b"x"*(120*step*4))
                        def read(text):
                            return check_resume_input.playback(folder, text, *route, rewind=rewind)
                        actual, images, tail = read(log)
                        self.assertEqual((actual, len(images), tail), (cycles, 8, b"x"*(120*step*4)))
                        for bad in (log.replace(str(cycles), str(current if release == "0.1" else old)),
                                    log + pace, log + "[mc] card in slot 1: other.ps2\n",
                                    log + f"[state] loaded frame {loaded}\n"):
                            with self.assertRaises(RuntimeError):
                                read(bad)
                        (folder / f"frame_{start+240:05d}.ppm").rename(folder / "frame_00001.ppm")
                        with self.assertRaisesRegex(RuntimeError, "picture count"):
                            read(log)

    def test_resume_observations_cannot_certify_themselves(self):
        for program, end, cycles in ((desktop.USA, 4290, 21086281697), (desktop.EUROPE, 4530, 26719096367)):
            text = f"[ee] stopped after {end} frames, {cycles} cycles: frame limit reached\n"
            self.assertEqual(check_resume_input.stop_cycles(text, end), cycles)
            for bad in (text + text, "", text.replace(str(end), str(end+1)),
                        text.replace("frame limit reached", "missing code"), text.replace(str(cycles), "0")):
                with self.assertRaises(RuntimeError):
                    check_resume_input.stop_cycles(bad, end)
            with tempfile.TemporaryDirectory() as tmp:
                stage = Path(tmp)
                runs = {run: {"cycles": cycles} for run in ("rewind", "neutral", "held")}
                with self.assertRaisesRegex(RuntimeError, "Missing"):
                    check_resume_input.observe(stage, program, end, runs)
                runs["idle"] = {"cycles": cycles}
                with self.assertRaises(SystemExit) as result:
                    check_resume_input.observe(stage, program, end, runs)
                self.assertEqual(result.exception.code, 3)
                path = stage / "observations.json"
                self.assertEqual(json.loads(path.read_bytes()), dict(program=program, end=end, runs=runs))
                (stage / "different").mkdir()
                runs["held"]["cycles"] += 1
                with self.assertRaisesRegex(RuntimeError, "disagree"):
                    check_resume_input.observe(stage / "different", program, end, runs)
                self.assertEqual(json.loads((stage / "different/observations.json").read_bytes())["runs"], runs)

    def test_setup_clocks_cannot_mix_across_an_upgrade(self):
        for program, first, inputs, count, total, old, current in (
                (desktop.USA, 4500, LAGUNA, 69, 75, (22118473697, 33914983086, 4915201),
                 (22118474075, 33914983671, 4915201)),
                (desktop.EUROPE, 5100, (*PAL_TSUKUBA, *PAL_DRIVE), 68, 76,
                 (30081093167, 40697980254, 5898243), (30081093938, 40697981110, 5898243))):
            with self.subTest(program=program), tempfile.TemporaryDirectory() as tmp:
                slot = Path(tmp).resolve()
                (slot / "game").mkdir()
                (slot / "game" / program).touch()
                vu = slot / "vu"
                vu.mkdir()
                for n in (1, 2):
                    (vu / f"0000000{n}-batch{desktop.LIB}").write_bytes(b"fixture")
                (slot / "ready.json").write_text(json.dumps({
                    "vu/" + p.name: desktop.fingerprint(p) for p in vu.iterdir()}))

                def write_logs(clocks):
                    for (name, frames, route, loaded, built), cycles in zip((
                            ("warm.log", first, inputs, 0, count),
                            ("motegi.log", 6900, cardless_motegi(program), count, total-count),
                            ("reload.log", 1, (), total, 0)), clocks, strict=True):
                        cmd = f"ps2run {program} --disc test.iso {desktop.video_mode(program)} --frames {frames}"
                        cmd += " --game-dir tmp123 --quick-dir tmp123 --no-record"
                        text = f"[run] started with: {cmd}" + "".join(f" --press {x}" for x in route) + "\n"
                        text += "[env] PS2_ variables set: PS2_EE_LIVE=0 PS2_VU_LIVE_DRAIN=1 PS2_VU_LIVE=vu PS2_GS=cpu\n"
                        if loaded:
                            text += (f"[vu-live +0.2s] loaded {loaded} compiled vector programs "
                                     f"from {1 if built else 2} files in {vu}\n")
                        text += f"[vu-live +0.2s] compiling vector programs with clang, into {vu}\n"
                        if built:
                            pictures = frames - (6 if program == desktop.USA else 5)
                            text += (f"[vu-live +0.3s] {built} new vector programs compiled in 0.1 s, switched in\n"
                                     f"[pace] {pictures} new pictures in {frames} refreshes\n")
                        text += f"[ee] stopped after {frames} frames, {cycles} cycles: frame limit reached\n"
                        (slot / name).write_text(text, encoding="utf-8")

                for release, clocks in (("0.1", old), ("1.0", current), ("0.1", old)):
                    write_logs(clocks)
                    verify_preparation(slot, release=release)
                    with self.assertRaisesRegex(RuntimeError, "stop: "):
                        verify_preparation(slot, release="1.0" if release == "0.1" else "0.1")
                    for index, value in enumerate(clocks):
                        other = (current if release == "0.1" else old)[index]
                        for wrong in {other, value-1, value+1} - {value}:
                            write_logs((*clocks[:index], wrong, *clocks[index+1:]))
                            with self.assertRaisesRegex(RuntimeError, "stop: "):
                                verify_preparation(slot, release=release)

    def test_disc_record_and_repair_evidence(self):
        with tempfile.TemporaryDirectory(prefix="TT [archive] ") as tmp:
            setup = Path(tmp).resolve()
            launchers = (setup / "portable", setup / "archive")
            for entry in launchers:
                entry.write_bytes(entry.name.encode())
            for program in (desktop.USA, desktop.EUROPE):
                slot = setup / program
                (slot / "game").mkdir(parents=True)
                (slot / "game" / program).touch()
                disc = setup / (program + ".iso")
                disc.write_bytes(b"fixture")
                record = setup / f"disc-contents-{program}.json"
                key = [str(disc), disc.stat().st_size, disc.stat().st_mtime_ns, desktop.VOLUMES[program]]
                for bad in ([], {}, {"image": key, "known": 1}, {"image": key, "known": False},
                            *({"image": key[:i] + ["wrong"] + key[i+1:], "known": True} for i in range(4))):
                    record.write_text(json.dumps(bad))
                    with self.assertRaises(RuntimeError):
                        disc_record(setup, program, disc)
                record.write_text(json.dumps({"image": key, "known": True}))
                original = disc_record(setup, program, disc)
                paths = [slot / name for name in ("warm.log", "motegi.log", "programs.log", "reload.log", "ready.json")]
                for label in ("initial", "repaired"):
                    destination = slot / label
                    for path in paths:
                        path.write_bytes((label + path.name).encode())
                    preserve_preparation(slot, destination, launchers)
                    with self.assertRaises(FileExistsError):
                        preserve_preparation(slot, destination, launchers)
                    proof = json.loads((destination / "evidence.json").read_bytes())
                    self.assertEqual(proof["launchers"], [desktop.fingerprint(p) for p in launchers])
                    self.assertEqual(proof["files"], {p.name: desktop.fingerprint(p) for p in [record, *paths]})
                    for path in [record, *paths]:
                        self.assertEqual((destination / path.name).read_bytes(), path.read_bytes())
                for path in paths:
                    self.assertEqual((slot / "initial" / path.name).read_bytes(), ("initial" + path.name).encode())
                self.assertEqual(disc_record(setup, program, disc), original)
                shared = setup / "disc-contents.json"
                with self.assertRaises(FileNotFoundError):
                    disc_record(setup, program, disc, shared=True)
                record.rename(shared)
                with self.assertRaises(FileNotFoundError):
                    disc_record(setup, program, disc)
                self.assertEqual(disc_record(setup, program, disc, shared=True), original)
                preserve_preparation(slot, slot / "published", launchers, shared=True)
                self.assertEqual((slot / "published" / shared.name).read_bytes(), original[1])
                with self.assertRaises(RuntimeError):
                    disc_record(setup, desktop.EUROPE if program == desktop.USA else desktop.USA, disc, shared=True)
                shared.rename(record)
                disc.write_bytes(b"longer fixture")
                with self.assertRaises(RuntimeError):
                    disc_record(setup, program, disc)

    def test_preparation_reports_are_from_one_cardless_route(self):
        for program, mode, frames, cycles, pictures in (
                (desktop.USA, "--ntsc", 4500, 22118473697, 4494),
                (desktop.EUROPE, "--pal", 5100, 30081093167, 5095)):
            route = ("420:cross:12", "540:right:12")
            command = (f'[run] started with: ps2run {program} --disc "disc [test].iso" {mode} '
                       f'--frames {frames} --press {route[0]} --press {route[1]}\n')
            pace = f"[pace] {pictures} new pictures in {frames} refreshes (pace: off)\n"
            end = f"[ee] stopped after {frames} frames, {cycles} cycles: frame limit reached\n"
            log = command + pace + end
            expected = program, frames, cycles, pictures, route
            check_route(log, *expected)
            for bad in (command + log, log + end.replace(str(cycles), "1"), log + pace,
                        log.replace(f"--frames {frames}", "--frames 1"),
                        log.replace(mode, "--ntsc --pal"), log.replace(mode, mode + " --load-state newest"),
                        log.replace(mode, mode + " --memcard test.ps2"), log + "[mc] card in slot 1: test.ps2\n",
                        log.replace(route[0], route[1]), log.replace(route[1], route[1] + " --press"),
                        command.replace(" --press ", " ") + pace + end + "--press " + " --press ".join(route)):
                with self.subTest(program=program, bad=bad), self.assertRaises(RuntimeError):
                    check_route(bad, *expected)
            reload = (f"[run] started with: ps2run {program} --disc test.iso {mode} --frames 1\n"
                      "[ee] stopped after 1 frames, 123 cycles: frame limit reached\n")
            check_route(reload, program, 1, 123, 0, ())
            with self.assertRaises(RuntimeError):
                check_route(reload + pace, program, 1, 123, 0, ())

    def test_mounted_card_matches_player_and_region(self):
        with tempfile.TemporaryDirectory(prefix="TT [archive] ") as tmp:
            data = Path(tmp).resolve() / "player"
            log = data / "logs/session.log"
            log.parent.mkdir(parents=True)
            for program, card, mode, cycles, old_cycles, pictures, seconds in (
                    (desktop.USA, "TouristTrophy.ps2", "--ntsc", 2949134780, 2949134438, 594, "9.86"),
                    (desktop.EUROPE, "TouristTrophy-PAL.ps2", "--pal", 3538960546, 3538960588, 595, "11.86")):
                mounted = f"[mc] card in slot 1: {data / card}\n"
                reads = "[mc] card use so far: 391 page reads, 0 page writes, 0 block erases\n"
                note = "[setup] disc contents: as on the known disc\n"
                text = (f"[run] started with: ps2run {program} --disc test.iso {mode} --memcard {card} --frames 600 --no-record\n"
                        f"[vu-live +0.0s] loaded {76 if program == desktop.EUROPE else 75} compiled vector programs from 1 files in vu\n"
                        f"{mounted}[pace] {pictures} new pictures in 600 refreshes\n"
                        f"[ee] stopped after 600 frames, {cycles} cycles: frame limit reached\n"
                        f"{reads}[audio] the device got {seconds} s of sound in {seconds} s; "
                        "the queue ran dry 0 times (about 0.00 s of silence in between), 0 samples dropped\n"
                        f"[audio] stretching: {seconds} s of game sound played as {seconds} s\n")
                log.write_text(note + text, encoding="utf-8")
                verify_session(log, program, release="1.0")
                with self.assertRaisesRegex(RuntimeError, "Unexpected"):
                    verify_session(log, program, release="1.0", compared=False)
                log.write_text("[setup] disc contents: not compared yet\n" + text, encoding="utf-8")
                verify_session(log, program, release="1.0", compared=False)
                with self.assertRaises(ValueError):
                    verify_session(log, program, release="0.1", compared=False)
                log.write_text(note + text, encoding="utf-8")
                with self.assertRaisesRegex(RuntimeError, "Unexpected"):
                    verify_session(log, program, release="0.1")
                log.write_text(text.replace(str(cycles), str(old_cycles)), encoding="utf-8")
                verify_session(log, program, release="0.1")
                with self.assertRaisesRegex(RuntimeError, "Unexpected"):
                    verify_session(log, program, release="1.0")
                lines = text.splitlines(keepends=True)
                text = note + text
                opposite = "--pal" if mode == "--ntsc" else "--ntsc"
                for bad in (text + note, text.removeprefix(note), text.replace(note, "[setup] disc contents: not compared yet\n"),
                            text.replace(note, "[setup] disc contents: differ from the known disc\n"),
                            text.replace("--frames 600", "--frames 599"), text.replace("--frames 600", "--frames 600 --frames 600"),
                            text.replace("--no-record", ""), text.replace(mode, mode + " --press 1:cross:12"),
                            text.replace(mode, mode + " --replay test.inputs"), text.replace(str(cycles), str(old_cycles)),
                            text + f"[mc] card file written: {data / card}\n",
                            text + lines[0], text.replace(mode, mode + " " + opposite),
                            text.replace(mode, mode + " --load-state newest"),
                            text.replace("--memcard " + card, "--memcard other.ps2"),
                            text + lines[3].replace("600 refreshes", "599 refreshes"),
                            text + lines[4].replace("600 frames", "599 frames"),
                            text + lines[-2].replace("dry 0 times", "dry 1 times"),
                            text + lines[-1].replace(seconds, "0.01"),
                            text + "[audio] the sound ran dry at frame 24 (1 times so far)\n",
                            text + "[audio] 0.064 s of device callbacks priming after quick load\n",
                            text.replace("0.00 s of silence", "0.25 s of silence")):
                    log.write_text(bad, encoding="utf-8")
                    with self.subTest(program=program, report=bad), self.assertRaises((RuntimeError, ValueError)):
                        verify_session(log, program, release="1.0")
                other = "TouristTrophy.ps2" if program == desktop.EUROPE else "TouristTrophy-PAL.ps2"
                for bad in ("", mounted*2, mounted.replace(card, other),
                            mounted + mounted.replace("slot 1:", "slot 2:").replace(card, other),
                            mounted.replace("slot 1:", "slot 2:") + mounted,
                            mounted.replace(str(data), str(data.parent / "other")),
                            mounted.replace(".ps2", ".fresh.ps2"), mounted.rstrip()+" (new, unformatted)\n"):
                    log.write_text(text.replace(mounted, bad), encoding="utf-8")
                    with self.subTest(program=program, mount=bad), self.assertRaisesRegex(RuntimeError, "mounted card"):
                        verify_session(log, program, release="1.0")
                for usage in ("", reads*2, reads.replace("391", "0"),
                              reads+reads.replace("0 page writes", "1 page writes"),
                              reads.replace("0 block erases", "1 block erases")+reads):
                    log.write_text(text.replace(reads, usage), encoding="utf-8")
                    with self.subTest(program=program, usage=usage), self.assertRaisesRegex(RuntimeError, "read-only"):
                        verify_session(log, program, release="1.0")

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
            (slot / "game").mkdir(parents=True)
            (slot / "game" / desktop.USA).touch()
            record = root / f"disc-contents-{desktop.USA}.json"
            record.write_bytes(b"{}")
            receipt = slot / "ready.json"
            receipt.write_bytes(b"{}")
            capture = Observations()
            with contextlib.redirect_stdout(io.StringIO()):
                for stage in ("initial", "repaired"):
                    for name in ("warm.log", "motegi.log", "programs.log", "reload.log"):
                        log = slot / name
                        log.write_bytes(stage.encode() + b"\r\n")
                        capture.record(log.read_text(), desktop.USA, name, 1, 7)
                    preserve_preparation(slot, root / stage, (path,), observations=capture)
                    with self.assertRaises(FileExistsError):
                        preserve_preparation(slot, root / stage, (path,), observations=capture)
                    receipt.write_bytes(b'{"new": 1}')
                self.assertEqual((root / "initial/ready.json").read_bytes(), b"{}")
                self.assertEqual((root / "initial/reload.log").read_bytes(), b"initial\r\n")
                proof = json.loads((root / "repaired/evidence.json").read_text())
                self.assertEqual(proof["observations"], capture.rows[4:])
                self.assertEqual(proof["files"]["reload.log"], desktop.fingerprint(log))
                self.assertEqual((proof["sdk"], proof["launchers"]), (sdk.REV, [desktop.fingerprint(path)]))
                log.write_bytes(b"changed")
                with self.assertRaisesRegex(RuntimeError, "changed"):
                    preserve_preparation(slot, root / "bad", (path,), observations=capture)
                (source / "PIPEKNIGHT").write_text(f"{sdk.GAME}\n{chr(48)*40}\n")
                with self.assertRaisesRegex(RuntimeError, "pinned"):
                    preserve_preparation(slot, root / "bad", (path,), observations=capture)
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
                        text += f"[vu-live +0.3s] {built} new vector programs compiled in 0.1 s, switched in\n"
                    if frames > 1:
                        text += f"[pace] {frames-(6 if program==desktop.USA else 5)} new pictures in {frames} refreshes\n"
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
                        "[setup] disc contents: as on the known disc\n"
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
                            text + lines[4].replace("600 refreshes", "599 refreshes"),
                            text + lines[5].replace("600 frames", "599 frames"),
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
            first = boot.replace("PS2_EE_LIVE=0", "PS2_EE_LIVE=0 PS2_VU_LIVE=vu")
            final = first.replace("PS2_EE_LIVE=0", "PS2_EE_LIVE=0 PS2_GS=cpu")
            check_setup_logs(first, first, final, cache)
            with self.assertRaisesRegex(RuntimeError, "worker directory"):
                check_setup_logs(first, first, final, slot / "other" / "vu")
            for change in ("PS2_VU_LIVE=other", "PS2_EE_LIVE=1", "PS2_VU_LIVE_DRAIN=0", "PS2_GS=auto"):
                with self.subTest(change=change), self.assertRaises(RuntimeError):
                    check_setup_logs(first, first, final.replace("PS2_GS=cpu", "PS2_GS=cpu " + change), cache)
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
            verify_libraries(slot)
            library.write_bytes(b"changed")
            with self.assertRaisesRegex(RuntimeError, "differs from receipt"):
                verify_libraries(slot)
            library.write_bytes(b"fixture")
            log = slot / "session.log"
            warm = (f"[run] started with: ps2run {desktop.USA} --disc test.iso --ntsc --frames 4500 "
                    f"--no-record --press {' --press '.join(LAGUNA)}\n"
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
                           f"--memcard {card} --quick-dir {quick}\n"
                           "[env] PS2_ variables set: PS2_EE_LIVE=0 PS2_PAD_PROFILE=classic\n"
                           "[window] presenting through SDL\n")
                loaded = f"[vu-live +0.0s] loaded {count} compiled vector programs from 1 files in {cache}\n"
                log.write_text(command + loaded, encoding="utf-8")
                with patch.object(check_upgrade, "verify_session") as verify:
                    check_upgrade.verify_launch(log, slot, program, release=release, isolated=False)
                    verify.assert_called_once_with(log, program, release=release, compared=True)
                    with self.assertRaises((RuntimeError, ValueError)):
                        check_upgrade.verify_launch(log, slot, program)  # the own folders of a build with ps2nr
                    if count == 69:
                        with self.assertRaisesRegex(RuntimeError, "Incomplete regional"):
                            check_upgrade.verify_launch(log, slot, program)
                        for broken in (warm.replace("3.0 s", "error"), warm.replace("switched in", "failed"),
                                       warm.replace("4494 new", "4493 new"), warm.replace("420:cross", "421:cross"),
                                       warm.replace("4500 frames", "4400 frames"), warm.replace("69 new", "68 new"),
                                       warm.replace("--press", "--other", 1)):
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
                    verify.assert_called_with(log, program, release=None, compared=True)
                    isolated = f"quick-ps2nr-v13-{program}"
                    self.assertEqual(desktop.quick_directory(slot, program), slot / isolated)
                    log.write_text(command.replace(f"--quick-dir {quick}", f"--quick-dir {isolated}") + loaded,
                                   encoding="utf-8")
                    check_upgrade.verify_launch(log, slot, program, isolated=True)
                    verify.assert_called_with(log, program, release=None, compared=True)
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
            for bad in ("", mount*2, mount.replace("qa.ps2", "other.ps2"), mount.rstrip()+" (new, unformatted)\n",
                        mount + "[mc] card in slot 2: other.ps2\n", "[mc] card in slot 2: qa.ps2\n" + mount):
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

    def test_capped_run_requires_its_own_audio_and_presentation_traces(self):
        from tools.check_timing import check_timed_outputs
        command = "[run] started with: ps2run --window\n"
        flags = ("PS2_AUDIO_DUMP=mixed.wav PS2_AUDIO_HEARD=heard.wav PS2_AUDIO_PUSHLOG=pushes.txt "
                 "PS2_DUMP_AUDIO=chip.wav PS2_EE_LIVE=0 PS2_FRAME_LOG=frames.txt PS2_NO_LIMIT=0 "
                 "PS2_PRESENT_TRACE=presents.txt")
        log = command + "[env] PS2_ variables set: " + flags + "\n"
        check_timed_outputs(log)
        check_timed_outputs(log.replace("--window", "--fullscreen"))
        diagnostic = log.replace("mixed.wav", "mixed.wav PS2_HITCH_LOG=40")
        check_timed_outputs(diagnostic, hitch_ms=40)
        with self.assertRaises(RuntimeError):
            check_timed_outputs(diagnostic, hitch_ms=80)
        for flag in flags.split():
            for value in ("", flag + " " + flag, flag + "1"):
                with self.subTest(flag=flag, value=value), self.assertRaises(RuntimeError):
                    check_timed_outputs(log.replace(flag, value))
        for bad in (log + command, log + log, diagnostic, log.replace("--window", ""),
                    log.replace("--window", "--window --fullscreen"), log.replace("--window", "--window --frames-dir ."),
                    log.replace("mixed.wav", "mixed.wav PS2_QA_FIRST_PRESENT_STALL=400")):
            with self.assertRaises(RuntimeError):
                check_timed_outputs(bad)

    def test_motegi_finish_and_replay_need_one_complete_power_on_run(self):
        for program, mode, frames, cycles, route in (
                (desktop.USA, "--ntsc", 18840, 92602467789, check_motegi.SAVE_REPLAY),
                (desktop.EUROPE, "--pal", 16650, 98205783550, check_motegi.PAL_SAVE_REPLAY),
                (desktop.USA, "--ntsc", 5220, 25657393046, check_motegi.PLAY_REPLAY),
                (desktop.EUROPE, "--pal", 5220, 30788864651, check_motegi.PLAY_REPLAY)):
            pictures = frames - (6 if program == desktop.USA else 5)
            command = (f"[run] started with: ps2run {program} --disc game.iso {mode} --frames {frames} "
                       f"--press {' --press '.join(route)} --memcard qa.ps2 --no-record")
            pace = (f"[pace] {pictures} new pictures in {frames} refreshes (one every 1.00); "
                    f"gaps of 1 refresh {pictures-1}, 2 0, 3 0, 4 or more 0; held 0 times\n")
            stop = f"[ee] stopped after {frames} frames, {cycles} cycles: frame limit reached\n"
            for captures in ((True,) if frames == 5220 else (True, False)):
                flags = "PS2_DUMP_AUDIO=chip.wav PS2_EE_LIVE=0"
                if not captures:
                    flags += (" PS2_AUDIO_DUMP=mixed.wav PS2_AUDIO_HEARD=heard.wav PS2_AUDIO_PUSHLOG=pushes.txt"
                              " PS2_FRAME_LOG=frames.txt PS2_NO_LIMIT=0 PS2_PRESENT_TRACE=presents.txt")
                text = (command + (" --frame-every 120 --frames-dir ." if captures else " --window") +
                        f"\n[env] PS2_ variables set: {flags}\n" + pace + stop)
                check_motegi.check_boot(text, program, route, frames, cycles, captures=captures)
                for bad in (text + command, text + stop, text + pace, text + "[state] quick load snapshot",
                            text.replace("chip.wav", "other.wav"),
                            text.replace("--frames-dir .", "--frames-dir other") if captures else
                            text.replace("NO_LIMIT=0", "NO_LIMIT=1"),
                            text.replace("2 0,", "2 1,"),
                            text.replace(mode, "--pal --ntsc"), text.replace("--disc", "--disc x --disc"),
                            text.replace("--no-record", "--no-record --replay hidden.inputs"),
                            text.replace("EE_LIVE=0", "EE_LIVE=0 PS2_TEST_KEYS=60:load"),
                            text.replace("EE_LIVE=0", "EE_LIVE=0 PS2_PAD_SCRIPT=pad.txt"),
                            text.replace("--frames", "--frames 1 --frames"), text.replace(route[0], route[-1]),
                            text.replace(str(cycles), str(cycles+1)), text.replace("frame limit reached", "halt")):
                    with self.assertRaises(RuntimeError):
                        check_motegi.check_boot(bad, program, route, frames, cycles, captures=captures)
                with self.assertRaises(RuntimeError):
                    check_motegi.check_boot(text, program, route, frames, cycles, captures=not captures)

    def test_motegi_capture_set_includes_boot_and_excludes_partial_last_interval(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            image = b"P6\n640 448\n255\n" + bytes(640 * 448 * 3)
            digest = hashlib.sha256(image).hexdigest()
            manifest = folder / "SHA256SUMS"
            original = []
            for frame in range(120, 5221, 120):
                name = f"frame_{frame:05d}.ppm"
                (folder / name).write_bytes(image)
                original.append(f"{digest}  {name}\n")
            manifest.write_bytes("".join(original).encode("ascii"))
            check_motegi.check_captures(folder, 5220, desktop.USA)
            (folder / "frame_05220.ppm").touch()
            with self.assertRaisesRegex(RuntimeError, "unexpected Motegi pictures"):
                check_motegi.check_captures(folder, 5220, desktop.USA)
            (folder / "frame_00120.ppm").unlink()
            with self.assertRaisesRegex(RuntimeError, "unexpected Motegi pictures"):
                check_motegi.check_captures(folder, 5220, desktop.USA)

    def test_motegi_review_preserves_the_original_manifest_on_success_and_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            picture = folder / "frame_00120.ppm"
            manifest = folder / "SHA256SUMS"
            image = b"P6\n640 512\n255\n" + bytes(640 * 512 * 3)
            picture.write_bytes(image)
            with self.assertRaisesRegex(RuntimeError, "manifest"):
                check_motegi.check_captures(folder, 120, desktop.EUROPE)
            self.assertFalse(manifest.exists())
            expected = f"{hashlib.sha256(image).hexdigest()}  {picture.name}\n".encode()
            manifest.write_bytes(expected)
            stamp = manifest.stat().st_mtime_ns
            check_motegi.check_captures(folder, 120, desktop.EUROPE)
            with self.assertRaisesRegex(RuntimeError, "native Motegi picture"):
                check_motegi.check_captures(folder, 120, desktop.USA)
            for bad, reason in ((image[:-1], "native Motegi picture"), (image[:-1]+b"x", "manifest")):
                picture.write_bytes(bad)
                with self.assertRaisesRegex(RuntimeError, reason):
                    check_motegi.check_captures(folder, 120, desktop.EUROPE)
            self.assertEqual((manifest.stat().st_mtime_ns, manifest.read_bytes()), (stamp, expected))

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
    def test_movie_requires_one_regional_boot_and_exact_version(self):
        for program, mode, frames, pictures, decoded, new, old in (
                (desktop.USA, "--ntsc", 2760, 2754, 1166973, 13565977831, 13565977489),
                (desktop.EUROPE, "--pal", 2300, 2295, 1158801, 13565979340, 13565979382)):
            for release, cycles in (("0.1", old), ("1.0", new)):
                stop = f"[ee] stopped after {frames} frames, {cycles} cycles: frame limit reached\n"
                ipu = f"[ipu] commands: 0:1 2:{decoded} 3:10\n"
                pace = (f"[pace] {pictures} new pictures in {frames} refreshes (one every 1.00); "
                        f"gaps of 1 refresh {pictures-1}, 2 0, 3 0, 4 or more 0; held 0 times\n")
                log = (f"[run] started with: ps2run {program} --disc test.iso {mode} --frames {frames} "
                       "--memcard qa.ps2 --no-record\n[mc] card in slot 1: qa.ps2\n"
                       f"{pace}{ipu}{stop}[mc] card use so far: 391 page reads, 0 page writes, 0 block erases\n")
                self.assertEqual(check_movie.check_boot(log, release=release), (program, frames//46, frames-pictures))
                with self.assertRaises(RuntimeError):
                    check_movie.check_boot(log, release="1.0" if release == "0.1" else "0.1")
                folder = Path("captures [1]").resolve()
                absolute = log.replace("slot 1: qa.ps2", f"slot 1: {folder / 'qa.ps2'}")
                check_movie.check_boot(absolute, release=release, folder=folder)
                for bad in (log + stop, log + ipu, log + pace, log.replace(str(cycles), str(cycles+1)),
                            log.replace(str(decoded), str(decoded-1)), log.replace("391 page", "390 page"),
                            log.replace(mode, "--pal --ntsc"), log.replace(mode, mode + " --press 1:a:5"),
                            log.replace("--no-record", "--record race.inputs"), log + "[state] quick save\n",
                            log + "PS2_PAD_SCRIPT=pad.txt\n", log + "PS2_TEST_KEYS=100:load\n",
                            log.replace("--frames", "--frames 1 --frames"), log + "[state] loaded frame 1\n",
                            absolute.replace("captures [1]", "another")):
                    with self.subTest(program=program, release=release, bad=bad), self.assertRaises((RuntimeError, ValueError)):
                        check_movie.check_boot(bad, release=release, folder=folder)

    def test_cpu_movie_capture_settings(self):
        for step in (230, 276):
            log = (f"[run] started with: ps2run --frames-dir . --frame-every {step}\n"
                   "[env] PS2_ variables set: PS2_DUMP_AUDIO=chip.wav PS2_GS=cpu PS2_EE_LIVE=0\n")
            check_movie.check_capture_settings(log, step)
            for bad in (log + log, log.replace(str(step), "23"), log.replace("dir .", "dir old"),
                        log.replace("chip.wav", "mixed.wav"), log.replace("LIVE=0", "LIVE=1"),
                        log.replace("dir .", "dir . --window"), log.replace("cpu", "cpu PS2_GS=gpu"),
                        log.replace("dir .", "dir . --frames-dir ."), log + "[gs] WebGPU unavailable\n"):
                with self.assertRaises(RuntimeError):
                    check_movie.check_capture_settings(bad, step)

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

    def test_quick_rollback_needs_one_failed_load_and_a_read_only_card(self):
        card = Path("player/TouristTrophy.ps2")
        state = card.parent / "states/quick_f000300.state"
        log = ("[run] started with: ps2run SCUS_975.02 --disc TT US.iso --ntsc --memcard TouristTrophy.ps2 "
               "--game-dir player --quick-dir damaged --no-record --frames 600 --misses misses.txt "
               "--frame-every 60 --frames-dir . --window\n"
               "[env] PS2_ variables set: PS2_EE_LIVE=0 PS2_DUMP_AUDIO=chip.wav PS2_AUDIO_DUMP=mixed.wav "
               "PS2_AUDIO_HEARD=heard.wav PS2_AUDIO_PUSHLOG=pushes.txt PS2_TEST_KEYS=480:load\n"
               f"[mc] card in slot 1: {card}\n"
               "[state] quick load failed: state section mismatch at iop\n"
               "[pace] 594 new pictures in 600 refreshes (one every 1.01)\n"
               "[mc] card use so far: 391 page reads, 0 page writes, 0 block erases\n")

        def verify(text):
            check_quick_saves.check_session(text, desktop.USA, "rollback", card, state, 300)

        verify(log)
        for old, new in (("TT US.iso", "--load-state newest"), ("damaged", "player"),
                         ("480:load", "479:load"), ("PS2_EE_LIVE=0", "PS2_PAD_SCRIPT=pad.txt PS2_EE_LIVE=0"),
                         ("chip.wav", "old.wav"), ("594 new", "593 new"), ("0 page writes", "1 page writes"),
                         ("slot 1", "slot 2"), ("at iop", "at iop\n[state] loaded frame 300")):
            with self.subTest(change=new), self.assertRaises(RuntimeError):
                verify(log.replace(old, new))
        with self.assertRaises(RuntimeError):
            verify(log + f"[mc] card in slot 1: {card}\n")

    def test_dry_frame_invalidates_a_clean_timed_summary(self):
        from tools.check_timing import interruptions
        stats = dict(underruns=0, drops=0, discarded_s=0, over100=0, present_over100=0,
                     consumed_s=9, played_s=9, guest_audio_s=9, chip_s=9, mixed_s=9,
                     device_s=9, device_match=True, dry_frames=[])
        self.assertEqual(interruptions(stats), [])
        self.assertTrue(interruptions(dict(stats, dry_frames=[316])))
        self.assertEqual(interruptions(dict(stats, underruns=1, dry_frames=[316])), ["underruns"])

    def test_old_queue_and_priming_are_separate_from_underruns(self):
        log = ("[audio] the device got 12.86 s of sound in 14.22 s; the queue ran dry 0 times "
               "(about 0.00 s of silence in between), 0 samples dropped\n"
               "[audio] 0.064 s of device callbacks priming after quick load\n"
               "[audio] discarded 0.250 s of queued audio on reset\n"
               "[audio] stretching: 12.42 s of game sound played as 12.42 s")
        check_quick_saves.check_audio(log, "rewind", 617152)
        for text, reason in ((log.replace("0.250", "0.263"), "Old audio queued"),
                             (log.replace("0.064", "0.151"), "Audio priming"),
                             (log + "\n[audio] the sound ran dry at frame 316", "interruption"),
                             (log + "\n[audio] the device got 0.00 s", "interruption"),
                             (log + "\n[audio] stretching: 0.00 s", "interruption"),
                             (log + "\n[audio] took no sound", "interruption"),
                             (log.replace("14.22", "0.00"), "interruption"),
                             (log.replace("0.064", "-0.064"), "interruption"),
                             (log.replace("0.250", "nan"), "interruption"),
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
    def test_dummy_video_only_selects_sdl_for_untimed_virtual_controls(self):
        from tools import check_hardware as hardware
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            slot = root / "slot"
            (slot / "game").mkdir(parents=True)
            (slot / "vu").mkdir()
            (slot / "ready.json").touch()
            (slot / "game" / desktop.USA).touch()
            args = ["check_hardware.py", str(slot), "disc.iso", str(root), "--api", "vulkan", "--adapter", "QA"]

            def start(command, *, env, check):
                self.assertEqual(env["PS2_GPU_BACKEND"], "vulkan")
                self.assertEqual(env.get("PS2_SDL_RENDERER"), expected)
                self.assertEqual(env.get("PS2_VU_LIVE_JOBS"), "1" if captures else None)
                out = Path(command[5]) / "laguna-qa"
                out.mkdir()
                (out / "boot.log").write_text(f"[gpu] QA on Vulkan\n[window] presenting through {presenter}\n")

            for driver, captures, expected, presenter in (
                    ("dummy", True, "1", "SDL"), ("dummy", True, "1", "WebGPU"),
                    ("dummy", False, None, "WebGPU"), ("x11", True, None, "WebGPU")):
                error = "SDL presenter" if expected and presenter != "SDL" else "reached cache check"
                with (patch.dict(hardware.os.environ, SDL_VIDEODRIVER=driver),
                      patch.object(sys, "argv", args + (["--captures-only"] if captures else [])),
                      patch.object(hardware.shutil, "which", return_value="clang++"),
                      patch.object(hardware, "valid", return_value=True),
                      patch.object(hardware, "verify_preparation", return_value=(69, 75, PROGRAMS)),
                      patch.object(hardware.subprocess, "run", start),
                      patch.object(hardware, "check_compiler", side_effect=RuntimeError("reached cache check")),
                      self.assertRaisesRegex(RuntimeError, error)):
                    hardware.main()

    def test_checkpoint_version_and_ee_generation_are_independent(self):
        for workload, raster, old_decode, decode in (("pressure", 118037, 9615, 9625), ("wheel", 118026, 9603, 9617)):
            current = race_reference(workload, 12, release="1.0")
            old = race_reference(workload, 12, release="0.1")
            v11 = race_reference(workload, 11, release="0.1")
            self.assertEqual((current.cycles, current.raster, current.decode), (22560842075, raster, decode))
            self.assertEqual((old.cycles, old.raster, old.decode), (22560841697, raster, old_decode))
            self.assertEqual(v11._replace(pcm=old.pcm), old)
            self.assertEqual(len({old.pcm, current.pcm, v11.pcm}), 3)
            self.assertNotEqual(current.geometry, old.geometry)
            report = "[gs] 10 primitives drawn, register writes: 00:1"
            matched = current._replace(geometry=hashlib.sha256(report.encode()).hexdigest())
            self.assertEqual(check_geometry(report, "ride", matched), 10)
            for bad, ref in ((report, old), (report + "\n" + report, matched)):
                with self.assertRaises(RuntimeError):
                    check_geometry(bad, "ride", ref)
            measured = race_reference(workload, 13)  # ps2nr: same picture work, own clock and sound
            self.assertEqual(measured, current._replace(cycles=None, pcm=None))
        for version, release in ((11, "1.0"), (13, "1.0"), (13, "0.1"), (12, None), (11, None)):
            with self.assertRaises(ValueError):
                race_reference("pressure", version, release=release)

    def test_only_old_checkpoints_select_the_old_intel_chain(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "checkpoint.state"
            with path.open("wb") as stream:
                stream.write(b"PS2STATE\x0c\0\0\0")
                stream.truncate(12 + 63*524288)
            for controls in ("pressure", "wheel"):
                base = f"laguna-{controls}"
                self.assertEqual(laguna_recording(path, controls).name, base + "-current.inputs")
                self.assertEqual(laguna_recording(path, controls, release="0.1").name, base + ".inputs")
                with patch.object(hashlib, "sha256") as digest:
                    digest.return_value.hexdigest.return_value = (
                        "0d34af7f6753321d4ba77b7bfd134184e6d41b5c60cefcd77bed35cb9afa805b")
                    self.assertEqual(laguna_recording(path, controls, release="0.1").name, base + "-intel.inputs")
                    self.assertEqual(laguna_recording(path, controls).name, base + "-current.inputs")

    def test_raster_and_decode_must_come_from_one_complete_report(self):
        report = ("[gpu] 558 submits, dispatches: upload 47982 copy_read 0 copy_write 0 load_clut 55088 "
                  "display 558 raster 118037 resolve 0 snapshot 17280 decode 9625\n")
        self.assertEqual(race_dispatches(report), (118037, 9625))
        self.assertEqual(race_dispatches(report.replace("9625", "0")), (118037, 0))
        for bad in ("", report*2, report + "[gpu] 1 submits, dispatches:\n", report.replace("snapshot 17280 ", ""),
                    report.replace("118037", "0"), report.replace("resolve", "raster"),
                    report.replace("9625", "0 decode 9625"), report.replace("9625", "9625x"),
                    report.replace("decode 9625", "other 1")):
            with self.subTest(log=bad), self.assertRaises(RuntimeError):
                race_dispatches(bad)

    def test_race_reference_requires_the_continuous_route_and_its_own_checkpoint(self):
        for workload in ("pressure", "wheel", "tsukuba"):
            pal = workload == "tsukuba"
            program, mode = (desktop.EUROPE, "--pal") if pal else (desktop.USA, "--ntsc")
            first, last, cycles = (4290, 5090, 30022110767) if pal else (4050, 4590, 22560841697)
            route = (*PAL_TSUKUBA, *PAL_DRIVE) if pal else LAGUNA
            controls = "--press " + " --press ".join(route)
            rtc = "" if pal else "--rtc 1797969482"
            profile = "wheel" if workload == "wheel" else "racing-triggers"
            pad = "" if pal else f"PS2_PAD_PROFILE={profile} PS2_PAD_SCRIPT=pad.txt"
            log = (f"[run] started with: ps2run {program} --disc test.iso {mode} --frames {last} "
                   f"--save-state {first}:checkpoint.state {rtc} {controls} --no-record "
                   f"--frames-dir . --frame-every {50 if pal else 30}\n"
                   f"[env] PS2_ variables set: PS2_SCALE=1 PS2_EE_LIVE=0 PS2_DECODE=1 PS2_DUMP_AUDIO=chip.wav {pad}\n"
                   f"[state] saved frame {first} to checkpoint.state (45166 KB)\n"
                   f"[pace] {last-(5 if pal else 6)} new pictures in {last} refreshes\n"
                   f"[ee] stopped after {last} frames, {cycles} cycles: frame limit reached\n")
            check_checkpoint_boot(log, first, last, cycles, workload)
            for bad in (log + "[state] loaded frame 4000\n", log.replace("--no-record", "--replay old.inputs"),
                        log.replace("chip.wav", "mixed.wav"), log.replace("dir .", "dir old"),
                        log.replace(f"{first}:", "4000:"), log.replace(str(cycles), str(cycles+1)),
                        log.replace("PS2_SCALE=1", "PS2_SCALE=2"), log.replace(controls, controls + " --press 1:a:1"),
                        log.replace("--frame-every", "--rtc 1 --frame-every"), log.replace("PS2_DECODE=1", ""),
                        log.replace("PS2_SCALE", "PS2_PAD_PROFILE=classic PS2_SCALE"),
                        log + "PS2_TEST_KEYS=4200:save\n"):
                with self.subTest(workload=workload, log=bad), self.assertRaises(RuntimeError):
                    check_checkpoint_boot(bad, first, last, cycles, workload)

    def test_restored_captures_begin_at_the_next_interval_and_keep_the_original_manifest(self):
        for program, height, first, last, step, count in (
                (desktop.USA, 448, 4050, 4590, 30, 18), (desktop.EUROPE, 512, 4290, 5090, 50, 16)):
            with tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                manifest = folder / "SHA256SUMS"
                names = {}
                for i in range(count):
                    frame = (4080 if height == 448 else 4300) + step * i
                    name = f"frame_{frame:05d}.ppm"
                    data = f"P6\n640 {height}\n255\n".encode() + bytes([i]) * (640 * height * 3)
                    (folder / name).write_bytes(data)
                    names[name] = hashlib.sha256(data).hexdigest()
                lines = [f"{h}  {n}\n" for n, h in names.items()]
                manifest.write_bytes("".join(lines).encode())
                args = folder, program, first, last, step, "race"
                self.assertEqual(native_captures(*args), names)
                expected = hashlib.sha256(manifest.read_bytes()).hexdigest()
                self.assertEqual(native_captures(*args, expected_manifest=expected), names)
                with self.assertRaisesRegex(RuntimeError, "reference"):
                    native_captures(*args, expected_manifest="0"*64)
                for changed in (lines[:-1], lines[::-1], lines + lines[:1]):
                    raw = "".join(changed).encode()
                    manifest.write_bytes(raw)
                    with self.assertRaisesRegex(RuntimeError, "manifest"):
                        native_captures(*args)
                    self.assertEqual(manifest.read_bytes(), raw)
                (folder / f"frame_{first:05d}.ppm").touch()
                with self.assertRaisesRegex(RuntimeError, "unexpected race pictures"):
                    native_captures(*args)

    def test_restore_capture_settings_distinguish_direct_and_predecode(self):
        for step in (30, 50):
            for decode in (0, 1):
                log = (f"[run] started with: ps2run --frame-every {step} --frames-dir .\n"
                       f"[env] PS2_ variables set: PS2_SCALE=1 PS2_DECODE={decode} "
                       "PS2_DUMP_AUDIO=chip.wav PS2_EE_LIVE=0\n")
                check_capture_settings(log, step, decode)
                with self.assertRaises(RuntimeError):
                    check_capture_settings(log, step, not decode)
                for bad in (log + log, log.replace(str(step), "10"), log.replace("dir .", "dir old"),
                            log.replace("chip.wav", "mixed.wav"), log.replace("SCALE=1", "SCALE=2"),
                            log.replace("LIVE=0", "LIVE=1"), log.replace("dir .", "dir . --frames-dir ."),
                            log.replace("PS2_SCALE", "PS2_DECODE=0 PS2_SCALE")):
                    with self.assertRaises(RuntimeError):
                        check_capture_settings(bad, step, decode)

    def test_restored_benchmark_rejects_mixed_sessions_and_inputs(self):
        for pal in (False, True):
            recording = None if pal else Path("laguna-pressure.inputs")
            first, last, cycles = (4290, 5090, 30022110767) if pal else (4050, 4590, 22560841697)
            program, mode = (desktop.EUROPE, "--pal") if pal else (desktop.USA, "--ntsc")
            controls = "--press " + " --press ".join(PAL_DRIVE) if pal else "--replay laguna-pressure.inputs"
            command = (f"[run] started with: ps2run {program} --disc test.iso {mode} --frames {last} "
                       f"--load-state checkpoint.state {controls} --no-record\n")
            load = f"[state] loaded frame {first}\n"
            chain = "" if pal else "[replay] same to the end: frames 4050 to 4590, 36 checkpoints all equal\n"
            pace = f"[pace] {last-first} new pictures in {last-first} refreshes (pace: off)\n"
            stop = f"[ee] stopped after {last} frames, {cycles} cycles: frame limit reached\n"
            log = command + load + chain + pace + stop
            check_restored_ride(log, first, last, cycles, recording)
            replay = log.replace(stop, "[ee] halted: the replay is over\n" + stop)
            if pal:
                with self.assertRaisesRegex(RuntimeError, "EE halt"):
                    check_restored_ride(replay, first, last, cycles, recording)
            else:
                check_restored_ride(replay, first, last, cycles, recording)
            with self.assertRaisesRegex(RuntimeError, "EE halt"):
                check_restored_ride(log.replace(stop, "[ee] halted: deadlock\n" + stop),
                                    first, last, cycles, recording)
            renamed = log.replace("checkpoint.state", "other.state")
            check_restored_ride(renamed, first, last, cycles, recording, state=Path("dir/other.state"))
            for bad in (command + log, log + stop, log + pace, log + load, log + "[mc] card in slot 2: qa.ps2\n",
                        renamed, log + "[state] quick save extra.state\n", log + "PS2_TEST_KEYS=1:load\n",
                        log.replace("--no-record", "--no-record --rtc 123"),
                        log.replace(str(cycles), str(cycles+1)), log.replace("frame limit reached", "missing code"),
                        log.replace(controls, controls + " --press 4400:start:1"),
                        log.replace("square", "cross") if pal else log.replace("36 checkpoints", "35 checkpoints"),
                        log.replace("--press", "--replay") if pal else log.replace("pressure", "wheel")):
                with self.subTest(pal=pal, log=bad), self.assertRaises(RuntimeError):
                    check_restored_ride(bad, first, last, cycles, recording)

    def test_recordings_have_identical_controls_and_complete_checkpoints(self):
        for controls in ("pressure", "wheel"):
            recordings = []
            for suffix in ("", "-intel", "-current"):
                name = f"laguna-{controls}{suffix}.inputs"
                lines = Path(__file__).with_name(name).read_text(encoding="ascii").splitlines()
                self.assertIn(f"program {desktop.PROGRAM}", lines)
                self.assertIn("start state checkpoint.state frame 4050", lines)
                self.assertEqual(lines[-1], "e 4590")
                hashes = [line for line in lines if line.startswith("h ")]
                self.assertEqual([int(line.split()[1]) for line in hashes], list(range(4065, 4591, 15)))
                self.assertTrue(all(re.fullmatch(r"h \d+ [a-f0-9]{8}", line) for line in hashes))
                recordings.append(([line for line in lines if not line.startswith("h ")], hashes))
            (original, standard), (alternate, intel), (current, updated) = recordings
            self.assertEqual(original, alternate)
            self.assertEqual(standard[:2], intel[:2])
            self.assertNotEqual(standard[2], intel[2])
            self.assertEqual(current, ["rtc 1797969482" if line.startswith("rtc ") else line for line in original])
            self.assertTrue(all(a != b for a, b in zip(standard, updated, strict=True)))
            self.assertFalse(any(line.startswith(("disc ", "recorded ", "game-dir ")) for line in current))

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
