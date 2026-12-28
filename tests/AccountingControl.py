"""Verify the standalone patch on the already-paired 5x mixer."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile

import DeviceDepth
import PublicationControl
import ThreadBoundary


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host = Path(sys.argv[1])
    original = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    pair = DeviceDepth.paired(*original)
    assert sha256("\0".join(pair).encode()).hexdigest()==ThreadBoundary.hashes["stock"]
    expected = "81a9e899c3b7477a12a79015f8a9778f9325f4d15a17b71a6924874a437a7725"
    with tempfile.TemporaryDirectory() as name:
        base = Path(name)
        work = base/"host"
        work.mkdir()
        paths = [work/("stretch."+s) for s in ("hpp","cpp")]
        for path,source in zip(paths,pair,strict=True):
            path.write_bytes(source.encode())
        apply = ["git","-c","core.autocrlf=false","apply","--no-index",
                 str(Path(__file__).with_name("audio-accounting.patch").resolve())]
        subprocess.run(apply,cwd=base,check=True)
        actual = tuple(path.read_bytes().decode() for path in paths)
        assert actual==DeviceDepth.accounting(*pair)
        assert sha256("\0".join(actual).encode()).hexdigest()==expected
        subprocess.run([*apply[:-1],"--reverse",apply[-1]],cwd=base,check=True)
        assert tuple(p.read_bytes().decode() for p in paths)==pair
        print("Exact accounting patch and reversal",expected)
        ThreadBoundary.hashes["accounting"] = expected
        ThreadBoundary.stage(work)
        ThreadBoundary.build(work,"accounting",DeviceDepth.accounting(*original),5)
        PublicationControl.playback(pair,actual)
