"""Paired GPU benchmarks: USA Laguna (recording) or PAL Tsukuba (scripted pad)."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import NamedTuple

from field_audio import race_reference as measured_ride, verify_race
from probe import check_compiler, check_frame_halt
from translate import EUROPE, USA, fingerprint, program_in


class RaceReference(NamedTuple):
    cycles: int
    geometry: str
    pcm: str
    raster: int
    decode: int


LAGUNA_CYCLES = {"0.1": 22560841697, "1.0": 22560842075}  # EE stop for the nine seconds following the Laguna 4050 checkpoint


# The versions with the old engine. A v12 state can come from either generation. Keep the saved EE clock,
# register summary, continuous audio and native-scale dispatch counts together.
WORKLOADS = {
    "pressure": RaceReference(LAGUNA_CYCLES["1.0"],
        "d238cc7d3af846b763032c9c4fb24f8f4711e9f466c69b790cb2902650c13944",
        "59ce19aa91113263ea357d154e77aa293897896c0299cfb165146c534b385fc0", 118037, 9625),
    "wheel": RaceReference(LAGUNA_CYCLES["1.0"],
        "ea64f259cd6913b1b081f27d77b2304da74d33201f5ebb68c79e40f1de1c8cfd",
        "6901356bd929f543c5a178410e90a13436260bfa01e244c9f705ef1042b49ba3", 118026, 9617),
}
LEGACY_WORKLOADS = {
    "pressure": RaceReference(LAGUNA_CYCLES["0.1"],
        "7e82439cfa9f8df0fb83c1ecccb4861295495ae1f746047de721abd8709203e8",
        "dea2e86f305b9bd04d93ae69787dd59f3adbb9e30d02c44e2e6dc4ea3065e5b4", 118037, 9615),
    "wheel": RaceReference(LAGUNA_CYCLES["0.1"],
        "b7a6dc6e63be8b62698143958b0b4389e53d5bb75095558b4a181d070a407da5",
        "c1ef151662d7781174c9fe2aa89efb2ffb47b67753eb77b01be3e864afa3c9b4", 118026, 9603),
    "tsukuba": RaceReference(30022110767,
        "abf6e76122957128dacf8275ca9a7d52b777bb059c2cf57ea319e54bc22e444b",
        "eef307b347549b828847f23ce38f5769db2c874d5010a5c92713412103d668e2", 185390, 15153),
}

# v11 omitted the last reverb step. The v12 checkpoint must instead match
# the entire tail of a continuous ride, including its first stereo frame.
V11_PCM = {
    "pressure": "6e3406ebd532442e104a0f80c84940d8ad57156ac6a39cabaff9a42128c2db0f",
    "wheel": "f79b5f63418579419b973d448e489072afc2217e6c77b0ea8a698f79b395f68d",
    "tsukuba": "7e747cbd4abfc4f0c6470089d5fe613d62a421d5dee3a361041c3b3427f57261",
}


# Populate only after independent retail runs agree on the absolute cycles and digest.
# Matching a restore to its own uninterrupted run is a separate comparison.
V13_RIDES = {}


def race_reference(workload, version, *, release=None):
    """release: a key of retail_clocks.RELEASED. None: a ps2nr checkpoint, whose clock and sound come from its own uninterrupted ride."""
    if release is None:
        if version != 13:
            raise ValueError("Expected a ps2nr v13 race checkpoint; v11 and v12 need the released version")
        return (WORKLOADS.get(workload) or LEGACY_WORKLOADS[workload])._replace(cycles=None, pcm=None)
    if version == 11 and release == "0.1":
        return LEGACY_WORKLOADS[workload]._replace(pcm=V11_PCM[workload])
    if version != 12:
        raise ValueError("Expected a v12 race checkpoint; v11 requires release 0.1")
    if release == "1.0" and workload not in WORKLOADS:
        raise ValueError(f"No verified 1.0.x race reference for {workload}")
    return {"0.1": LEGACY_WORKLOADS, "1.0": WORKLOADS}[release][workload]


def checkpoint_version(state):
    with state.open("rb") as stream:
        header = stream.read(12)
    version = int.from_bytes(header[8:], "little")
    if len(header) != 12 or header[:8] != b"PS2STATE" or version not in (11, 12, 13):
        raise ValueError(f"Expected a v11, v12 or v13 race checkpoint: {state}")
    return version


def laguna_recording(state, controls, *, release=None):
    """Choose the recording by the original boot, even when replaying on another GPU."""
    # Two 512 KiB EE slices in the Intel DX12 boot differ from the RTX
    # reference. Replay samples them at 4083 and 4094, before the first
    # trigger input. Keep all 36 chained checks in both cases.
    digest = hashlib.sha256()
    with state.open("rb") as stream:
        for index in (51, 62):
            stream.seek(12 + index * 524288)
            data = stream.read(524288)
            if len(data) != 524288:
                raise ValueError(f"Truncated Laguna checkpoint: {state}")
            digest.update(data)
    variant = "-current"
    if release == "0.1":
        intel = digest.hexdigest() == "0d34af7f6753321d4ba77b7bfd134184e6d41b5c60cefcd77bed35cb9afa805b"
        variant = "-intel" if intel else ""
    return Path(__file__).resolve().parents[1] / f"tests/laguna-{controls}{variant}.inputs"


def run_flags(log):
    starts = re.findall(r"^\[run\] started with: (.+)$", log, re.M)
    settings = re.findall(r"^\[env\] PS2_ variables set: (.+)$", log, re.M)
    if len(starts) != 1 or len(settings) != 1:
        raise RuntimeError("Expected one launch command and environment")
    return starts[0].split(), settings[0].split()


class DeviceReport(NamedTuple):
    pushed: float
    elapsed: float
    consumed: float
    played: float


def clean_device_report(log):
    """Read the device summary only when the session has no contrary audio events."""
    device = re.findall(r"^\[audio\] the device got (\d+\.\d+) s of sound in (\d+\.\d+) s; "
                        r"the queue ran dry 0 times \(about 0\.00 s of silence in between\), "
                        r"0 samples dropped$", log, re.M)
    stretch = re.findall(r"^\[audio\] stretching: (\d+\.\d+) s of game sound played as "
                         r"(\d+\.\d+) s(?:, |$)", log, re.M)
    if (len(device) != 1 or len(stretch) != 1 or log.count("the device got ") != 1 or
            log.count("stretching: ") != 1 or "the sound ran dry at frame " in log or
            "device stopped consuming" in log or "took no sound" in log):
        return None
    report = DeviceReport(*map(float, (*device[0], *stretch[0])))
    if report.elapsed > 0:
        return report


def check_timed_outputs(log, *, hitch_ms=None):
    """Tie the timing traces to this capped run, even when older files are present."""
    args, flags = run_flags(log)
    expected = ["PS2_AUDIO_DUMP=mixed.wav", "PS2_AUDIO_HEARD=heard.wav", "PS2_AUDIO_PUSHLOG=pushes.txt",
                "PS2_DUMP_AUDIO=chip.wav", "PS2_EE_LIVE=0", "PS2_FRAME_LOG=frames.txt",
                "PS2_NO_LIMIT=0", "PS2_PRESENT_TRACE=presents.txt"]
    keys = tuple(f.split("=")[0] + "=" for f in expected) + ("PS2_HITCH_LOG=", "PS2_QA_FIRST_PRESENT_STALL=")
    if hitch_ms:
        expected.append(f"PS2_HITCH_LOG={hitch_ms}")
    if (args.count("--window") + args.count("--fullscreen") != 1 or
            {"--frames-dir", "--frame-every"}.intersection(args) or
            sorted(f for f in flags if f.startswith(keys)) != sorted(expected)):
        raise RuntimeError("Expected a capped window run with the selected frame, presentation and audio traces")
    return args, flags


def capture_flags(log, step):
    """Return one boot's settings after verifying where and when it saved images."""
    args, flags = run_flags(log)
    for key, value in (("--frame-every", str(step)), ("--frames-dir", ".")):
        if args.count(key) != 1 or args[-1] == key or args[args.index(key)+1] != value:
            raise RuntimeError(f"Unexpected capture option {key}")
    return args, flags


