import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools import desktop, check_regions, check_upgrade


DEFAULT_PLAY = ("[env] PS2_ variables set: PS2_EE_LIVE=0 PS2_PAD_PROFILE=classic\n"
                "[window] presenting through SDL\n")


def comparison(setup, program):
    disc = setup.parents[2] / "disc.iso"
    key = [str(disc), disc.stat().st_size, disc.stat().st_mtime_ns, desktop.VOLUMES[program]]
    path = setup / f"disc-contents-{program}.json"
    if not path.exists():
        path.write_text(json.dumps({"image": key, "known": True}))
    return path


class UpgradeEvidence(unittest.TestCase):
    def test_alternation_checks_each_copy_against_its_own_original(self):
        with tempfile.TemporaryDirectory(prefix="TT [QA] ") as tmp:
            root = Path(tmp).resolve()
            data = root / "player"
            setup = data / "cache/setup"
            logs = data / "logs"
            logs.mkdir(parents=True)
            (data / "mods").mkdir()
            for name in ("app", "player/TouristTrophy.ps2", "player/TouristTrophy-PAL.ps2",
                         "player/keys.ini", "player/mods/keep.txt"):
                (root / name).touch()
            us, pal = desktop.USA, desktop.EUROPE
            for program in (us, pal):
                for slot in (root / program, setup / program):
                    (slot / "game").mkdir(parents=True)
                    (slot / "game" / program).touch()
                    (slot / "ready.json").touch()
                disc = root / (program + ".iso")
                disc.touch()
                key = [str(disc), 0, disc.stat().st_mtime_ns, desktop.VOLUMES[program]]
                (setup / f"disc-contents-{program}.json").write_text(json.dumps({"known": True, "image": key}))
            argv = ["check_regions.py", str(root / "app"), str(data), str(root / (us + ".iso")),
                    str(root / (pal + ".iso")), "--prepared-first", pal]

            def execute(cmd, **kwargs):
                kwargs["stdout"].write(b"Reusing verified EE build and warmed VU cache\n")
                (logs / f"{len(list(logs.iterdir()))}.log").write_text(DEFAULT_PLAY)
                return subprocess.CompletedProcess(cmd, 0)

            with (patch.object(check_regions, "valid", return_value=True),
                  patch.object(check_regions, "verify_copy") as copy,
                  patch.object(check_regions, "verify_preparation") as local,
                  patch.object(check_regions, "check_launch_cache", return_value=DEFAULT_PLAY) as launches,
                  patch.object(check_regions, "verify_session") as sessions, patch.object(subprocess, "run", execute),
                  contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())):
                for invalid in (root / pal, setup / us):
                    with patch.object(sys, "argv", argv + ["--usa-origin", str(invalid)]), self.assertRaises(SystemExit):
                        check_regions.main()
                launches.assert_not_called()
                with patch.object(sys, "argv", argv + ["--usa-origin", str(root / us),
                                                       "--europe-origin", str(root / pal)]):
                    check_regions.main()
                local.assert_not_called()
                self.assertCountEqual([c.args for c in copy.call_args_list],
                                      [(setup / p, root / p) for p in (us, pal)] * 2)
                self.assertEqual([c.args[1] for c in launches.call_args_list],
                                 [setup / p for p in (pal, us, pal, us)])
                sessions.side_effect = [RuntimeError("audio loss"), None, None, RuntimeError("bad stop")]
                with patch.object(sys, "argv", argv), self.assertRaises(RuntimeError) as failed:
                    check_regions.main()
                self.assertIn(f"direct-0 {pal}: audio loss", str(failed.exception))
                self.assertIn(f"direct-3 {us}: bad stop", str(failed.exception))
                self.assertEqual(sessions.call_count, 8)

    def test_graphics_fallback_during_rollback_or_region_switch_is_reported(self):
        with tempfile.TemporaryDirectory(prefix="TT [QA] ") as tmp:
            root = Path(tmp).resolve()
            data = root / "player"
            setup = data / "cache/setup"
            logs = data / "logs"
            logs.mkdir(parents=True)
            (data / "mods").mkdir()
            for name in ("before", "after", "disc.iso", "pal.iso", "player/TouristTrophy.ps2",
                         "player/TouristTrophy-PAL.ps2", "player/keys.ini", "player/mods/keep.txt"):
                (root / name).touch()
            for name, program in (("us", desktop.USA), ("pal", desktop.EUROPE)):
                slot = setup / name
                (slot / "game").mkdir(parents=True)
                for item in ("game/" + program, "ready.json", "motegi.log", "reload.log"):
                    (slot / item).touch()
            comparison(setup, desktop.USA)
            pal = root / "pal.iso"
            key = [str(pal), pal.stat().st_size, pal.stat().st_mtime_ns, desktop.VOLUMES[desktop.EUROPE]]
            (setup / f"disc-contents-{desktop.EUROPE}.json").write_text(json.dumps({"known": True, "image": key}))
            settings = ("[env] PS2_ variables set: PS2_EE_LIVE=0 PS2_PAD_PROFILE=classic "
                        "PS2_GPU_BACKEND=vulkan PS2_SDL_RENDERER=1\n[gpu] NVIDIA on Vulkan\n"
                        "[gpu] graphics API: Vulkan (asked for by PS2_GPU_BACKEND)\n[window] presenting through SDL\n")

            def execute(cmd, **kwargs):
                kwargs["stdout"].write(b"Reusing verified EE build and warmed VU cache\n")
                self.assertEqual(cmd[cmd.index("--api")+1], "vulkan")
                if "--direct" in cmd:
                    self.assertEqual(cmd[cmd.index("--presentation")+1], "sdl")
                    calls.append(cmd[0].name)
                    line = settings.replace("API: Vulkan", "API: Metal") if len(calls) == fault else settings
                    (logs / f"{len(list(logs.iterdir()))}.log").write_text(line)
                else:
                    self.assertNotIn("--presentation", cmd)
                return subprocess.CompletedProcess(cmd, 0)

            for module, options in (
                    (check_regions, [root / "after", data, root / "disc.iso", pal, "--prepared-first", desktop.USA]),
                    (check_upgrade, [root / "before", root / "after", root / "disc.iso", data,
                                     "--previous-slot", "us", "--reuse"])):
                argv = [module.__name__, *map(str, options), "--api", "vulkan", "--presentation", "sdl"]
                for fault in (None, 3):
                    calls = []
                    with (self.subTest(check=module.__name__, fault=fault), patch.object(sys, "argv", argv),
                          patch.object(module, "valid", return_value=True), patch.object(module, "verify_preparation"),
                          patch.object(module, "check_launch_cache", side_effect=lambda log, *_, **__: log.read_text()),
                          patch.object(module, "verify_session"), patch.object(subprocess, "run", execute),
                          contextlib.redirect_stdout(io.StringIO())):
                        if fault:
                            message = "rollback: Expected Vulkan" if module == check_upgrade else "Expected Vulkan"
                            with self.assertRaisesRegex(RuntimeError, message):
                                module.main()
                        else:
                            module.main()
                        if module == check_upgrade:
                            self.assertEqual(calls, ["before", "after"] * 2)
                        else:
                            self.assertEqual(len(calls), fault or 4)

    def test_only_the_shared_launcher_can_lack_a_comparison_in_a_reused_slot(self):
        with tempfile.TemporaryDirectory(prefix="TT [QA] ") as tmp:
            root = Path(tmp).resolve()
            data = root / "player"
            logs = data / "logs"
            setup = data / "cache/setup"
            logs.mkdir(parents=True)
            (data / "mods").mkdir()
            for name in ("previous", "candidate", "disc.iso", "pal.iso", "player/TouristTrophy.ps2",
                         "player/keys.ini", "player/mods/keep.txt"):
                (root / name).touch()
            for name, program in (("us", desktop.USA), ("pal", desktop.EUROPE)):
                slot = setup / name
                (slot / "game").mkdir(parents=True)
                (slot / "game" / program).touch()
                for item in ("ready.json", "motegi.log", "reload.log"):
                    (slot / item).touch()
            pal = root / "pal.iso"
            key = [str(pal), pal.stat().st_size, pal.stat().st_mtime_ns, desktop.VOLUMES[desktop.EUROPE]]
            shared = setup / "disc-contents.json"
            shared.write_text(json.dumps({"known": True, "image": key}))
            comparison(setup, desktop.USA)
            argv = ["check_upgrade.py", *map(str, (root / "previous", root / "candidate",
                                                  root / "disc.iso", data)),
                    "--previous-shared-other", str(pal), "--previous-slot", "us", "--reuse"]

            def execute(cmd, **kwargs):
                kwargs["stdout"].write(b"Reusing verified EE build and warmed VU cache\n")
                if "--direct" in cmd:
                    (logs / f"{len(list(logs.iterdir()))}.log").touch()
                return subprocess.CompletedProcess(cmd, 0)

            with (patch.object(sys, "argv", argv), patch.object(check_upgrade, "valid", return_value=True),
                  patch.object(check_upgrade, "check_launch_cache", return_value=DEFAULT_PLAY),
                  patch.object(check_upgrade, "verify_session") as checks,
                  patch.object(check_upgrade.subprocess, "run", execute), contextlib.redirect_stdout(io.StringIO())):
                check_upgrade.main()
                self.assertEqual([call.kwargs["compared"] for call in checks.call_args_list], [False, True]*2)
                self.assertEqual([call.kwargs["release"] for call in checks.call_args_list], ["1.0", None]*2)
                shared.write_bytes(comparison(setup, desktop.USA).read_bytes())
                with self.assertRaisesRegex(RuntimeError, "Expected a comparison"):
                    check_upgrade.main()
                self.assertEqual(checks.call_count, 4)

    def test_rollback_uses_the_previous_card_clock(self):
        with tempfile.TemporaryDirectory(prefix="TT [QA] ") as tmp:
            root = Path(tmp).resolve()
            data = root / "player"
            logs = data / "logs"
            logs.mkdir(parents=True)
            (data / "mods").mkdir()
            for path in (root / "previous", root / "candidate", root / "disc.iso",
                         data / "TouristTrophy.ps2", data / "keys.ini", data / "mods/keep.txt"):
                path.touch()
            setup = data / "cache/setup"
            for slot in (setup / "old", setup / "new"):
                (slot / "game").mkdir(parents=True)
                (slot / "game" / desktop.USA).touch()
                for name in ("ready.json", "motegi.log", "reload.log"):
                    (slot / name).touch()

            def execute(cmd, **kwargs):
                kwargs["stdout"].write(b"Reusing verified EE build and warmed VU cache\n")
                if "--direct" in cmd:
                    (logs / f"{len(list(logs.iterdir()))}.log").touch()
                    if cmd[0].name == "previous":
                        if corrupt == "rescan":
                            kwargs["stdout"].write(b"Checking the game data on the disc image: 100 %\n")
                        elif corrupt:
                            corrupt.unlink()
                else:
                    if not (setup / f"disc-contents-{desktop.USA}.json").exists():
                        for i in range(0, 101, 10):
                            kwargs["stdout"].write(f"progress 0.02 Checking the game data on the disc image, {i} %\n".encode())
                    comparison(setup, desktop.USA)
                return subprocess.CompletedProcess(cmd, 0)

            other = comparison(setup, desktop.EUROPE)
            corrupt = False
            argv = ["check_upgrade.py", *map(str, (root / "previous", root / "candidate",
                                                  root / "disc.iso", data)),
                    "--previous-slot", "old", "--candidate-slot", "new"]
            for options, expected in (([], ["1.0", None] * 2), (["--previous-build", "0.1"], ["0.1", None] * 2),
                                      (["--previous-build", "ps2nr-shared"], [None] * 4)):
                with (self.subTest(options=options), patch.object(sys, "argv", argv + options),
                      patch.object(check_upgrade, "valid", return_value=True),
                      patch.object(check_upgrade, "verify_preparation"),
                      patch.object(check_upgrade, "check_launch_cache", return_value=DEFAULT_PLAY) as cache,
                      patch.object(check_upgrade, "verify_session") as session,
                      patch.object(check_upgrade.subprocess, "run", execute),
                      contextlib.redirect_stdout(io.StringIO())):
                    check_upgrade.main()
                    self.assertEqual([call.args[1].name for call in cache.call_args_list],
                                     ["old", "new", "old", "new"])
                    self.assertEqual([call.kwargs["release"] for call in session.call_args_list], expected)
            shared = setup / "disc-contents.json"
            shared.write_bytes(comparison(setup, desktop.USA).read_bytes())
            for corrupt in ("rescan", other, shared):
                message = ("before: Expected no volume scan" if corrupt == "rescan" else
                           "before changed the saved disc comparisons")
                with (self.subTest(corrupt=corrupt), patch.object(sys, "argv", argv),
                      patch.object(check_upgrade, "valid", return_value=True),
                      patch.object(check_upgrade.subprocess, "run", execute), contextlib.redirect_stdout(io.StringIO()),
                      self.assertRaisesRegex(RuntimeError, message)):
                    check_upgrade.main()


    def test_temporary_cache_change_survives_rollback_in_report(self):
        self.check_transient("extra", "Unexpected vector cache load report")

    def test_substitution_with_unchanged_library_count(self):
        for change in ("renamed", "contents", "renamed and changed"):
            with self.subTest(change=change):
                self.check_transient(change, "Vector cache differs from receipt")

    def check_transient(self, change, error):
        # A stale library is visible to one launcher only. Rechecking
        # against the final directory would incorrectly accept its log.
        with tempfile.TemporaryDirectory(prefix="TT [QA] ") as tmp:
            # TEMP may use a DOS alias. Both desktop and the upgrade
            # checker resolve the profile before constructing the VU path.
            root = Path(tmp).resolve()
            data = root / "player"
            logs = data / "logs"
            logs.mkdir(parents=True)
            (data / "mods").mkdir()
            slot = data / "cache/setup/old"
            cache = slot / "vu"
            cache.mkdir(parents=True)
            (slot / "game").mkdir()
            for path in (root / "previous", root / "candidate", root / "disc.iso",
                         data / "TouristTrophy.ps2", data / "keys.ini", data / "mods/keep.txt",
                         slot / "game" / desktop.USA, slot / "ready.json",
                         slot / "motegi.log", slot / "reload.log"):
                path.touch()
            library = cache / ("00000001-good"+desktop.LIB)
            comparison(slot.parent, desktop.USA)
            library.write_bytes(b"fixture")
            receipt = {"vu/" + library.name: desktop.fingerprint(library)}
            (slot / "ready.json").write_text(json.dumps(receipt))
            extra = cache / ("00000002-extra"+desktop.LIB)
            calls = []

            def execute(cmd, **kwargs):
                calls.append(cmd[0].name)
                kwargs["stdout"].write(b"Reusing verified EE build and warmed VU cache\n")
                if "--direct" in cmd:
                    if len(calls) == 1:
                        if change == "extra":
                            extra.write_bytes(b"fixture")
                        elif change == "renamed":
                            library.rename(extra)
                        elif change == "contents":
                            library.write_bytes(b"changed")
                        else:
                            library.rename(extra)
                            extra.write_bytes(b"changed")
                    (logs / f"{len(calls)}.log").write_text(
                        f"[run] started with: ps2run {desktop.USA} --game-dir player "
                        f"--memcard TouristTrophy.ps2 --quick-dir {'player' if calls[-1] == 'previous' else 'quick-ps2nr-v13-' + desktop.USA}\n"
                        f"[vu-live +0.0s] loaded 75 compiled vector programs from 1 files in {cache}\n" + DEFAULT_PLAY,
                        encoding="utf-8")
                else:
                    extra.unlink(missing_ok=True)
                    library.write_bytes(b"fixture")
                return subprocess.CompletedProcess(cmd, 0)

            argv = ["check_upgrade.py", *map(str, (root / "previous", root / "candidate",
                                                  root / "disc.iso", data)), "--reuse"]
            with (patch.object(sys, "argv", argv), patch.object(check_upgrade, "valid", return_value=True),
                  patch.object(check_upgrade.subprocess, "run", execute),
                  patch.object(check_upgrade, "verify_session") as session,
                  contextlib.redirect_stdout(io.StringIO()),
                  self.assertRaisesRegex(RuntimeError, "before: " + error)):
                check_upgrade.main()
            self.assertEqual(calls, ["previous", "candidate", "candidate", "previous", "candidate"])
            self.assertEqual(session.call_count, 3)
            self.assertEqual([call.kwargs["release"] for call in session.call_args_list], [None, "1.0", None])
            self.assertFalse(extra.exists())
            self.assertEqual(desktop.fingerprint(library), receipt["vu/" + library.name])
