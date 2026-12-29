import struct
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import vectors

IDLE, UPPER = 0x8000033C, 0x2FF


class Vectors(unittest.TestCase):
    def test_every_place_where_the_block_can_start(self):
        code = bytearray(struct.pack("<II", IDLE, UPPER) * 2048)
        for place, low, up in ((2, IDLE, 1 << 30), (10, 0x20 << 25, 0), (20, 0x21 << 25, 0), (30, 0x24 << 25, 0),
                               (40, 0x28 << 25, 0), (50, 0x21 << 25, 1 << 31), (60, 0x25 << 25, 0)):
            struct.pack_into("<II", code, place * 8, low, UPPER | up)
        # the head, behind the end, the jumps and the calls, and right behind a call; not a branch, not a number
        self.assertEqual(vectors.starts(bytes(code)), [8 * n for n in (0, 4, 12, 21, 22, 32, 61, 62)])

    def test_the_empty_end_of_the_block_is_no_start(self):
        code = struct.pack("<II", 0x20 << 25, UPPER) + bytes(16376)
        self.assertEqual(vectors.starts(code), [0])

    def test_equal_records_count_once(self):
        with tempfile.TemporaryDirectory() as temp:
            code = struct.pack("<II", IDLE, UPPER) * 2048
            for name in ("AA_0000.bin", "BB_0290.bin"):
                (Path(temp) / name).write_bytes(code)
            self.assertEqual(list(vectors.programs(Path(temp))), [("0_0000.bin", code)])


if __name__ == "__main__":
    unittest.main()
