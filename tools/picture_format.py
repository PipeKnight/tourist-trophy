"""The game's picture format, 4:3 or 16:9, read from a place the runner fills.

The game keeps the format in its options, which are saved on the memory card: a flag, and a record with the measurements of the screen. All
code that draws reads those two. Here it reads a copy instead, in 48 unused bytes between the program's code and its data. The runner fills
the copy before every picture (patches/picture-format.patch): with the player's own option, or with 16:9 for --widescreen. The option and
the card stay as they are. The menu that changes the option still works on the option itself.

The layout of the record is described in docs/ULTRAWIDE-NATIVE-STUDY.md of https://github.com/moesuito/gt4-staticrecomp (MIT); the places
in Tourist Trophy were found by comparing its memory at 4:3 and at 16:9.
"""
import struct

LOADED, IN_FILE = 0x100000, 0x1000   # where the code lies in memory and in the program file

# address: (instruction on the disc, instruction used)
PLACES = {
    "SCUS_975.02": {   # flag at 578CD0, record at 578CD4
        0x188660: (0x8C4357DC, 0x2443863C), 0x196EF4: (0x8C4357DC, 0x2443863C), 0x2C4A74: (0x8C4357DC, 0x2443863C),
        0x2C7E3C: (0x8C4357DC, 0x2443863C), 0x2C9538: (0x8C4357DC, 0x2443863C),   # five readers of the flag
        0x15AD0C: (0x8C620010, 0x3C020058), 0x15AD14: (0x8C450014, 0x8C458CD0),   # "wide_mode" for the scripts, which lay out the menus
        0x51AA08: (0x8C830010, 0x3C030058), 0x51AA10: (0x8C620014, 0x8C628CD0),   # the same for other code
        0x2C68CC: (0x8C620014, 0x8C428CD0),
        0x33B050: (0x24420680, 0x8C421D98), 0x33B054: (0x8C431718, 0x00000000), 0x33B058: (0x1464000E, 0x1444000E), 0x33B060: (0x8C420014, 0x8C628CD0),   # two players
        0x3FFB80: (0x8C6257DC, 0x24628630), 0x3FFBCC: (0x244506A4, 0x24658CD4),   # the angle of view and the projection
        0x3FCC68: (0x26320024, 0x3C120058), 0x3FCC8C: (0x0240202D, 0x26448CD4), 0x3FCCC8: (0x0240202D, 0x26448CD4),   # the options take effect
        0x3FCDAC: (0x26240024, 0x2604F7E4)},                                       # the same for the 1080i mode
    "SCES_533.72": {   # flag at 57C5C8, record at 57C5CC
        0x186620: (0x8C4318D4, 0x2443BF34), 0x193CC4: (0x8C4318D4, 0x2443BF34), 0x1A90E4: (0x8C4318D4, 0x2443BF34),
        0x1CFEF4: (0x8C4318D4, 0x2443BF34), 0x1D1C50: (0x8C4318D4, 0x2443BF34),
        0x153044: (0x8C620010, 0x3C020058), 0x15304C: (0x8C450014, 0x8C45C5C8),   # "wide_mode" for the scripts, which lay out the menus
        0x51D9F0: (0x8C830010, 0x3C030058), 0x51D9F8: (0x8C620014, 0x8C62C5C8),   # the same for other code
        0x1CE984: (0x8C620014, 0x8C42C5C8),
        0x25A280: (0x24420680, 0x8C421D98), 0x25A284: (0x8C431718, 0x00000000), 0x25A288: (0x1464000E, 0x1444000E), 0x25A290: (0x8C420014, 0x8C62C5C8),   # two players
        0x301CE8: (0x8C6218D4, 0x2462BF28), 0x301D34: (0x244506A4, 0x2465C5CC),
        0x2FEDD0: (0x26320024, 0x3C120058), 0x2FEDF4: (0x0240202D, 0x2644C5CC), 0x2FEE30: (0x0240202D, 0x2644C5CC),
        0x2FEF14: (0x26240024, 0x2604A654)},
}


def changed(name, program):
    """The program with the changes; the program itself if it is another one."""
    places = {address - LOADED + IN_FILE: change for address, change in PLACES.get(name, {}).items()}
    found = {place: struct.unpack_from("<I", program, place)[0] for place in places if place + 4 <= len(program)}
    known = [place for place, (old, _) in places.items() if found.get(place) == old]
    if not known:
        return bytes(program)
    if len(known) != len(places):
        raise RuntimeError(f"{name} is not the program I know: {len(known)} of {len(places)} places match")
    result = bytearray(program)
    for place, (_, new) in places.items():
        struct.pack_into("<I", result, place, new)
    return bytes(result)
