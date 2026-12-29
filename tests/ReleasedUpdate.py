"""Exercise a published release and staged launchers, then exchange v12 Quick states."""
from contextlib import redirect_stdout
from base64 import b64decode
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

from PackageUpdates import (app, cards, check_launch_cache, entries, player_hashes, revisions,
                            main_recovery, regional_revision, root, verify_slot, volume_revision)
from check_artifacts import verify_provenance
from check_runtime import profile_arguments
from launcher_zip import open_zip
from probe import check_compiler


shared = os.environ.get("TEST_BUILD") == "regional"
pair = os.environ.get("TEST_TRANSLATOR_PAIR") == "true"
if pair:
    assert shared and os.environ["TEST_STDIN"] == "true" and os.environ["TEST_UNPLUG"] == "true"
    revisions["prior"] = regional_revision[:12]
tag = "v1.0.0" if shared else "v0.1.1"
release = "451f7058ae58e544ae4d26d9866be7fe286c5eed"
run = 51566694805
pins = {
    "linux": (17760151893, "cf7ebb0b0ccc0ed39101c2b4c57c1d25de1c6d4dcd954bb6891afa66f6f8cc48"),
    "win32": (17760022728, "fee013abe6a13e86c521f90fdf74da9fe7c36ed44eacefea74a15ffb5afabf56"),
    "darwin": (17760049697, "cb8c9494c8f0663d5f992551195aad3b01a92b33cb03008bd27c70f9d2409bd6"),
}
if shared:
    release = "9ab1e10361d6d11a8b430e9db2f2821a30697bd3"
    run = 52297527740
    pins = {
        "linux": (18050718032, "17d1555e41aef40d5d46d72a000811c86c975b57a452428250173819526505e5"),
        "win32": (18050892279, "ef9e12ae687b630d28273dae80dc5a3f8f0c8a7f6bb7f5bed4f2d97797178fbb"),
        "darwin": (18052191857, "f5795d4f0723c934570df58375ccecf5f8c947e08881871d121c9f5255b1ff11"),
    }
if main_recovery:
    release = "c35aabf9a4ee4ee43711c992bda342d1d7370db4"
    run = 52522065550
    pins = {
        "linux": (18144059186, "e676fc998c39ceabc5ce893e73804ba1c90aadca60dfa5d321f38252203a3f06"),
        "win32": (18144579691, "f0c5427d9f4cd704f49d76af29c3ab9fe738fd8e3108e757c1f2f67469ea000d"),
        "darwin": (18145412346, "706c2a3ae0dd7e7c87d422a3972a5038540042c3937b3a17b77429c70dcd22cb"),
    }


def fetch_release():
    def api(path):
        return subprocess.check_output(["gh", "api", "repos/PipeKnight/tourist-trophy/" + path])

    if not main_recovery:
        meta = json.loads(api(f"releases/tags/{tag}"))
        assert meta["target_commitish"] == release and not meta["draft"] and not meta["prerelease"]
        published = {p["name"]: p["digest"] for p in meta["assets"]}
    artifact, expected = pins[sys.platform]
    source = f"actions/artifacts/{artifact}"
    job = json.loads(api(source))["workflow_run"]
    assert (job["id"], job["head_sha"]) == (run, release)
    data = api(source + "/zip")
    assert sha256(data).hexdigest() == expected
    directory = root / "local/released"
    directory.mkdir()
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        assert len(set(archive.namelist())) == len(archive.namelist()) == 3
        archive.extractall(directory)
    files = {p.name: p for p in directory.glob("TouristTrophy*")}
    assert len(files) == 2
    if main_recovery:
        manifest = (directory/"SHA256SUMS").read_text().splitlines()
        assert len(manifest)==2
        assert {k.lstrip("*"):h for h,k in (line.split() for line in manifest)} == {
            name:app.fingerprint(path) for name,path in files.items()}
    else:
        assert all("sha256:" + app.fingerprint(p) == published[p.name] for p in files.values())
    with redirect_stdout(io.StringIO()) as output:
        verify_provenance(files, release)
    assert output.getvalue().strip().endswith(f"/actions/runs/{run}")
    print(output.getvalue(), "Both digests match the main package manifest" if main_recovery else
          f"Both digests match {tag} release assets")
    profile = json.loads(api(f"contents/recomplauncher.json?ref={release}"))
    assert profile["sha"] == ("ca2727011a2bd0da7d5d8f43f0f0b3f67b904cb2" if shared else
                              "a2d245efbed45a47dd7fa659b1d17e37065f1f37")
    (directory / "source-profile.json").write_bytes(b64decode(profile["content"]))


