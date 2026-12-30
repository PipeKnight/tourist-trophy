"""The package holds everything that the setup needs, and check_artifacts.py expects exactly what package.py packs. No game data."""
import ast
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_artifacts
import package


class Package(unittest.TestCase):
    def test_check_expects_what_is_packed(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            gt4, tool = folder / "gt4", folder / "tool"
            (gt4 / "scripts").mkdir(parents=True)
            for name in ("LICENSE", "scripts/spec2_entry_seeds.py", "scripts/ee_entry_ledger.py", "scripts/ee_symbols.py"):
                (gt4 / name).touch()
            tool.touch()
            dest = folder / "support"
            with patch.object(package, "runtime_bundle", lambda dest, work: (dest / "runtime.zip").touch()):
                package.support(dest, folder, gt4, tool)
            packed = {path.relative_to(dest).as_posix() for path in dest.rglob("*") if path.is_file()}
        self.assertEqual(packed, check_artifacts.COMMON | {"tt-disc" + package.EXE})

    def test_every_tool_that_the_setup_uses_is_packed(self):
        """A new tool that desktop.py imports would otherwise be missing only on the player's computer."""
        # desktop.py starts translate.py as a program. ps2nr_sdk.py works from a checkout only: the package brings runtime.zip instead.
        needed, more = set(), {"desktop", "translate"}
        while more - {"ps2nr_sdk"}:
            name = (more - {"ps2nr_sdk"}).pop()
            more.remove(name)
            needed.add(name)
            for node in ast.walk(ast.parse((ROOT / f"tools/{name}.py").read_text(encoding="utf-8"))):
                names = [alias.name for alias in node.names] if isinstance(node, ast.Import) else [node.module] if isinstance(node, ast.ImportFrom) else []
                more |= {n for n in names if n and (ROOT / f"tools/{n}.py").is_file()} - needed
        self.assertEqual({f"tools/{name}.py" for name in needed}, set(package.TOOLS))


if __name__ == "__main__":
    unittest.main()
