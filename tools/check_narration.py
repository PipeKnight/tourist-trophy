"""Verify the replay narration help gate in a private v1.00 desktop translation."""
import argparse
from pathlib import Path
import re
import struct

from translate import EUROPE, USA, program_in


def check(game):
    program = program_in(game)
    call = {USA: 0x36DA04, EUROPE: 0x26F6E4}[program]
    elf = (game / program).read_bytes()
    start, = struct.unpack_from("<I", elf, 28)
    stride, count = struct.unpack_from("<HH", elf, 42)
    segments = [struct.unpack_from("<5I", elf, start + i * stride) for i in range(count)]

    def data(address, size):
        for kind, offset, base, _, length in segments:
            if kind == 1 and base <= address and address + size <= base + length:
                pos = offset + address - base
                return elf[pos:pos + size]
        raise ValueError(f"Unmapped address {address:#x}")

    # JAL, delay slot, BEQL v0,zero. The skipped block builds the help
    # label in a0 using LUI and ADDIU across another call's delay slot.
    code = struct.unpack("<15I", data(call, 60))
    if (code[0] >> 26 != 3 or code[2] >> 16 != 0x5040 or code[10] >> 16 != 0x3C04 or
            code[11] >> 26 != 3 or code[12] >> 16 != 0x2484):
        raise ValueError("Unrecognized replay help code; inspect this disc separately")
    gate = (code[0] & 0x3FFFFFF) << 2
    skip = call + 12 + 4 * (code[2] & 0xFFFF)
    label = ((code[10] & 0xFFFF) << 16) + struct.unpack("<h", data(call + 48, 2))[0]
    name = b"ReplayHelpNarration\0"
    if skip != call + 60 or data(label, len(name)) != name:
        raise ValueError("Branch does not skip the replay narration help lookup")
    # JR ra with DADDU v0,zero,zero in its delay slot. This is the game's
    # own constant false result, independent of sound configuration.
    if struct.unpack("<II", data(gate, 8)) != (0x03E00008, 0x0000102D):
        raise ValueError("Guest narration gate is not a constant false return")

    # Three other replay paths consult the same gate. One branches on
    # nonzero instead, falling through to a tail call in these editions.
    branches = {call: 0x5040000C, call + 0x740: 0x5040001C,
                call + 0x888: 0x14400006, call + 0x9D0: 0x5040003B}
    for pc, branch in branches.items():
        jal, _, test = struct.unpack("<3I", data(pc, 12))
        if jal != code[0] or test != branch:
            raise ValueError(f"Different replay gate or branch at {pc:#x}")
    found_return = False
    found = set()
    for path in (game / "generated").glob("unit_*.cpp"):
        text = path.read_text()
        if f"L_{gate:08X}:" in text:
            block = text.split(f"L_{gate:08X}:", 1)[1].split("\nL_", 1)[0]
            if "c.r[2].d[0] = 0ull + 0ull;  c.pc = t; return;" in block:
                found_return = True
        for pc, branch in branches.items():
            label = f"L_{pc+8:08X}:"
            if label not in text:
                continue
            before, after = text.split(label, 1)
            target = pc + 12 + 4 * (branch & 0xFFFF)
            condition = "==" if branch >> 16 == 0x5040 else "!="
            if (f"c.pc = 0x{gate:08X}u;" in before.splitlines()[-1] and
                    re.search(r"c\.r\[2\]\.d\[0\] " + condition + rf" 0ull.*goto L_{target:08X};",
                              after.split("\nL_", 1)[0])):
                found.add(pc)
    if not found_return or found != branches.keys():
        raise ValueError(f"Missing desktop translation evidence: return={found_return}, callers={found}")
    print(f"{program}: guest and translation agree: {call:#x} calls {gate:#x}, "
          f"returns zero and skips ReplayHelpNarration to {skip:#x}; all four callers matched")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path, help="directory with the program and generated/ desktop units")
    check(parser.parse_args().game)
