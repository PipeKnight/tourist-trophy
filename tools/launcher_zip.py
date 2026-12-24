"""Open the support ZIP inside the Windows launcher, or unpack it: launcher_zip.py EXE FOLDER

.NET embeds the ZIP as a resource. The app icon follows it and is larger than the 64 KB in which zipfile looks for the end of an archive."""
import io
from pathlib import Path
import sys
import zipfile


def open_zip(launcher):
    data = Path(launcher).read_bytes()
    return zipfile.ZipFile(io.BytesIO(data[:data.rindex(b"PK\x05\x06") + 22]))


if __name__ == "__main__":
    with open_zip(sys.argv[1]) as archive:
        archive.extractall(sys.argv[2])
