import contextlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools import desktop, check_upgrade


class UpgradeEvidence(unittest.TestCase):
    def test_temporary_cache_change_survives_rollback_in_report(self):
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
            (cache / ("00000001-good"+desktop.LIB)).write_bytes(b"fixture")
            extra = cache / ("00000002-extra"+desktop.LIB)
            calls = []

            def execute(cmd, **kwargs):
                calls.append(cmd[0].name)
                kwargs["stdout"].write(b"Reusing verified EE build and warmed VU cache\n")
                if "--direct" in cmd:
                    if len(calls) == 1:
                        extra.write_bytes(b"fixture")
                    (logs / f"{len(calls)}.log").write_text(
                        f"[run] started with: ps2run {desktop.USA} --game-dir player "
                        "--memcard TouristTrophy.ps2 --quick-dir player\n"
                        f"[vu-live +0.0s] loaded 75 compiled vector programs from 1 files in {cache}\n",
                        encoding="utf-8")
                else:
                    extra.unlink()
                return subprocess.CompletedProcess(cmd, 0)

            argv = ["check_upgrade.py", *map(str, (root / "previous", root / "candidate",
                                                  root / "disc.iso", data)), "--reuse"]
            with (patch.object(sys, "argv", argv), patch.object(check_upgrade, "valid", return_value=True),
                  patch.object(check_upgrade.subprocess, "run", execute),
                  patch.object(check_upgrade, "verify_session") as session,
                  contextlib.redirect_stdout(io.StringIO()),
                  self.assertRaisesRegex(RuntimeError, "before: Unexpected vector cache load report")):
                check_upgrade.main()
            self.assertEqual(calls, ["previous", "candidate", "candidate", "previous", "candidate"])
            self.assertEqual(session.call_count, 3)
            self.assertFalse(extra.exists())
