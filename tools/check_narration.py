"""Check the replay narration gate and its action handlers in a private v1.00 translation."""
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
    # The second and fourth callers skip more than the help text. Check the
    # actual callbacks behind those branches: two return immediately and
    # the third only reserves and releases stack space in the retail code.
    actions = {call + 0x7B0: gate - 8, call + 0xA28: gate + 80,
               call + 0xAA4: gate - 8, call + 0xAAC: gate + 24}
    for pc, target in actions.items():
        guard = call + (0x740 if pc == call + 0x7B0 else 0x9D0)
        if (not guard + 16 <= pc < guard + 12 + 4 * (branches[guard] & 0xFFFF) or
                data(pc, 4) != struct.pack("<I", 0x0C000000 | (target >> 2))):
            raise ValueError(f"Different gated replay call at {pc:#x}")
    for pc in (gate - 8, gate + 80):
        if struct.unpack("<II", data(pc, 8)) != (0x03E00008, 0):
            raise ValueError(f"Expected an empty replay callback at {pc:#x}")
    if struct.unpack("<III", data(gate + 24, 12)) != (0x27BDFF90, 0x03E00008, 0x27BD0070):
        raise ValueError("Replay callback does more than restore its stack pointer")

    calls = {**dict.fromkeys(branches, gate), **actions}
    dispatch, translated = {}, {}
    for path in (game / "generated").glob("unit_*.cpp"):
        text = path.read_text()
        for pc in set(calls.values()):
            label = f"L_{pc:08X}"
            if label + ":" not in text:
                continue
            case = re.search(r"case (\d+u): goto " + label + ";", text)
            block = text.split(label + ":", 1)[1].split("\nL_", 1)[0]
            head = "c.budget -= 2;"
            delay = ""
            if pc == gate:
                delay = "c.r[2].d[0] = 0ull + 0ull; "
            elif pc == gate + 24:
                head = "set32(c.r[29], c.r[29].w[0] - 112u); c.budget -= 3;"
                delay = "set32(c.r[29], c.r[29].w[0] + 112u); "
            expected = head + " { const std::uint32_t t = c.r[31].w[0]; " + delay + "c.pc = t; return; }"
            if not case or " ".join(block.split()) != expected:
                raise ValueError(f"Unexpected translated replay handler at {pc:#x}")
            dispatch[pc] = (path.stem, case[1])
        for pc, target in calls.items():
            label = f"L_{pc+8:08X}:"
            if label not in text:
                continue
            before, after = text.split(label, 1)
            line = before.splitlines()[-1]
            direct = re.search(r"(unit_[0-9A-F]+)\(c, (\d+u), depth \+ 1u\)", line)
            if not direct or f"c.pc = 0x{target:08X}u;" not in line:
                raise ValueError(f"Unexpected translated call at {pc:#x}")
            translated[pc] = direct.groups()
            if pc in branches:
                branch = branches[pc]
                dest = pc + 12 + 4 * (branch & 0xFFFF)
                condition = "==" if branch >> 16 == 0x5040 else "!="
                if not re.search(r"c\.r\[2\]\.d\[0\] " + condition + rf" 0ull.*goto L_{dest:08X};",
                                 after.split("\nL_", 1)[0]):
                    raise ValueError(f"Unexpected translated replay branch at {pc:#x}")
    for pc, target in calls.items():
        if target not in dispatch or translated.get(pc) != dispatch[target]:
            raise ValueError(f"Missing or misdirected translated call at {pc:#x}")
    print(f"{program}: guest and translation agree: {call:#x} calls {gate:#x}, "
          f"returns zero and skips ReplayHelpNarration to {skip:#x}; "
          "four gate calls and four calls to three empty handlers matched")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path, help="directory with the program and generated/ desktop units")
    check(parser.parse_args().game)
