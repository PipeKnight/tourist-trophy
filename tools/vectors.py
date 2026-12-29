"""Find the vector programs that the setup's own races do not start, so that the setup compiles them before the game needs them.

The game unpacks all its vector code into one block and sends it whole to the vector unit. The first race of the setup records what it ran,
and every record holds the whole block. Other tracks, cameras and pages start the same block at other places. A program can start at the
head of the block and behind every end, jump and call. The game also has a table of short entries that begin with a call, and it starts some
of them one instruction later, past the call. Nothing here names an address, so both discs work the same way.

The method is the one of my Kaido Racer port (kaido-battle-2, tools/vectors.py), which reads the code from the program file."""
import struct

CALLS = (0x21, 0x25)         # BAL, JALR
JUMPS = (0x20, 0x24, *CALLS)  # B, JR


def starts(code):
    """The places of the block where a program can start."""
    found = {0}
    for i, (low, up) in enumerate(struct.iter_unpack("<II", code)):
        jump = low >> 25 if not up >> 31 else None  # with bit 31 the lower half is a number
        if jump in CALLS:
            found.add((i + 1) * 8)
        if jump in JUMPS or up >> 30 & 1:           # behind the instruction that still runs
            found.add((i + 2) * 8)
    return sorted(place for place in found if place < len(code) and any(code[place:place + 64]))


def programs(recorded):
    """Name and content of a file for each start in the recorded blocks, as the runner takes them from PS2_VU_PREPARE."""
    blocks = {path.read_bytes() for path in recorded.glob("*.bin")}
    for number, code in enumerate(sorted(blocks)):
        for place in starts(code):
            yield f"{number}_{place:04X}.bin", code