def programs(build):
    base = root / "local" / build
    profile = "recomplauncher.json"
    if sys.platform == "win32":
        packed, = base.glob("*.exe")
        easy, = base.glob("*.zip")
        with zipfile.ZipFile(easy) as archive:
            assert sorted(archive.namelist()) == sorted((packed.name, profile))
            archive.extractall(base / "Easy Setup [test]")
        unpacked = base / "Easy Setup [test]" / packed.name
        assert app.fingerprint(packed) == app.fingerprint(unpacked)
        with open_zip(packed) as archive:
            payload = archive.read("runtime.zip")
            backend = archive.read("tools/backend.py")
        target = packed.name
        folder = unpacked.parent
    else:
        packed, unpacked = entries(build)
        mac = sys.platform == "darwin"
        folder = base if mac else unpacked.parent
        target = "TouristTrophy.app" if mac else packed.name
        support = folder / ("TouristTrophy.app/Contents/Resources" if mac else "support")
        payload = (support / "runtime.zip").read_bytes()
        backend = (support / "tools/backend.py").read_bytes()
    assert backend == (root / "tools/backend.py").read_bytes().replace(b"\r\n", b"\n")
    revision = sha256(app.backend.SHA256.encode())
    revision.update(sha256(backend).digest())
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        expected = {"regional":249, "prior":249, "volume":247, "released":247 if shared else 242}.get(build,242)
        if main_recovery:
            assert build=="released"
            expected=253
        assert len(archive.namelist()) == len(set(archive.namelist())) == expected
        for name in sorted(archive.namelist()):
            revision.update(name.encode() + b"\0")
            revision.update(sha256(archive.read(name)).digest())
    digest = revision.hexdigest()
    if build == "released":
        assert digest == (volume_revision if shared else "dc320e871e8a069f62a5772f3e2294e0d4eeb0c6f6060573cc305fbfda27ea17")
        revisions[build] = digest[:12]
    elif build in ("regional", "prior"):
        assert digest == regional_revision
    elif build == "volume":
        assert digest == volume_revision
    elif build == "pacing":
        assert digest == "8fe481aa9b04027c43480e641afd6293e7ce6dda7aac755eae2b18156291d160"
    assert revisions[build] == digest[:12]
    print(build, "bundled revision", digest)
    installed = folder / profile
    if build == "released":
        source = base / "source-profile.json"
        if sys.platform == "linux" and not shared:
            # The original tarball had no profile. Exercise that release's
            # documented CLI arguments, leaving the extracted package untouched.
            assert not installed.exists()
            print("v0.1.1 Linux: using the source profile for CLI replay; missing in tarball")
            installed = source
        else:
            assert installed.read_bytes() == source.read_bytes()
    return (packed, unpacked), target, json.loads(installed.read_bytes()), digest


