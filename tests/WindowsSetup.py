"""Exercise the EXE's extracted launcher with portable Python and a synthetic PAL program."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile


support = Path(sys.argv[1]).resolve(strict=True)
sys.path.insert(0, str(support / "tools"))
import desktop
from check_runtime import PAL_FIELD, check_compiler, fixture, fixture_disc, profile_arguments


def profile_commands(root, packages):
    exe = "TouristTrophy-Windows-x64.exe"
    with zipfile.ZipFile(packages / "TouristTrophy-Easy-Setup-Windows-x64.zip") as archive:
        if archive.read(exe) != (packages / exe).read_bytes():
            raise RuntimeError("The Easy Setup launcher differs from the tested EXE")
        profile = json.loads(archive.read("recomplauncher.json"))
    prepare, start = profile_arguments(profile, exe, root / "blank.iso", root / "player")
    return {"prepare": prepare, "start": start}


def cardless_command(log):
    # Windowed boots without a card print a usage hint containing --memcard.
    # Inspect the actual command and reject any evidence of card activity.
    commands = [s for s in log.splitlines() if s.startswith("[run] started with: ")]
    if (len(commands) != 1 or "--memcard" in commands[0].split() or
            "[mc] card in slot" in log or "[mc] card use" in log):
        raise RuntimeError("Expected one cardless boot")
    return commands[0]


def launch(root, role):
    disc = root / "blank.iso"
    data = root / "player"
    setup = data / "cache/setup"
    # Keep the synthetic reader entirely outside the shipped package.
    # Run every actual build step, including translation and the VU reload.
    run = desktop.run

    def extract_or_run(*command):
        if command[0] != root / "fixture-reader":
            return run(*command)
        _, image, destination = command
        if image != disc or image.read_bytes() != fixture_disc():
            raise RuntimeError("Unexpected synthetic disc")
        if role == "owner":
            # The owner holds setup.lock here. Require proof of contention
            # before allowing it to populate even the first cache entry.
            print("Owner entered disc reader", flush=True)
            if sys.stdin.readline().strip() != "continue":
                raise RuntimeError("Missing waiting process")
        elif len(list(setup.glob("*/ready.json"))) != 1:
            raise RuntimeError("Second reader entered before publication")
        target = Path(destination)
        (target / desktop.EUROPE).write_bytes(command[0].read_bytes())
        (target / desktop.DEPENDENCIES).write_text("Synthetic PAL program\n")

    desktop.run = extract_or_run
    sys.argv = [desktop.__file__, "--disc-tool", str(root / "fixture-reader"),
                "--gt4", str(support / "gt4"), *sys.argv[4:], "--jobs", os.environ.get("TT_WINDOWS_JOBS", "3"),
                "--api", "software", "--presentation", "sdl", "--frames", "10", "--no-card"]
    desktop.main()


def wait_for(child, log, message):
    deadline = time.monotonic() + 60
    while message not in log.read_bytes():
        if child.poll() is not None or time.monotonic() >= deadline:
            raise RuntimeError(f"Expected {message!r}: {log.read_bytes()[-2000:]!r}")
        time.sleep(0.05)


def check(root):
    (root / "blank.iso").write_bytes(fixture_disc())
    (root / "fixture-reader").write_bytes(fixture(512))
    data = root / "player"
    data.mkdir()
    keys = data / "keys.ini"
    keys.write_bytes(b"cross = P, Space\n")
    setup = data / "cache/setup"
    # check_runtime.py has already fetched the SDKs alongside the support
    # directory. Copy just the archives. The packaged backend checks their
    # hashes and still has to extract the runtime and build from scratch.
    downloads = setup / "downloads"
    downloads.mkdir(parents=True)
    for pattern in ("wgpu-windows-*.zip", "SDL2-devel-*-mingw.zip", "dxc_*.zip"):
        archive, = (support.parent / "downloads").glob(pattern)
        shutil.copyfile(archive, downloads / archive.name)
    env = dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy", SDL_RENDER_DRIVER="software")
    # Match Launcher.cs. A system compiler or CMake must not mask a broken
    # portable installation on the hosted runner.
    tools = Path(sys.executable).resolve().parents[1]
    env["CXX"] = str(tools / "llvm-mingw/bin/clang++.exe")
    env["PATH"] = os.pathsep.join(str(tools / sub) for sub in
                                 ("cmake/bin", "llvm-mingw/bin", "ninja", "python"))
    env["PATH"] += os.pathsep + str(Path(os.environ["SystemRoot"]) / "System32")
    command = [sys.executable, "-I", "-X", "utf8", "-B", __file__, support, root]
    profile = profile_commands(root, support.parent / "packages")
    owner_log, waiter_log = root / "owner.log", root / "waiter.log"
    waiting = b"Another Tourist Trophy setup is still running; waiting for it"
    reuse = b"Reusing verified EE build and warmed VU cache"
    verified = b"Verified reuse of 4 compiled vector programs"
    with owner_log.open("wb") as first, waiter_log.open("wb") as second:
        with subprocess.Popen([*command, "owner", *profile["prepare"]], env=env, stdin=subprocess.PIPE,
                              stdout=first, stderr=subprocess.STDOUT) as owner:
            try:
                wait_for(owner, owner_log, b"Owner entered disc reader")
                with subprocess.Popen([*command, "waiter", *profile["prepare"]], env=env, stdout=second,
                                      stderr=subprocess.STDOUT) as waiter:
                    try:
                        wait_for(waiter, waiter_log, waiting)
                        if list(setup.glob("*/ready.json")) or (data / "logs").exists():
                            raise RuntimeError("Premature receipt or game session")
                        owner.stdin.write(b"continue\n")
                        owner.stdin.flush()
                        if owner.wait(timeout=1800) or waiter.wait(timeout=120):
                            raise RuntimeError(f"Owner: {owner_log.read_bytes()[-3000:]!r}\n"
                                               f"Waiter: {waiter_log.read_bytes()[-2000:]!r}")
                    finally:
                        if waiter.poll() is None:
                            waiter.kill()
            finally:
                if owner.poll() is None:
                    owner.kill()
    a, b = owner_log.read_bytes(), waiter_log.read_bytes()
    progress = b"Checking the game data on the disc image,"
    warning = desktop.DAMAGED.encode()
    if (a.count(progress + b" 100 %") != 1 or progress in b or
            a.count(warning) != 1 or b.count(warning) != 1):
        raise RuntimeError("Only the owner should hash the synthetic volume; both should warn")
    if (a.count(verified) != 1 or waiting in a or reuse in a or verified in b or
            b.count(waiting) != 1 or b.count(reuse) != 1 or b.index(waiting) > b.index(reuse)):
        raise RuntimeError("Expected one owner and one waiter reusing its work")
    receipt, = setup.glob("*/ready.json")
    slot = receipt.parent
    if (not desktop.valid(slot) or desktop.program_in(slot / "game") != desktop.EUROPE or
            (data / "logs").exists() or list(setup.glob("*/ready.tmp"))):
        raise RuntimeError("Incomplete or unexpected PAL preparation")
    for name, frames in (("warm.log", 5100), ("motegi.log", 6900), ("reload.log", 1)):
        text = (slot / name).read_text(errors="replace")
        if (f"{frames} frames, {frames * PAL_FIELD} cycles:" not in text or
                f" {desktop.EUROPE} --disc blank.iso --pal " not in cardless_command(text)):
            raise RuntimeError(f"Unexpected synthetic PAL route: {name}")
    check_compiler((slot / "reload.log").read_text(errors="replace"), slot / "vu", False, 4)
    before = receipt.read_bytes(), receipt.stat().st_mtime_ns
    result = subprocess.check_output([*command, "direct", *profile["start"]], env=env, timeout=120)
    session, = (data / "logs").glob("*.log")
    log = session.read_text(errors="replace")
    check_compiler(log, slot / "vu", False, 4)
    boot = cardless_command(log)
    if (result.count(reuse) != 1 or waiting in result or verified in result or
            progress in result or result.count(warning) != 1 or
            log.count("[setup] disc contents: differ from the known disc") != 1 or
            f" {desktop.EUROPE} --disc blank.iso --pal " not in boot or
            f" --quick-dir {desktop.EUROPE} " not in boot or f" files in {slot / 'vu'}\n" not in log or
            f"[ee] stopped after 10 frames, {10 * PAL_FIELD} cycles: frame limit reached" not in log or
            "[window] presenting through SDL" not in log or not desktop.valid(slot) or
            before != (receipt.read_bytes(), receipt.stat().st_mtime_ns) or
            list(data.rglob("*.ps2")) or keys.read_bytes() != b"cross = P, Space\n"):
        raise RuntimeError(f"Unexpected PAL direct launch: {result!r}\n{log[-2000:]}")
    print("Portable Python: two simultaneous PAL preparations, one build, one waiter, "
          "four VU programs reloaded, ten SDL refreshes, unchanged receipt and bindings; "
          "prepare and start arguments from the Easy Setup ZIP")


if __name__ == "__main__":
    if os.name != "nt" or not (support / "runtime.zip").is_file():
        raise SystemExit("Pass the support directory extracted from the Windows EXE")
    if len(sys.argv) == 2:
        with tempfile.TemporaryDirectory(prefix="TT [PAL] \u0141 \u0418 ") as folder:  # letters that the old code pages of Windows lack
            check(Path(folder).resolve())
    else:
        launch(Path(sys.argv[2]), sys.argv[3])
