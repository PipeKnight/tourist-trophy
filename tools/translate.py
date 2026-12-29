"""Reproduce the two-pass Tourist Trophy EE translation, entirely locally."""
import argparse
import hashlib
import json
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path


USA = "SCUS_975.02"
EUROPE = "SCES_533.72"


def program_in(game):
    programs = [name for name in (USA, EUROPE) if (game / name).is_file()]
    if len(programs) != 1:
        raise ValueError(f"Expected exactly one Tourist Trophy program in {game}")
    return programs[0]


def video_mode(program):
    return {USA: "--ntsc", EUROPE: "--pal"}[program]


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory(gt4, tool, elf, generated):
    inputs = [tool, elf, Path(__file__)]
    inputs.extend(gt4 / "scripts" / name for name in
                  ("ee_entry_ledger.py", "ee_symbols.py", "spec2_entry_seeds.py"))
    return {
        "inputs": {path.name: fingerprint(path) for path in inputs},
        "units": {path.name: fingerprint(path) for path in generated.iterdir() if path.is_file()},
    }


def translate(tool, elf, output, entries=None):
    command = [tool, elf, "--out", output]
    if entries:
        command.extend(["--entries", entries])
    report = subprocess.check_output(command, stdin=subprocess.DEVNULL, text=True)
    print(report, end="", flush=True)
    if not re.search(r"rejected seeds 0\b", report):
        raise RuntimeError("The translator did not accept all entry points")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gt4", type=Path)
    parser.add_argument("translator", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--desktop", action="store_true", help="use ps2-native-recomp coverage")
    args = parser.parse_args()
    sys.path.insert(0, str(args.gt4.resolve() / "scripts"))
    import spec2_entry_seeds as seeds

    elf = args.work / program_in(args.work)
    output = args.work / "generated"
    receipt = args.work / "translation.json"
    if output.exists():
        if receipt.is_file() and json.loads(receipt.read_text(encoding="utf-8")) == inventory(
                args.gt4, args.translator, elf, output):
            print("Reusing verified translation")
            return
        parser.error(f"{output} is incomplete or inputs changed; use a fresh working directory")
    with tempfile.TemporaryDirectory(dir=args.work) as tmp:
        first = Path(tmp) / "baseline"
        translate(args.translator, elf, first)
        delta = seeds.collect(elf, first)
        addresses = sorted(delta["candidates"])
        # The donor reads every token as a hex PC. The legacy writer's count
        # header would be interpreted as another entry point.
        entries = args.work / "entries.txt"
        entries.write_text("".join(f"0x{pc:08X}\n" for pc in addresses), encoding="ascii", newline="\n")
        print(f"Recovered {len(addresses)} additional entries", flush=True)
        staged = Path(tmp) / "generated"
        translate(args.translator, elf, staged, entries)
        registered = seeds.ledger.translated_entries(staged)
        entry = struct.unpack_from("<I", elf.read_bytes(), 24)[0]
        required = {entry, *addresses}
        digest = fingerprint(elf)
        expected = None
        if digest == "97bf58d31538d542e86898e300ebed8a6309881c7c67327d026e8e6a1b11b614":
            required.add(0x00202FB0)  # Options on USA v1.00
            expected = (287, 91, 132084) if args.desktop else (287, 992, 129566)
        elif args.desktop and digest == "bddcd74b764208fbaf701fb72186fc177c34344f2946a50aa5b59ee8e2beeb2e":
            expected = (288, 90, 132335)
        if missing := required - registered:
            raise RuntimeError(f"Missing TT entry at {min(missing):#010x}")
        units = list(staged.glob("unit_*.cpp"))
        # Native analysis already finds 901 of the older scanner's 992 targets.
        # Both sets of seeds produced the same 132,084 native dispatch labels.
        if not units:
            raise RuntimeError("No translated EE units")
        if expected and (len(units), len(addresses), len(registered)) != expected:
            raise RuntimeError(f"Unexpected translation coverage for the {elf.name} baseline")
        if not all((staged / name).is_file() for name in ("table.cpp", "units.hpp")):
            raise RuntimeError("Incomplete dispatch table")
        for unit in units:
            if b"stop(" in unit.read_bytes():
                raise RuntimeError(f"Unsupported instruction in {unit.name}")
        print(f"Verified {len(units)} translation units, {len(registered)} dispatch entries")
        receipt.write_text(json.dumps(inventory(args.gt4, args.translator, elf, staged),
                                      sort_keys=True, indent=2) + "\n", encoding="utf-8")
        staged.rename(output)


if __name__ == "__main__":
    main()
