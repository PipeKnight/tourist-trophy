"""Install a second disc into a disposable check_install profile and alternate both regions."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile

from check_install import (add_graphics_options, check_launch_cache, check_play_settings, check_volume_scan,
                           comparison_files, comparison_path, disc_record, player_hashes, verify_preparation,
                           verify_session)
from check_upgrade import verify_copy
from probe import PROGRAMS
from desktop import EUROPE, USA, fingerprint, program_in, valid


def expected_records(setup, discs, editions, *, shared=False):
    """Editions are in preparation order; v1.0.0 remembers only the last one."""
    selected = list(editions)
    if shared:
        selected = selected[-1:]
    return {comparison_path(setup, key, shared): disc_record(setup, key, discs[key], shared=shared)
            for key in selected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path)
    parser.add_argument("profile", type=Path, help="TT [QA] .../player from check_install")
    parser.add_argument("usa", type=Path)
    parser.add_argument("europe", type=Path)
    parser.add_argument("other_card", type=Path, nargs="?", help="reference card for the edition not installed yet")
    parser.add_argument("--prepared-first", choices=(USA, EUROPE),
                        help="test only alternating launches on an already prepared two-disc profile")
    parser.add_argument("--usa-origin", type=Path, help="original US slot if its installation was copied")
    parser.add_argument("--europe-origin", type=Path, help="original European slot if its installation was copied")
    parser.add_argument("--shared-comparison", action="store_true",
                        help="1.0.x: the second prepared edition owns disc-contents.json")
    add_graphics_options(parser)
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    data = args.profile.resolve(strict=True)
    if data.name != "player" or not data.parent.name.startswith("TT [QA] "):
        parser.error("Use a disposable check_install profile")
    setup = data / "cache/setup"
    initial = list(setup.glob("*/ready.json"))
    if bool(args.other_card) == bool(args.prepared_first):
        parser.error("Supply either the other card or --prepared-first")
    if len(initial) != (2 if args.prepared_first else 1) or not all(valid(p.parent) for p in initial):
        parser.error("Unexpected number of installations or invalid receipt")
    slots = {program_in(p.parent / "game"): p.parent for p in initial}
    if len(slots) != len(initial):
        parser.error("Expected one installation per edition")
    first = args.prepared_first or next(iter(slots))
    origins = {}
    for edition, origin in ((USA, args.usa_origin), (EUROPE, args.europe_origin)):
        if origin is None:
            continue
        if edition not in slots:
            parser.error("Only supply an origin for an existing installation")
        origin = origin.resolve(strict=True)
        if origin.is_relative_to(data) or not valid(origin) or program_in(origin / "game") != edition:
            parser.error(f"Expected an original {edition} installation outside the disposable profile")
        origins[edition] = origin
    for edition, slot in slots.items():
        if edition in origins:
            verify_copy(slot, origins[edition])
        else:
            verify_preparation(slot)
    other = EUROPE if first == USA else USA
    discs = {USA: args.usa.resolve(strict=True), EUROPE: args.europe.resolve(strict=True)}
    shared = args.shared_comparison
    order = [first, other] if args.prepared_first else [first]
    records = expected_records(setup, discs, order, shared=shared)
    # An upgraded profile may still contain the release's shared record.
    # Preserve it through every launch without using it for either edition.
    previous = comparison_path(setup, first, True)
    if not shared and previous.is_file():
        records[previous] = previous.stat().st_mtime_ns, previous.read_bytes()
    if comparison_files(setup) != records:
        parser.error("Expected only the comparison records for the prepared editions")
    cards = {USA: "TouristTrophy.ps2", EUROPE: "TouristTrophy-PAL.ps2"}
    expected = [data / name for name in (cards[first], "keys.ini", "mods/keep.txt")]
    if args.prepared_first:
        expected.append(data / cards[other])
    if not all(p.is_file() for p in expected):
        parser.error("Expected reference cards for the prepared editions, bindings and mod")
    if args.other_card:
        with args.other_card.open("rb") as src, (data / cards[other]).open("xb") as dest:
            shutil.copyfileobj(src, dest)
    protected = player_hashes(data)
    protected.update({p: fingerprint(p) for p in initial})
    stage = Path(tempfile.mkdtemp(prefix="regions-", dir=data.parent))
    failures = []
    print(stage, flush=True)

    def run(edition, step, prepare=False, missing=False):
        before = set((data / "logs").glob("*.log"))
        command = [args.program.resolve(strict=True), "--disc", discs[edition], "--data-dir", data,
                   "--setup-dir", setup, "--jobs", str(args.jobs), "--api", args.api]
        command.extend(["--prepare"] if prepare else ["--direct", "--quick-start", "--frames", "600"])
        if not prepare and args.presentation == "sdl":
            command.extend(["--presentation", "sdl"])
        log = stage / f"{step}.log"
        with log.open("wb") as stream:
            result = subprocess.run(command, cwd=stage, stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT)
        text = log.read_text(errors="replace")
        check_volume_scan(text, expected=prepare)
        if prepare:
            records[comparison_path(setup, edition, shared)] = disc_record(setup, edition, discs[edition], shared=shared)
        if comparison_files(setup) != records:
            raise RuntimeError(f"{step} changed the disc comparisons")
        for path, digest in protected.items():
            if fingerprint(path) != digest:
                raise RuntimeError(f"{step} changed {path}")
        added = set((data / "logs").glob("*.log")) - before
        if missing:
            if not result.returncode or "run --prepare to repair" not in text or added:
                raise RuntimeError(f"Unprepared edition did not fail cleanly: {log}")
        else:
            result.check_returncode()
            if prepare:
                if added or "Reusing verified EE build" in text:
                    raise RuntimeError(f"Unexpected game start or cross-region reuse: {log}")
                new, = set(setup.glob("*/ready.json")) - set(initial)
                slots[edition] = new.parent
                protected[new] = fingerprint(new)
                verify_preparation(new.parent)
            else:
                session, = added
                if "Reusing verified EE build" not in text:
                    raise RuntimeError(f"Missing cache reuse: {session}")
                boot = check_launch_cache(session, slots[edition], edition, PROGRAMS)
                check_play_settings(boot, args.api, args.presentation, "classic")
                try:
                    verify_session(session, edition, compared=not shared or edition == other)
                except RuntimeError as error:
                    # Preserve all four session logs for comparison. File changes,
                    # wrong caches and process failures still stop immediately.
                    failures.append(f"{step} {edition}: {error}")
        if (set(setup.glob("*/ready.json")) != {slot / "ready.json" for slot in slots.values()} or
                any(not valid(slot) or program_in(slot / "game") != key for key, slot in slots.items())):
            raise RuntimeError(f"Invalid installation after {step}")
        print(f"{step}: {edition}, {len(protected)} protected hashes intact", flush=True)

    if not args.prepared_first:
        run(other, "refuse", missing=True)
        run(other, "prepare", prepare=True)
    for i, edition in enumerate((first, other, first, other)):
        run(edition, f"direct-{i}")
    for edition, origin in origins.items():
        verify_copy(slots[edition], origin)
    if failures:
        raise RuntimeError("Region launch checks failed:\n" + "\n".join(failures))


if __name__ == "__main__":
    main()