def native_captures(folder, program, first, last, step, label, *, expected_manifest=None):
    """Check all native PPMs after the starting frame against the original manifest."""
    names = [f"frame_{n:05d}.ppm" for n in range((first // step + 1) * step, last + 1, step)]
    if not names or sorted(p.name for p in folder.glob("frame_*.ppm")) != names:
        raise RuntimeError(f"Incomplete or unexpected {label} pictures: {folder}")
    height = 512 if program == EUROPE else 448
    header = f"P6\n640 {height}\n255\n".encode("ascii")
    hashes = {}
    for name in names:
        image = (folder / name).read_bytes()
        if not image.startswith(header) or len(image) != len(header) + 640 * height * 3:
            raise RuntimeError(f"Invalid native {label} picture: {name}")
        hashes[name] = hashlib.sha256(image).hexdigest()
    path = folder / "SHA256SUMS"
    manifest = "".join(f"{digest}  {name}\n" for name, digest in hashes.items()).encode("ascii")
    if not path.is_file() or path.read_bytes() != manifest:
        raise RuntimeError(f"Missing or different {label} capture manifest: {path}")
    if expected_manifest is not None and hashlib.sha256(manifest).hexdigest() != expected_manifest:
        raise RuntimeError(f"Different {label} pictures from the reference: {folder}")
    return hashes


def check_geometry(log, out, reference):
    reports = list(re.finditer(r"^\[gs\] (\d+) primitives drawn, register writes: .+$", log, re.M))
    if len(reports) != 1 or hashlib.sha256(reports[0][0].encode()).hexdigest() != reference.geometry:
        raise RuntimeError(f"Different primitive or GS register counts in {out}")
    return int(reports[0][1])


def race_dispatches(log):
    """Keep the texture path and raster work tied to one complete GPU report."""
    reports = re.findall(r"^\[gpu\] .*dispatches:.*$", log, re.M)
    if len(reports) == 1:
        report = re.fullmatch(r"\[gpu\] [1-9]\d* submits, dispatches: upload \d+ copy_read \d+ copy_write \d+ "
                              r"load_clut \d+ display \d+ raster ([1-9]\d*) resolve \d+ snapshot \d+ decode (\d+)",
                              reports[0])
        if report:
            return int(report[1]), int(report[2])
    raise RuntimeError("Expected one complete race GPU dispatch report")


def check_restored_ride(log, first, last, cycles, recording, *, state=Path("checkpoint.state")):
    """Require one cardless restore and the intended controller input for the entire ride."""
    from routes import PAL_DRIVE
    pal = recording is None
    check_frame_halt(log, replay=not pal)
    program, mode = (EUROPE, "--pal") if pal else (USA, "--ntsc")
    commands = re.findall(r"^\[run\] started with: (.*)$", log, re.M)
    args = commands[0].split() if len(commands) == 1 else []
    frames = last - first
    if (args[1:3] != [program, "--disc"] or args.count("--disc") != 1 or
            [a for a in args if a in ("--ntsc", "--pal")] != [mode] or
            args.count("--load-state") != 1 or args[-1] == "--load-state" or
            args[args.index("--load-state")+1] != state.name or args.count("--no-record") != 1 or
            {"--save-state", "--memcard", "--record", "--rtc"}.intersection(args) or
            any(marker in log for marker in ("[mc] card", "PS2_PAD_SCRIPT=", "PS2_TEST_KEYS=",
                                             "[state] quick ", "[state] saved frame ")) or
            args.count("--frames") != 1 or args[-1] == "--frames" or args[args.index("--frames")+1] != str(last) or
            re.findall(r"^\[state\] loaded frame (.*)$", log, re.M) != [str(first)] or
            re.findall(r"^\[ee\] stopped after (.*)$", log, re.M) !=
            [f"{last} frames, {cycles} cycles: frame limit reached"] or
            re.findall(r"^\[pace\] (\d+ new pictures in \d+ refreshes)\b", log, re.M) !=
            [f"{frames} new pictures in {frames} refreshes"]):
        raise RuntimeError("Unexpected race checkpoint, card, clock or picture count")
    if pal:
        if ("--replay" in args or args.count("--press") != len(PAL_DRIVE) or
                re.findall(r"--press (\S+)", commands[0]) != list(PAL_DRIVE)):
            raise RuntimeError("Unexpected Tsukuba throttle or brake input")
    elif ("--press" in args or args.count("--replay") != 1 or args[-1] == "--replay" or
          args[args.index("--replay")+1] != recording.name or
          re.findall(r"^\[replay\] same to the end: (.*)$", log, re.M) !=
          [f"frames {first} to {last}, 36 checkpoints all equal"]):
        raise RuntimeError("Expected the selected Laguna recording and all 36 matching checkpoints")


def presentation_fault(stats, pictures):
    """Compare actual window output to the expected guest pictures, excluding blank boot refreshes."""
    api = stats["presenter"]
    if api not in ("SDL", "WebGPU"):
        return "missing or unknown guest presenter"
    minimum = (4 * pictures + 4) // 5 if api == "SDL" else pictures
    returns = stats.get("presents", 0)
    if stats["displays"] != pictures or not minimum <= returns <= pictures:
        return (f"{stats['displays']}/{pictures} displays, {returns} {api} returns "
                f"(expected {minimum}–{pictures})")
    return None


def check_adapter(log, api, expected=None, *, automatic=False):
    """Require hardware on the requested API and, when specified, the named adapter."""
    names = {"dx12": "Direct3D 12", "vulkan": "Vulkan", "metal": "Metal"}
    adapters = re.findall(r"^\[gpu\] (.*?) on (Vulkan|Direct3D 12|Metal)$", log, re.M)
    if (not adapters or (not automatic and len(adapters) != 1) or
            adapters[-1][1] != names[api] or "[gs] WebGPU unavailable" in log):
        raise RuntimeError(f"Expected {names[api]}, observed {adapters}")
    name = adapters[-1][0]
    software = ("llvmpipe", "lavapipe", "swiftshader", "microsoft basic render driver")
    if not name.strip() or name == "no device" or any(tag in name.casefold() for tag in software):
        raise RuntimeError(f"Expected a hardware adapter, observed {name!r}")
    if expected is not None and (not expected.strip() or expected.casefold() not in name.casefold()):
        raise RuntimeError(f"Expected hardware matching {expected!r}, observed {name!r}")
    return name


def shader_startup(log, api, quick, *, compiler=None, old_fxc=False):
    """Validate the selected compiler and return the scales actually prepared before play."""
    reports = re.findall(r"^\[gpu\] Direct3D 12 shader compiler:(.*)$", log, re.M)
    if api == "dx12":
        match = re.fullmatch(r" (DXC|FXC) \(PS2_DX12_COMPILER=fxc\|dxc picks\)", reports[0]) if len(reports) == 1 else None
        if not match or (compiler and compiler != match[1].lower()):
            raise RuntimeError(f"Unexpected Direct3D 12 shader compiler: {reports}")
        selected = match[1]
    elif reports or compiler:
        raise RuntimeError(f"Unexpected Direct3D 12 shader compiler on {api}")
    else:
        selected = None
    prepared = re.findall(r"^\[gpu\] prepared (.*)$", log, re.M)
    # FXC skips inactive scales by default from 1.0.1. On the other paths
    # GPU buffer limits can exclude the top one or two scales.
    skip = quick or (selected == "FXC" and not old_fxc)
    scales = ["2x programs", "3x programs", "4x programs"]
    if prepared != scales[:len(prepared)] or (not prepared) != skip:
        raise RuntimeError(f"Unexpected shader preparation: {selected}, {prepared}")
    return selected, [entry.split()[0] for entry in prepared]


def race_display(log, api, adapter, presenter, mode, latency, *, height, sampling, quick, timer, hitch_ms,
                 low_power, compiler=None, old_fxc=False):
    """Match the selected GPU, presenter and VSync to a single timed ride."""
    name = check_adapter(log, api, adapter)
    # Metal is selected through Auto and may omit the forced API report.
    reported = re.findall(r"^\[gpu\] graphics API: (.+?)(?: \(.*\))?$", log, re.M)
    expected = {"dx12": "Direct3D 12", "vulkan": "Vulkan", "metal": "Metal"}[api]
    if reported != [expected] and not (api == "metal" and not reported):
        raise RuntimeError(f"Unexpected race graphics API: {reported}")
    settings = re.findall(r"^\[env\] PS2_ variables set: (.+)$", log, re.M)
    flags = settings[0].split() if len(settings) == 1 else []
    requested = ["PS2_EE_LIVE=0", "PS2_NO_LIMIT=0", f"PS2_PRESENT_MODE={mode}", "PS2_SCALE=1",
                 "PS2_WINDOW_SIZE=1280x720", f"PS2_FRAME_TIMER={int(timer)}",
                 f"PS2_DECODE={int(sampling == 'predecode')}"]
    if quick:
        requested.append("PS2_PREWARM_STANDARD=0")
    if low_power:
        requested.append("PS2_GPU_LOW_POWER=1")
    if hitch_ms:
        requested.append(f"PS2_HITCH_LOG={hitch_ms}")
    if api != "metal":
        requested.append(f"PS2_GPU_BACKEND={api}")
    if compiler:
        requested.append(f"PS2_DX12_COMPILER={compiler}")
    if presenter == "sdl":
        requested.append("PS2_SDL_RENDERER=1")
    elif latency:
        requested.append(f"PS2_FRAME_LATENCY={latency}")
    keys = ("PS2_EE_LIVE=", "PS2_NO_LIMIT=", "PS2_PRESENT_MODE=", "PS2_SCALE=", "PS2_GPU_BACKEND=",
            "PS2_GS=", "PS2_SDL_RENDERER=", "PS2_FRAME_LATENCY=", "PS2_WINDOW_SIZE=", "PS2_FRAME_TIMER=",
            "PS2_DECODE=", "PS2_PREWARM_STANDARD=", "PS2_HITCH_LOG=", "PS2_GPU_SUBMIT_THREAD=", "PS2_AUTO_SCALE=",
            "PS2_GPU_LOW_POWER=", "PS2_PREWARM_ULTRA=", "PS2_PACE=", "PS2_QA_FIRST_PRESENT_STALL=",
            "PS2_DX12_COMPILER=")
    if sorted(f for f in flags if f.startswith(keys)) != sorted(requested):
        raise RuntimeError("Unexpected race renderer, frame cap, scale or presentation request")
    if (re.findall(r"^\[video\] requested (.*)$", log, re.M) != ["1280x720, SDL 1280x720, windowed"] or
            re.findall(r"^\[video\] render (.*)$", log, re.M) != [f"1x 640x{height}"]):
        raise RuntimeError("Unexpected race window or render size")
    selected, scales = shader_startup(log, api, quick, compiler=compiler, old_fxc=old_fxc)
    actual = re.findall(r"^\[window\] presenting through (.*)$", log, re.M)
    first = re.findall(r"^\[startup\] first (\w+) guest present returned [\d.]+ ms after main$", log, re.M)
    if first != actual:
        raise RuntimeError("First presentation does not match the selected presenter")
    drivers = re.findall(r"^\[window\] SDL driver (.*)$", log, re.M)
    surfaces = re.findall(r"^\[gpu\] presenting with (.*)$", log, re.M)
    if presenter == "sdl":
        if (actual != ["SDL"] or surfaces or len(drivers) != 1 or
                not drivers[0].endswith(f", vsync flag {int(mode == 'fifo')}")):
            raise RuntimeError("Unexpected SDL presenter or VSync flag")
    elif (actual != ["WebGPU"] or drivers or len(surfaces) != 1 or
          not re.fullmatch(rf"{mode.title()} \(the surface offers .+\), frame latency {latency or 'default'}",
                           surfaces[0])):
        raise RuntimeError("Unexpected WebGPU presenter, VSync or frame latency")
    return name, selected, scales


def check_race_display(*args, **kwargs):
    """Keep the adapter-only result for archived run reviews."""
    return race_display(*args, **kwargs)[0]


def speed_fault(intervals, wall_s, hz):
    """Compare measured frame intervals with guest time, independent of audio stretching."""
    if intervals <= 0 or hz not in (50, 60) or not 0 < wall_s < float("inf"):
        raise RuntimeError("Invalid elapsed time, interval count or refresh rate")
    # FrameLog reports hundredths of a millisecond. Use integral microseconds
    # so both boundaries of the 1% elapsed-time tolerance are inclusive.
    if not 990000 * intervals <= round(wall_s * 1000000) * hz <= 1010000 * intervals:
        return f"{intervals / hz:.5f} guest seconds in {wall_s:.5f} wall seconds at {hz} Hz"


def interruptions(stats):
    """Include actual audio output, even if a stopped callback never counted an underrun."""
    failures = [k for k in ("underruns", "drops", "discarded_s", "over100", "present_over100") if stats[k]]
    if stats.get("dry_frames") and not stats["underruns"]:
        failures.append("dry frames despite zero reported underruns")
    # Allow for two-decimal log precision and the final queued block. Compare
    # consumed to guest time, played to stretched output, not to one another.
    if (stats["consumed_s"] is None or stats["played_s"] is None or
            abs(stats["guest_audio_s"] - stats["chip_s"]) > 0.006 or
            not -0.006 <= stats["chip_s"] - stats["consumed_s"] <= 0.15 or
            abs(stats["played_s"] - stats["mixed_s"]) > 0.006 or
            not stats["device_match"] or
            abs(stats["device_s"] - stats["mixed_s"]) > 0.1):
        failures.append("device audio")
    return failures


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("runner", type=Path)
    p.add_argument("disc", type=Path)
    p.add_argument("game", type=Path)
    p.add_argument("state", type=Path, help="USA Laguna at 4050 or PAL Tsukuba at 4290, 1×")
    p.add_argument("cache", type=Path, help="copy of a warmed race cache to use as baseline")
    p.add_argument("--rounds", type=int, default=3)
    p.add_argument("--input", choices=LEGACY_WORKLOADS, default="pressure", help="USA triggers/wheel or PAL throttle/brake")
    p.add_argument("--release", choices=("0.1", "1.0"), help="the checkpoint and runner are of this released version, not of ps2nr")
    p.add_argument("--require-continuity", action="store_true",
                   help="finish the matrix, then fail on audio loss or frame/present gaps over 100 ms")
    p.add_argument("--require-speed", action="store_true",
                   help="fail if elapsed time differs from the original rate by more than 1%%")
    devices = p.add_mutually_exclusive_group()
    devices.add_argument("--devices", nargs="+", choices=("low", "high"), default=["low", "high"])
    devices.add_argument("--adapter", help="require this substring in the selected GPU name")
    p.add_argument("--low-power", action="store_true", help="request the low-power GPU with --adapter")
    p.add_argument("--apis", nargs="+", choices=("dx12", "vulkan", "metal"), default=["dx12", "vulkan"])
    p.add_argument("--dx12-compiler", choices=("dxc", "fxc"), help="require this compiler on Direct3D 12")
    p.add_argument("--old-fxc", action="store_true", help="expect the pre-1.0.1 FXC startup policy")
    p.add_argument("--cold", action="store_true", help="also pair an empty VU cache with its next run")
    p.add_argument("--timer-off", action="store_true")
    p.add_argument("--hitch-ms", type=int, help="diagnostic only: trace slow frames and disable async submission")
    startup = p.add_mutually_exclusive_group()
    startup.add_argument("--single-scale", action="store_true", help="skip initial compilation of 2×–4× pipelines")
    startup.add_argument("--compare-startup", action="store_true", help="pair standard and quick startup")
    p.add_argument("--latency", type=int, choices=range(1, 9), help="WebGPU maximum queued frames")
    p.add_argument("--sampling", nargs="+", choices=("predecode", "direct"), default=["predecode"])
    p.add_argument("--presenters", nargs="+", choices=("standard", "sdl"), default=["standard", "sdl"])
    p.add_argument("--modes", nargs="+", choices=("immediate", "fifo"), default=["immediate", "fifo"])
    args = p.parse_args()
    if args.adapter is not None:
        if not args.adapter.strip():
            p.error("Expected a non-empty adapter name")
        args.devices = ["low" if args.low_power else "default"]
    elif args.low_power:
        p.error("--low-power requires --adapter")
    if "metal" in args.apis and sys.platform != "darwin":
        p.error("Metal requires macOS")
    if (args.dx12_compiler or args.old_fxc) and "dx12" not in args.apis:
        p.error("Direct3D 12 compiler options require dx12 in --apis")
    pal = args.input == "tsukuba"
    program = EUROPE if pal else USA
    if program_in(args.game) != program:
        p.error(f"This benchmark requires {program}")
    version = checkpoint_version(args.state)
    reference = race_reference(args.input, version, release=args.release)
    if pal:
        from routes import PAL_DRIVE, presses
        recording = None
        route = ["--route", "idle", *presses(PAL_DRIVE)]
        first, last, height = 4290, 5090, 512
    else:
        recording = laguna_recording(args.state, args.input, release=args.release)
        route = ["--replay", recording]
        first, last, height = 4050, 4590, 448
    frames = last - first
    compiler = shutil.which(os.environ.get("CXX", "clang++"))
    if not compiler or args.rounds < 1:
        p.error("Select a positive round count and add clang++ to PATH")
    if args.hitch_ms is not None and args.hitch_ms <= 0:
        p.error("Select a positive hitch threshold")
    stage = Path(tempfile.mkdtemp(prefix="timing-", dir=args.game.resolve()))
    print(stage, flush=True)
    shutil.copyfile(args.game / program, stage / program)
    print("Runner", fingerprint(args.runner), "state", fingerprint(args.state), flush=True)
    startup_modes = (False, True) if args.compare_startup else (args.single_scale,)
    matrix = [(device, api, presenter, mode, sampling, quick) for device in args.devices for api in args.apis
              for presenter in args.presenters for mode in args.modes for sampling in args.sampling
              for quick in startup_modes]
    trials = []
    if args.cold:
        for device in args.devices:
            for api in args.apis:
                trials.extend((0, phase, (device, api, "standard", "immediate", "predecode", args.single_scale))
                              for phase in ("cold", "repeat"))
    for i in range(args.rounds):
        trials.extend((i+1, "warm", case) for case in (reversed(matrix) if i % 2 else matrix))
    # Replay latched values: the SDL script is sampled asynchronously in threaded play.
    columns = None
    built = {}
    interrupted_runs = []
    speed_failures = []
    output_failures = []
    recording_v13 = None
    if version == 13:
        if args.state.name != "checkpoint.state":
            p.error("Use checkpoint.state alongside the uninterrupted v13 chip recording and push log")
        recording_v13 = measured_ride(args.state.parent, first, last, pal)
        reference = reference._replace(cycles=recording_v13[0], pcm=hashlib.sha256(recording_v13[1]).hexdigest())
        print(f"Measured v13 {args.input}: {reference.cycles} cycles, PCM {reference.pcm}", flush=True)
        if (reference.cycles, reference.pcm) != V13_RIDES.get(args.input):
            output_failures.append(f"Unverified absolute v13 reference for {args.input}")
    for number, phase, (device, api, presenter, mode, sampling, quick) in trials:
        run = f"{number}-{device}-{api}-{presenter}-{mode}-{sampling}-{phase}"
        if quick:
            run += "-quick"
        print(run, flush=True)
        if phase == "warm":
            cache = stage / f"vu-{run}"
            shutil.copytree(args.cache, cache, ignore=shutil.ignore_patterns("work-*"))
        else:
            cache = stage / f"vu-{device}-{api}"
            if phase == "repeat" and cache not in built:
                output_failures.append(f"{run}: no completed cold run to compare")
                continue
        env = dict(os.environ, PS2_VU_CXX=compiler, PS2_SCALE="1", PS2_GPU_BACKEND=api,
                    PS2_DECODE="1" if sampling == "predecode" else "0",
                    PS2_PRESENT_MODE=mode, PS2_WINDOW_SIZE="1280x720", PS2_FRAME_TIMER="0" if args.timer_off else "1")
        if api == "metal":
            # Metal is selected by the native macOS backend in Auto.
            env.pop("PS2_GPU_BACKEND")
        for key in ("PS2_GS", "PS2_GPU_LOW_POWER", "PS2_SDL_RENDERER", "PS2_EXACT_GS_READS",
                    "PS2_PREWARM_STANDARD", "PS2_FRAME_LATENCY", "PS2_PACE", "PS2_AUDIO_WAIT_VIDEO",
                    "PS2_QA_FIRST_PRESENT_STALL", "PS2_VU_CHECK", "PS2_VU_INTERPRET", "PS2_DX12_COMPILER"):
            env.pop(key, None)
        shader = args.dx12_compiler if api == "dx12" else None
        if shader:
            env["PS2_DX12_COMPILER"] = shader
        if args.latency and presenter == "standard":
            env["PS2_FRAME_LATENCY"] = str(args.latency)
        if quick:
            env["PS2_PREWARM_STANDARD"] = "0"
        if device == "low":
            env["PS2_GPU_LOW_POWER"] = "1"
        if presenter == "sdl":
            env["PS2_SDL_RENDERER"] = "1"
        diagnostic = ["--hitch-ms", str(args.hitch_ms)] if args.hitch_ms else []
        start = time.monotonic()
        result = subprocess.run([sys.executable, "-B", Path(__file__).with_name("routes.py"),
                                 args.runner, args.disc, stage, "--desktop", *route, "--timed",
                                 "--frames", str(last), "--cache", cache, "--resume", args.state, *diagnostic],
                                 env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        elapsed = time.monotonic() - start
        if result.returncode:
            # With zero or one present there is no interval to put in the CSV.
            # Keep the failing route and diagnostic, and still run independent pairs.
            failure = stage / f"{run}.log"
            failure.write_text(result.stdout + result.stderr, encoding="utf-8")
            output_failures.append(f"{run}: route failed ({result.returncode}), see {failure}")
            print(output_failures[-1], flush=True)
            continue
        out = Path(result.stdout.splitlines()[0].removeprefix("Route: "))
        log = (out / "boot.log").read_text(errors="replace")
        check_timed_outputs(log, hitch_ms=args.hitch_ms)
        adapter, selected, scales = race_display(
            log, api, args.adapter or ("Intel" if device == "low" else "NVIDIA"),
            presenter, mode, args.latency, height=height, sampling=sampling, quick=quick,
            timer=not args.timer_off, hitch_ms=args.hitch_ms, low_power=device == "low",
            compiler=shader, old_fxc=args.old_fxc or args.release == "0.1")
        primitives = check_geometry(log, out, reference)
        actual_raster, actual_decode = race_dispatches(log)
        if (actual_raster, actual_decode) != (reference.raster, reference.decode if sampling == "predecode" else 0):
            raise RuntimeError(f"Unexpected texture sampling path in {out}")
        check_restored_ride(log, first, last, reference.cycles, recording, state=args.state)
        print(result.stdout.strip(), flush=True)
        stats = json.loads((out / "timing.json").read_text())
        # Per-refresh diagnostics stay in timing.json. Keep results.csv
        # columns identical between uninterrupted and stalled runs.
        stats.pop("audio_gaps", None)
        stats.pop("slow_returns_ms", None)
        compiled, last_batch = check_compiler(log, cache, phase == "cold",
                                              built[cache] if phase == "repeat" else None)
        if phase == "cold":
            built[cache] = compiled
        if phase == "cold" and not stats["interpreted"]:
            raise RuntimeError(f"Expected a cold vector cache: {out}")
        timer_used = "[window] High resolution frame timer" in log
        if args.timer_off and timer_used:
            raise RuntimeError(f"High resolution timer active during fallback test: {out}")
        if stats["chip_sha256"] != reference.pcm:
            raise RuntimeError(f"Different guest sound at matched input: {out}")
        if recording_v13:
            verify_race(out, recording_v13, first, last, window=True)
        if (stats["presenter"] != ("SDL" if presenter == "sdl" else "WebGPU") or
                stats["pictures"] != frames or stats["intervals"] != frames - 1 or
                (phase != "cold" and stats["interpreted"])):
            raise RuntimeError(f"Unmatched presentation or VU workload in {out}")
        # A saturated readback queue may drop most of the visible output
        # despite correct guest progress. Keep the row and its paired control.
        problem = presentation_fault(stats, frames)
        if problem:
            output_failures.append(f"{run} ({out.name}): {problem}")
        faults = interruptions(stats)
        if faults:
            interrupted_runs.append(f"{run} ({out.name}): {', '.join(faults)}")
        speed = speed_fault(stats["intervals"], stats["wall_s"], 50 if pal else 60)
        if speed:
            speed_failures.append(f"{run} ({out.name}): {speed}")
        report = stage / "results.csv"
        record = dict(run=run, path=out.name, input=args.input, adapter=adapter, prewarm=bool(scales),
                      shader_compiler=selected, prepared_scales=" ".join(scales), single_scale_requested=quick,
                      checkpoint_version=version, release=args.release, cycles=reference.cycles,
                      route_s=round(elapsed, 3), sampling=sampling, primitives=primitives,
                      raster=actual_raster, decode=actual_decode,
                      latency=env.get("PS2_FRAME_LATENCY", "default"), timer=not args.timer_off,
                      timer_used=timer_used, hitch_ms=args.hitch_ms, compiled=compiled,
                      last_batch_s=last_batch, **stats)
        if columns is None:
            columns = list(record)
        elif record.keys() != set(columns):
            raise RuntimeError(f"Timing fields changed during the benchmark: {out}")
        with report.open("a", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=columns)
            if not stream.tell():
                writer.writeheader()
            writer.writerow(record)
    if output_failures:
        print("Output or reference failures:\n" + "\n".join(output_failures))
    if interrupted_runs:
        print("Continuity failures:\n" + "\n".join(interrupted_runs))
    if speed_failures:
        print("Outside original speed:\n" + "\n".join(speed_failures))
    if output_failures or (args.require_continuity and interrupted_runs) or (args.require_speed and speed_failures):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
