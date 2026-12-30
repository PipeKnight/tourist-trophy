"""Upgrade an isolated check_install profile using two actual package entry points."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import time

from desktop import EUROPE, USA, fingerprint, program_in, valid
from check_install import (add_graphics_options, check_launch_cache, check_play_settings, check_route,
                           check_volume_scan, comparison_files, disc_record, player_hashes, verify_preparation,
                           verify_libraries, verify_session)
from probe import PROGRAMS, check_compiler
from retail_clocks import RELEASED, check_cycles
from routes import LAGUNA


def verify_copy(slot, origin):
    """Audit the original warm-up paths and the independently copied installation."""
    origin = origin.resolve(strict=True)
    if slot.resolve(strict=True) != slot or slot.is_relative_to(origin) or origin.is_relative_to(slot):
        raise RuntimeError("Use separate original and copied installations")
    if not valid(origin) or not valid(slot):
        raise RuntimeError("Incomplete original or copied installation")
    evidence = ("ready.json", "warm.log", "motegi.log", "programs.log", "reload.log")
    for name in evidence:
        if (slot / name).read_bytes() != (origin / name).read_bytes():
            raise RuntimeError(f"Copied setup differs from original: {name}")
    # The receipt covers the runner, guest and VU files. Reject links so
    # the test cannot change the original through one of these paths.
    for name in (*json.loads((slot / "ready.json").read_bytes()), *evidence):
        path = slot / name
        if (not path.is_relative_to(slot) or path.resolve(strict=True) != path or
                path.stat().st_nlink != 1 or path.samefile(origin / name)):
            raise RuntimeError(f"Expected an independent copy of {name}")
    if list(slot.glob("*.ps2")) or list((slot / "game").glob("*.ps2")):
        raise RuntimeError("Unexpected card in copied setup")
    verify_preparation(origin)
    verify_libraries(slot)


def verify_launch(log, slot, program, *, release=None, isolated=True, compared=True, api="auto",
                  presentation="standard"):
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
        check_route(warm, program, 4500, None, 4494, LAGUNA)
        check_cycles(warm, program, "warm.log", 4500, release=release)
        count, _ = check_compiler(warm, slot / "vu", True)
        if count != 69:
            raise RuntimeError(f"Expected a complete US-only Laguna warm-up: {slot}")
    elif not motegi or not reload:
        raise RuntimeError(f"Incomplete regional preparation logs: {slot}")
    boot = check_launch_cache(log, slot, program, count, isolated=isolated)
    check_play_settings(boot, api, presentation, "classic")
    verify_session(log, program, release=release, compared=compared)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("disc", type=Path)
    parser.add_argument("profile", type=Path, help="disposable TT [QA] .../player profile")
    add_graphics_options(parser)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--previous-slot", help="existing setup slot name when the profile has multiple builds")
    parser.add_argument("--previous-build", choices=(*RELEASED, "ps2nr", "ps2nr-shared"), default="1.0",
                        help="version of the previous package; ps2nr-shared still used the public quick save folders")
    parser.add_argument("--previous-shared-other", type=Path, metavar="ISO",
                        help="other edition last compared by 1.0.x in a two-disc profile")
    reuse = parser.add_mutually_exclusive_group()
    reuse.add_argument("--reuse", action="store_true",
                       help="require a packaging-only update to reuse the existing installation")
    reuse.add_argument("--candidate-slot", help="repeat rollback and forward with a separately prepared candidate")
    parser.add_argument("--candidate-origin", type=Path, help="original prepared slot when --candidate-slot is a copy")
    args = parser.parse_args()
    if args.candidate_origin and not args.candidate_slot:
        parser.error("--candidate-origin requires --candidate-slot")
    if args.previous_shared_other and args.previous_build != "1.0":
        parser.error("--previous-shared-other requires --previous-build 1.0")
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
    if args.candidate_origin:
        if args.candidate_origin.resolve(strict=True).is_relative_to(data):
            parser.error("Keep the original candidate outside the disposable profile")
        verify_copy(prepared[0].parent, args.candidate_origin)
    protected = player_hashes(data)
    program = program_in(old.parent / "game")
    card = "TouristTrophy-PAL.ps2" if program == EUROPE else "TouristTrophy.ps2"
    if not {data / name for name in (card, "keys.ini", "mods/keep.txt")} <= protected.keys():
        parser.error("Expected the earlier save, key settings and mod fixture")
    protected.update({p: fingerprint(p) for p in initial})
    stage = Path(tempfile.mkdtemp(prefix="upgrade-", dir=data.parent))
    # v0.1.1 never creates a comparison. The 1.0.x launchers had
    # one shared record and may reuse the same EE build as this package.
    records = comparison_files(setup)
    if args.previous_shared_other:
        other = USA if program == EUROPE else EUROPE
        if (args.disc.samefile(args.previous_shared_other) or
                not any(program_in(p.parent / "game") == other for p in initial)):
            parser.error("Expected a second installed edition and its separate disc image")
        disc_record(setup, other, args.previous_shared_other, shared=True)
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
            if args.presentation == "sdl":
                command.extend(["--presentation", "sdl"])
        with (stage / f"{name}.log").open("wb") as stream:
            result = subprocess.run(command, cwd=stage, stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT)
        for path, digest in protected.items():
            if fingerprint(path) != digest:
                raise RuntimeError(f"{name} changed {path}")
        result.check_returncode()
        current = comparison_files(setup)
        output = (stage / f"{name}.log").read_bytes()
        path = setup / f"disc-contents-{program}.json"
        try:
            check_volume_scan(output.decode(errors="replace"), expected=expected is None and path not in records)
        except RuntimeError as err:
            raise RuntimeError(f"{name}: {err}") from err
        if expected is None:
            records.setdefault(path, disc_record(setup, program, args.disc))
        if current != records:
            raise RuntimeError(f"{name} changed the saved disc comparisons")
        if (args.reuse or prepared or expected is not None) and (
                b"Reusing verified EE build and warmed VU cache" not in output):
            raise RuntimeError(f"{name} did not reuse the prepared cache")
        added = set((data / "logs").glob("*.log")) - before
        if expected is None:
            if added:
                raise RuntimeError("Unexpected player session during setup")
        else:
            log, = added
            # A later preparation or launch can change the set of libraries.
            # Capture failures now, but still exercise rollback and forward.
            try:
                previous = name in ("before", "rollback")
                build = args.previous_build if previous else "ps2nr"
                compared = not (previous and args.previous_shared_other)
                verify_launch(log, expected.parent, program, release=build if build in RELEASED else None,
                              isolated=build == "ps2nr", compared=compared,
                              api=args.api, presentation=args.presentation)
            except (RuntimeError, ValueError) as error:
                failures.append(f"{name}: {error}")
        print(f"{name}: {time.monotonic()-start:.1f}s, {len(protected)} hashes intact", flush=True)

    run(args.previous, "before", old)
    run(args.candidate, "prepare")
    if args.reuse:
        new = old
    elif prepared:
        new, = prepared
        if args.candidate_origin:
            verify_copy(new.parent, args.candidate_origin)
        else:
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
    if args.candidate_origin:
        verify_copy(new.parent, args.candidate_origin)
    if failures:
        raise RuntimeError("Upgrade launch checks failed:\n" + "\n".join(failures))
    print(f"Upgrade and rollback passed: {old.parent.name} -> {new.parent.name}")


if __name__ == "__main__":
    main()
