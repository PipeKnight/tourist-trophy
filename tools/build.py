"""Build a local Tourist Trophy boot probe. No game files are fetched."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import together


ROOT = Path(__file__).resolve().parents[1]
GT4 = "fa4ce44e6083b317110bb82a3e63d9c3d023953c"
PS2 = "1b4808793a12c45125262fd2d5f50a9ec9f7c020"
EXE = ".exe" if os.name == "nt" else ""


def run(*command):
    together.run(command)


def dependency(path, repo, revision):
    if not path.exists():
        run("git", "init", "-q", path)
        run("git", "-C", path, "fetch", "--depth=1", f"https://github.com/{repo}.git", revision)
        run("git", "-C", path, "checkout", "-q", "--detach", revision)
    head = subprocess.check_output(["git", "-C", path, "rev-parse", "HEAD"], stdin=subprocess.DEVNULL, text=True).strip()
    if head != revision:
        raise SystemExit(f"Expected {repo} at {revision}; check {path}")
    return path


def build_disc_tool(gt4, work, jobs=6):
    cargo = work / "cargo"
    artifacts = subprocess.check_output(
        ["cargo", "build", "--locked", "--jobs", str(jobs), "--manifest-path", gt4 / "launcher/Cargo.toml",
         "--target-dir", cargo, "-p", "gt4l-disc", "--message-format=json-render-diagnostics"],
        stdin=subprocess.DEVNULL, encoding="utf-8")
    # New Cargo layouts can put every crate in its own build/<crate>/<id>/out.
    # rustc also needs transitive dependencies and the proc-macro libraries.
    deps = sorted({Path(file).parent for item in map(json.loads, artifacts.splitlines())
                   if item["reason"] == "compiler-artifact"
                   for file in item["filenames"] if file.endswith((".rlib", ".dll", ".dylib", ".so"))})
    tool = work / ("tt-disc" + EXE)
    run("rustc", "--edition", "2021", ROOT / "tools/disc.rs",
        "--extern", f"gt4l_disc={cargo / 'debug/libgt4l_disc.rlib'}",
        *(f"-Ldependency={directory}" for directory in deps), "-o", tool)
    return tool


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--tools-only", action="store_true", help="no disc required")
    mode.add_argument("--disc", type=Path, help="local USA or European DVD ISO")
    parser.add_argument("--gt4", type=Path, help="use a local task/tt-target source snapshot")
    parser.add_argument("--work", type=Path, default=ROOT / "local")
    parser.add_argument("--jobs", type=int, default=6)
    args = parser.parse_args()
    work = args.work.resolve()
    if work.is_relative_to(ROOT) and not work.is_relative_to(ROOT / "local"):
        parser.error("Use local/ or a directory outside the checkout for private build data")
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    work.mkdir(parents=True, exist_ok=True)
    gt4 = (args.gt4.resolve() if args.gt4 else
           dependency(work / "gt4", "AlexWooz/gt4-staticrecomp", GT4))
    donor = dependency(work / "ps2-web-recomp", "snuri00/ps2-web-recomp", PS2)
    disc_tool = build_disc_tool(gt4, work, args.jobs)
    game = work / "game"
    if args.disc:
        run(disc_tool, args.disc.resolve(strict=True), game)
    build = work / ("win" if os.name == "nt" else sys.platform)
    compiler = os.environ.get("CXX", "clang-cl" if os.name == "nt" else "clang++")
    configure = ["cmake", "-S", donor, "-B", build, "-G", "Ninja",
                 "-DCMAKE_BUILD_TYPE=Release", f"-DCMAKE_CXX_COMPILER={compiler}",
                 "-DCMAKE_DISABLE_FIND_PACKAGE_SDL2=ON"]
    compile_target = ["cmake", "--build", build, "-j", str(args.jobs), "--target"]
    run(*configure, "-DPS2_GENERATED=")
    run(*compile_target, "eerecomp", "ps2runtime")
    if args.tools_only:
        return
    generated = game / "generated"
    run(sys.executable, "-X", "utf8", "-B", ROOT / "tools/translate.py", gt4, build / ("eerecomp" + EXE), game)
    run(*configure, f"-DPS2_GENERATED={generated}")
    run(*compile_target, "ps2run")
    print("Local boot probe:", build / ("ps2run" + EXE))


if __name__ == "__main__":
    main()
