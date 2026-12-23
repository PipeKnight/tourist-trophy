"""Exercise disc selection with private metadata fixtures from either v1.00 disc."""
import argparse
from pathlib import Path
import struct
import subprocess
import tempfile

from translate import EUROPE, program_in


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("tool", type=Path)
    p.add_argument("disc", type=Path)
    args = p.parse_args()
    with tempfile.TemporaryDirectory(prefix="TT [variant] ") as tmp:
        root = Path(tmp)
        image = root / "variant.iso"
        with args.disc.open("rb") as f:
            data = bytearray(f.read(4 * 1024 * 1024))

        def record(name):
            return data.index(name + b";1", 17 * 2048) - 33

        def offset(name):
            return struct.unpack_from("<I", data, record(name) + 2)[0] * 2048

        def both(pos, value):
            struct.pack_into("<I", data, pos, value)
            struct.pack_into(">I", data, pos + 4, value)

        def check(destination, error=None):
            image.write_bytes(data)
            result = subprocess.run([args.tool, image, root / destination], capture_output=True, text=True)
            if bool(result.returncode) != bool(error) or (error and error not in result.stderr):
                raise RuntimeError(f"{destination}: wanted {error or 'success'}, got {result}")
            print(destination, error or result.stdout.strip())

        # Relocate the CNF and use a one-sector stand-in for the unneeded
        # game volume. No fixture is playable or written over the input.
        check("short", "truncated")
        both(16 * 2048 + 80, len(data) // 2048)
        both(record(b"TT.VOL") + 2, 2047)
        both(record(b"TT.VOL") + 10, 2048)
        cnf = offset(b"SYSTEM.CNF")
        data[2046 * 2048:2047 * 2048] = data[cnf:cnf+2048]
        both(record(b"SYSTEM.CNF") + 2, 2046)
        check("relocated")
        name = program_in(root / "relocated")
        serial = name.encode("ascii")
        video, wrong = (b"PAL", b"NTSC") if name == EUROPE else (b"NTSC", b"PAL")
        text = offset(b"SYSTEM.CNF")
        mode = data.index(video, text)
        size = record(b"SYSTEM.CNF") + 10
        length = struct.unpack_from("<I", data, size)[0]
        original = data[text:text+2048]
        changed = original[:length].replace(video, wrong)
        data[text:text+len(changed)] = changed
        both(size, len(changed))
        check("mismatched-mode", "found " + name.replace("_", "-").replace(".", "") + " " + wrong.decode())
        data[text:text+2048] = original
        both(size, length)
        version = data.index(b"1.00", text)
        data[version:version+4] = b"1.01"
        check("relocated")
        boot = data.index(serial, text)
        data[boot:boot+11] = b"SLUS_207.21"
        check("foreign", "SLUS-20721")
        data[boot:boot+11] = b"CUSTOM1.ELF"
        check("custom", "Custom boot loader")
        data[boot:boot+11] = serial
        loader = data.lower().index(b"core.tt", offset(serial))
        data[loader] ^= 1
        check("replacement", "Custom loader")
        data[loader] ^= 1
        data[offset(b"PADMAN.IRX") + 100] ^= 1
        check("relocated", "dependencies differ")
        check("updated")
        if (root / "updated" / name).read_bytes() != (root / "relocated" / name).read_bytes():
            raise RuntimeError("Changing an IOP dependency changed the EE program")


if __name__ == "__main__":
    main()