def check_exit(stage, data, packages, slots, discs):
    """Test the actual launcher return codes with a separate zero-exit runner fixture."""
    assert shared and os.environ["TEST_UNPLUG"] == "true"
    compiler = (data / "cache/portable/llvm-mingw/bin/clang++.exe" if os.name == "nt"
                else Path(shutil.which("clang++")))
    with tempfile.TemporaryDirectory(prefix="exit [test] ", dir=stage) as name:
        setup = Path(name)
        source = setup / "report.cpp"
        source.write_text(r"""
#include <cstdio>
#include <cstdlib>
#include <cstring>
int main(int argc, char **argv) {
    bool window = false;
    for (int i = 1; i < argc; ++i) {
        if (!std::strcmp(argv[i], "--frames")) return 21;
        if (!std::strcmp(argv[i], "--window")) window = true;
    }
    const char *reason = std::getenv("QA_STOP");
    const char *api = std::getenv("PS2_GPU_BACKEND");
    if (!window || !reason || !api) return 22;
    auto fp = std::fopen("calls.txt", "a");
    if (!fp) return 23;
    std::fprintf(fp, "%s\n", api);
    std::fclose(fp);
    std::printf("[gpu] graphics API: %s (fixture)\n[pace] 600 new pictures\n",
                !std::strcmp(api, "vulkan") ? "Vulkan" : "Direct3D 12");
    std::printf("[ee] halted: %s\n[ee] stopped after 600 frames, 123 cycles: %s\n", reason, reason);
    return 0;
}
""", encoding="ascii")
        runner = setup / app.RUNNER
        flags = ["-static"] if os.name == "nt" else []
        subprocess.run([compiler, *flags, source, "-o", runner], check=True, timeout=90)
        for (build, program), original in slots.items():
            # Copy only the synthetic test inputs. Neither the real runner nor
            # the installer's own receipts and comparison files are changed.
            slot = setup / original.name
            receipt = json.loads((original / "ready.json").read_bytes())
            for entry in receipt:
                target = slot / entry
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(runner if entry == f"build/{app.RUNNER}" else original / entry, target)
            (slot / "build" / app.RUNNER).chmod(0o700)
            app.publish(slot)
            assert app.valid(slot)
            calls = slot / "game/calls.txt"
            pending, chosen = slot / "api-retry.txt", slot / "api.txt"
            pending.write_text("vulkan")
            for i, (reason, api) in enumerate((
                    ("missing code at 0x00000000 (ra 0x005048B4)", "auto"),
                    ("window closed", "dx12" if os.name == "nt" else "vulkan"),
                    ("quit from the quick menu", "auto"),
                    ("Exit", "auto"))):
                entry = packages[build][0][i % 2]
                before = set((data / "logs").glob("*.log"))
                result = subprocess.run([entry, "--direct", "--disc", discs[program], "--data-dir", data,
                                         "--setup-dir", setup, "--api", api, "--jobs", "1"],
                                        env=dict(os.environ, QA_STOP=reason), cwd=stage, timeout=90,
                                        text=True, errors="replace", stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                failed = i == 0 and build in ("regional", "prior")
                assert result.returncode == int(failed), result.stdout[-1500:]
                session, = set((data / "logs").glob("*.log")) - before
                assert re.findall(r"^\[ee\] stopped after (.+)$", session.read_text(), re.M) == [
                    f"600 frames, 123 cycles: {reason}"]
                message = f"Tourist Trophy: The game stopped unexpectedly. See {session}"
                assert result.stdout.count(message) == int(failed), result.stdout[-1500:]
                assert calls.read_text().splitlines() == ["vulkan" if api == "auto" else api]
                calls.unlink()
                remembered = os.name == "nt" and (build == "released" or i >= 2)
                assert chosen.exists() == remembered and pending.exists() != remembered
                assert (chosen if remembered else pending).read_text() == "vulkan"
                assert app.valid(slot)
                print("Exit fixture:", build, program, entry.name, reason, "status", result.returncode,
                      "remembered" if remembered else "pending")


def check_setup_reports(stage, data, packages, slots, discs):
    compiler = data / "cache/portable/llvm-mingw/bin/clang++.exe" if os.name == "nt" else Path(shutil.which("clang++"))
    for build, (binaries, _, _, _) in packages.items():
        if os.name == "nt":
            support = stage / f"report tools {build}"
            with open_zip(binaries[0]) as archive:
                archive.extractall(support)
        elif sys.platform == "darwin":
            support = binaries[1].parents[1] / "Resources"
        else:
            support = binaries[1].parent / "support"
        for program, disc in discs.items():
            subprocess.run([sys.executable, "-IBu", Path(__file__).with_name("SetupReports.py"),
                            build, support, slots[build, program], disc, compiler], check=True, timeout=180)
            if os.environ.get("TEST_STDIN") == "true":
                python = data / "cache/portable/python/python.exe" if os.name == "nt" else sys.executable
                subprocess.run([python, "-IBu", Path(__file__).with_name("LauncherInput.py"),
                                build, support, slots[build, program], disc, compiler], check=True, timeout=180)
    print("Both regions: four clean controls,", "24 faulty reports rejected before publication" if pair else
          "12 faulty reports accepted by v1.0.0, 12 rejected before publication")


def check(stage):
    from DiscEntries import image

    data = stage / "player"
    setup = data / "cache/setup"
    (data / "mods").mkdir(parents=True)
    (data / "mods/keep.txt").write_text("unchanged")
    (data / "wheel.ini").write_bytes(b"# calibration marker\n")
    (data / "keys.ini").write_bytes(b"cross = P, Space\n")
    discs = {}
    for program, card in cards.items():
        disc = discs[program] = stage / f"sprites [{program}].iso"
        disc.write_bytes(image(program))
        (data / card).write_bytes(b"\xff" * (16384 * 528))
    protected = player_hashes(data)
    trial = os.environ["TEST_BUILD"]
    packages = {key: programs(key) for key in ("prior" if pair else "released", trial)}
    (_, old_target, old, _), (_, target, new, _) = packages.values()
    assert old_target == target
    assert new == json.loads((root / "recomplauncher.json").read_bytes())
    if shared:
        assert old == new and old["start"]["opens"] == "game"
        if pair:
            assert packages["prior"][3] == packages[trial][3] == regional_revision
        print("Both installed profiles match the checked-in profile")
    else:
        assert "opens" not in old["start"] and new == {**old, "start": {**old["start"], "opens": "game"}}
        print("Actions and settings match the v0.1.1 profile; only start.opens changed")
    slots, receipts, comparisons = {}, {}, {}

    def inventory():
        return {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in setup.glob("*/ready.json")}

    def translation_files():
        return {p: (p.stat().st_mtime_ns, app.fingerprint(p))
                for slot in slots.values()
                for p in (slot / "game/translation.json", *sorted((slot / "game/generated").iterdir()))}

    translations = {}

    def disc_results():
        return {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in setup.glob("disc-contents*")}

    def verify():
        assert inventory() == receipts and all(app.valid(p.parent) for p in receipts)
        assert disc_results() == comparisons
        assert player_hashes(data) == protected
        if pair:
            assert translation_files() == translations

    def launch(build, program, action, archive=False):
        binaries, _, profile, digest = packages[build]
        # Both sets of arguments were compared above, including the program arrays.
        prepare = action in ("prepare", "reuse")
        spec = profile["prepare" if prepare else "start"]
        replacements = {"{input:game}": str(discs[program]), "{data}": str(data),
                        "{data}/cache/setup": f"{data}/cache/setup"}
        args = [replacements.get(arg, arg) for arg in spec["args"]]
        assert args == profile_arguments(new, target, discs[program], data)[0 if prepare else 1]
        command = [binaries[archive], *args, "--jobs", "1", "--api", "software",
                   "--presentation", "sdl"]
        if not prepare:
            command.extend(["--frames", "10"])
        before = set((data / "logs").glob("*.log"))
        p = subprocess.run(command, cwd=stage, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, errors="replace", timeout=1500)
        logs = set((data / "logs").glob("*.log")) - before
        if action == "refuse":
            # The Windows bootstrap verifies the toolchain before Python can inspect a slot.
            cold_tools = os.name == "nt" and not slots
            expected = ("Missing or damaged llvm-mingw tools. Please run --prepare to repair the cache."
                        if cold_tools else "Setup missing or incomplete; run --prepare to repair it")
            assert p.returncode and p.stdout.count(expected) == 1 and not logs, p.stdout[-2500:]
            if cold_tools:
                assert not (data / "cache/portable/llvm-mingw/bin/clang++.exe").exists()
            print("Refused:", expected)
        elif action == "reuse":
            assert build in ("volume", "regional", "prior") and not p.returncode and not logs, p.stdout[-2500:]
            assert p.stdout.count("Reusing verified EE build and warmed VU cache") == 1
            assert p.stdout.count("WARNING: The game data on this disc image") == 1
            assert "Checking the game data on the disc image:" not in p.stdout
            assert setup / f"disc-contents-{program}.json" in comparisons
            verify_slot(slots[build, program], build, program)
        elif prepare:
            assert not p.returncode and not logs, p.stdout[-2500:]
            assert p.stdout.count("Verified reuse of 2 compiled vector programs") == 1
            if pair and build == trial:
                # The translator key changed but this same disc was already compared.
                assert "Checking the game data" not in p.stdout
                assert p.stdout.count("WARNING: The game data on this disc image") == 1
                assert setup / f"disc-contents-{program}.json" in comparisons
            elif shared or build == "volume":
                assert p.stdout.count("Checking the game data on the disc image: 100 %") == 1
                assert p.stdout.count("WARNING: The game data on this disc image") == 1
                if build == "released":
                    result = setup / "disc-contents.json"
                    assert (result in comparisons) == (program == app.EUROPE)
                else:
                    result = setup / f"disc-contents-{program}.json"
                    assert result not in comparisons
                comparisons[result] = disc_results()[result]
                record = json.loads(comparisons[result][1])
                disc = discs[program]
                assert record["known"] is False
                assert record["image"][:3] == [str(disc.resolve()), disc.stat().st_size, disc.stat().st_mtime_ns]
                print("Recorded disc comparison for", program)
            now = inventory()
            receipt, = now.keys() - receipts.keys()
            slot = slots[build, program] = receipt.parent
            assert (setup / ("src-" + digest[:12]) / ".tt-backend").read_text() == digest + "-" + sys.platform
            verify_slot(slot, build, program)
            receipts[receipt] = now[receipt]
            if pair:
                new_files = {p: stamp for p, stamp in translation_files().items() if p.is_relative_to(slot)}
                assert slot / "game/translation.json" in new_files and len(new_files) >= 4
                assert not new_files.keys() & translations.keys()
                translations.update(new_files)
        else:
            assert not p.returncode and p.stdout.count("Reusing verified EE build and warmed VU cache") == 1, p.stdout[-2500:]
            session, = logs
            text = check_launch_cache(session, slots[build, program], program, 2)
            assert "[window] presenting through SDL" in text and "[state] loaded" not in text
            if shared or build == "volume":
                assert "Checking the game data" not in p.stdout
                # Both old direct launches succeed after rollback. Only the
                # last edition prepared by 1.0.0 still has a shared comparison.
                unknown = build == "released" and json.loads(comparisons[setup/"disc-contents.json"][1])[
                    "image"][0] != str(discs[program].resolve())
                assert p.stdout.count("WARNING: The game data on this disc image") == int(not unknown)
                expected = "not compared yet" if unknown else "differ from the known disc"
                assert re.findall(r"^\[setup\] disc contents: (.+)$", text, re.M) == [expected]
                print(build, program, "disc status:", expected)
            check_guest(text, program)
        verify()
        print(build, program, action, binaries[archive].name)

    def check_guest(text, program):
        cycles = 58982420 if program == app.EUROPE else 49152020
        assert re.findall(r"^\[ee\] stopped after (.+)$", text, re.M) == [
            f"10 frames, {cycles} cycles: frame limit reached"]
        assert re.findall(r"^\[mc\] card in slot (.+)$", text, re.M) == [f"1: {data / cards[program]}"]
        assert "[mc] card file written:" not in text and "[mc] card use so far:" not in text

    def quick(build, program, action, frame):
        slot = slots[build, program]
        home = data / program if program == app.EUROPE else data
        card = data / cards[program]
        states = home / "states"
        before = set(states.glob("quick_*.state"))
        command = [slot / "build" / app.RUNNER, program, app.video_mode(program), "--disc", discs[program],
                   "--memcard", card, "--game-dir", data, "--quick-dir", home, "--frames", "10", "--no-record"]
        compiler = (data / "cache/portable/llvm-mingw/bin/clang++.exe" if os.name == "nt"
                    else Path(shutil.which("clang++")))
        assert compiler.is_file()
        env = app.environment(slot, compiler, "software")
        env.update(PS2_NO_LOG_COPY="1", PS2_SDL_RENDERER="1", PS2_PEEK="101000,4", PS2_KEYS=str(data / "keys.ini"))
        if action == "startup":
            command.extend(["--load-state", "newest"])
        else:
            command.append("--window")
            env["PS2_TEST_KEYS"] = f"{frame}:save,7:load" if action == "save" else "7:load"
        p = subprocess.run(command, cwd=slot / "game", env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, errors="replace", timeout=90)
        log = p.stdout
        print(build, program, action, frame, *[s for s in log.splitlines() if s.startswith(("[state]", "[peek]"))])
        assert p.returncode == 0 and "[peek] 00101000: 00005AA5" in log, log[-2400:]
        check_guest(log, program)
        check_compiler(log, slot / "vu", False, 2)
        current = set(states.glob("quick_*.state"))
        state, = [s for s in current if f"_f{frame:06d}" in s.name]
        if action == "save":
            assert current - before == {state} and f"[state] quick save {state} " in log
            with state.open("rb") as stream:
                assert stream.read(12) == b"PS2STATE" + (12).to_bytes(4, "little")
            copy = state.with_suffix(".state.ps2")
            assert app.fingerprint(copy) == protected[card]
            protected.update({state: app.fingerprint(state), copy: app.fingerprint(copy)})
        else:
            assert current == before
        if action == "startup":
            assert f"[state] loaded frame {frame}" in log.splitlines()
        else:
            assert f"[state] quick load {state} (frame {frame})" in log and f"in {17-frame} refreshes" in log
        verify()

    for build in packages:
        for program in cards:
            launch(build, program, "refuse", True)
            launch(build, program, "prepare")
            # Repeat with all tools installed and only the dependency changed.
            original = discs[program].read_bytes()
            stamp = discs[program].stat().st_mtime_ns
            try:
                discs[program].write_bytes(image(program, changed=True))
                launch(build, program, "refuse")
            finally:
                discs[program].write_bytes(original)
                os.utime(discs[program], ns=(stamp, stamp))
                assert discs[program].read_bytes() == original
            launch(build, program, "direct", True)
            if build == trial:
                previous, current = (slots[b, program] for b in packages)
                for name in (program, app.DEPENDENCIES):
                    assert (previous / "game" / name).read_bytes() == (current / "game" / name).read_bytes()
                def units(path):
                    return json.loads((path / "game/translation.json").read_bytes())["units"]
                assert units(previous) == units(current)
                if pair:
                    assert previous != current
                    for slot in (previous, current):
                        verify_slot(slot, "regional", program)
                else:
                    assert app.fingerprint(previous / "build" / app.RUNNER) != app.fingerprint(current / "build" / app.RUNNER)
                quick(build, program, "startup", 3)
                quick(build, program, "live", 3)
            quick(build, program, "save", 3 if build != trial else 4)
    for build in packages:
        for program in reversed(cards):
            if build in ("volume","regional","prior"):
                # The published release just loaded a new state in each
                # region. Reopen setup via the other entry point before
                # moving forward. Both comparison records must survive.
                launch(build, program, "reuse", True)
            launch(build, program, "direct")
            quick(build, program, "startup", 4)
            quick(build, program, "live", 4)
    assert len(set(slots.values())) == 4 and len(list(data.rglob("quick_*.state"))) == 4
    assert len(comparisons) == (2 if pair else {"regional":3, "volume":2, "pacing":0}[trial])
    assert len(list((data / "logs").glob("*.log"))) == 8
    print(f"{'5789995' if pair else tag} and {trial} ({revisions[trial]}): four slots, eight direct starts, "
          "six startup and ten live loads; profiles intact.")
    if os.environ.get("TEST_EXIT") == "true":
        check_exit(stage, data, packages, slots, discs)
        verify()
        assert len(list((data / "logs").glob("*.log"))) == 24
        print("16 direct launcher exit checks with synthetic reports; four original installations intact")
    if os.environ.get("TEST_SETUP_REPORTS") == "true":
        check_setup_reports(stage, data, packages, slots, discs)
        verify()
    if pair:
        print(f"Preserved {len(translations)} translation files including modification times, "
              "both disc comparisons and four receipts")


if __name__ == "__main__":
    if not __debug__ or os.environ.get("TEST_BUILD") not in ("pacing", "volume", "regional"):
        raise SystemExit("Require a pinned package pair with assertions")
    if sys.argv[1:] == ["fetch"]:
        fetch_release()
    elif not sys.argv[1:]:
        with tempfile.TemporaryDirectory(prefix="TT [update] ", dir=root / "local") as name:
            check(Path(name).resolve())
    else:
        raise SystemExit("Unexpected arguments")
