"""Upgrade an isolated check_install profile using two actual package entry points."""
import argparse
from pathlib import Path
import subprocess
import tempfile
import time

from desktop import EUROPE, fingerprint, program_in, valid
from check_install import check_launch_cache, check_route, player_hashes, verify_preparation, verify_session
from probe import PROGRAMS, check_compiler
from retail_clocks import RELEASED, check_cycles
from routes import LAGUNA


def verify_launch(log, slot, program, *, release=None, isolated=True):
    """A read-only boot can succeed with the wrong card or a partially loaded cache.

    release: a key of retail_clocks.RELEASED, or None for a build with ps2nr. isolated: it has its own quick save folders."""
    if release and isolated:
        raise ValueError("The released versions share the public quick save folders")
    pal = program == EUROPE
    # The US-only v0.1.0 installer warmed Laguna and had no Motegi or reload step.
    # Up to 1.0.1 the setup compiled only the programs of its two races.
    count = PROGRAMS if (slot / "programs.log").is_file() else 76 if pal else 75
    motegi = (slot / "motegi.log").is_file()
    reload = (slot / "reload.log").is_file()
    if release == "0.1" and not pal and not motegi and not reload:
        warm = (slot / "warm.log").read_text(encoding="utf-8", errors="replace")
        count, _ = check_compiler(warm, slot / "vu", True)
        check_route(warm, program, 4500, 4494, LAGUNA)
        check_cycles(warm, program, "warm.log", 4500, release=release)
        if count != 69:
            raise RuntimeError(f"Expected a complete US-only Laguna warm-up: {slot}")
    elif not motegi or not reload:
        raise RuntimeError(f"Incomplete regional preparation logs: {slot}")
    check_launch_cache(log, slot, program, count, isolated=isolated)
    verify_session(log, program, release=release)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("disc", type=Path)
    parser.add_argument("profile", type=Path, help="disposable TT [QA] .../player profile")
    parser.add_argument("--api", default="auto")
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--previous-slot", help="existing setup slot name when the profile has multiple builds")
    parser.add_argument("--previous-build", choices=(*RELEASED, "ps2nr", "ps2nr-shared"), default="1.0",
                        help="version of the previous package; ps2nr-shared still used the public quick save folders")
    reuse = parser.add_mutually_exclusive_group()
    reuse.add_argument("--reuse", action="store_true",
                       help="require a packaging-only update to reuse the existing installation")
    reuse.add_argument("--candidate-slot", help="repeat rollback and forward with a separately prepared candidate")
    args = parser.parse_args()
    data = args.profile.resolve(strict=True)
    if data.name != "player" or not data.parent.name.startswith("TT [QA] "):
        parser.error("Use a disposable test installation")
    setup = data / "cache/setup"
    initial = set(setup.glob("*/ready.json"))
    selected = [p for p in initial if args.previous_slot is None or p.parent.name == args.previous_slot]
    if len(selected) != 1 or not all(valid(p.parent) for p in initial):
        parser.error("Expected verified installations and one previous build; use --previous-slot to select it")
    old, = selected
    prepared = [p for p in initial if p.parent.name == args.candidate_slot]
    if args.candidate_slot is not None and (len(prepared) != 1 or old in prepared):
        parser.error("Expected a separate, verified candidate installation")
    if prepared and program_in(prepared[0].parent / "game") != program_in(old.parent / "game"):
        parser.error("Candidate and previous installation must use the same region")
    protected = player_hashes(data)
    program = program_in(old.parent / "game")
    card = "TouristTrophy-PAL.ps2" if program == EUROPE else "TouristTrophy.ps2"
    if not {data / name for name in (card, "keys.ini", "mods/keep.txt")} <= protected.keys():
        parser.error("Expected the earlier save, key settings and mod fixture")
    protected.update({p: fingerprint(p) for p in initial})
    stage = Path(tempfile.mkdtemp(prefix="upgrade-", dir=data.parent))
    failures = []
    print(stage, flush=True)

    def run(entry, name, expected=None):
        before = set((data / "logs").glob("*.log"))
        start = time.monotonic()
        command = [entry.resolve(strict=True), "--disc", args.disc.resolve(strict=True),
                   "--data-dir", data, "--setup-dir", setup, "--api", args.api, "--jobs", str(args.jobs)]
        if expected is None:
            command.append("--prepare")
        else:
            command.extend(["--direct", "--frames", "600", "--size", "1280x720"])
        with (stage / f"{name}.log").open("wb") as stream:
            result = subprocess.run(command, cwd=stage, stdout=stream, stderr=subprocess.STDOUT)
        for path, digest in protected.items():
            if fingerprint(path) != digest:
                raise RuntimeError(f"{name} changed {path}")
        result.check_returncode()
        if (args.reuse or prepared or expected is not None) and (
                b"Reusing verified EE build and warmed VU cache" not in (stage / f"{name}.log").read_bytes()):
            raise RuntimeError(f"{name} did not reuse the prepared cache")
        added = set((data / "logs").glob("*.log")) - before
        if expected is None:
            if added:
                raise RuntimeError("Unexpected player session during setup")
        else:
            log, = added
            # A later preparation or launch can change the set of libraries.
            # Capture failures now, but still exercise rollback and forward.
            build = args.previous_build if name in ("before", "rollback") else "ps2nr"
            try:
                verify_launch(log, expected.parent, program, release=build if build in RELEASED else None,
                              isolated=build == "ps2nr")
            except (RuntimeError, ValueError) as error:
                failures.append(f"{name}: {error}")
        print(f"{name}: {time.monotonic()-start:.1f}s, {len(protected)} hashes intact", flush=True)

    run(args.previous, "before", old)
    run(args.candidate, "prepare")
    if args.reuse:
        new = old
    elif prepared:
        new, = prepared
        verify_preparation(new.parent)
    else:
        new, = set(setup.glob("*/ready.json")) - initial
        verify_preparation(new.parent)
    expected = initial | {new}
    if program_in(new.parent / "game") != program or not all(valid(p.parent) for p in expected):
        raise RuntimeError("The updated and rollback installations must both be usable")
    protected[new] = fingerprint(new)
    run(args.candidate, "after", new)
    run(args.previous, "rollback", old)
    run(args.candidate, "forward", new)
    if set(setup.glob("*/ready.json")) != expected or not all(valid(s.parent) for s in expected):
        raise RuntimeError("Unexpected or invalid setup slots after rollback and forward")
    # Always exercise rollback and forward even if e.g. an audio sink stalled.
    if failures:
        raise RuntimeError("Upgrade launch checks failed:\n" + "\n".join(failures))
    print(f"Upgrade and rollback passed: {old.parent.name} -> {new.parent.name}")


if __name__ == "__main__":
    main()
