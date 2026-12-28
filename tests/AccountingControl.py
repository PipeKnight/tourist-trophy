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
    expected = "80245eadf918947337a304cd8fd73760b1634bf45881c8daf6c3625f99ddbfb0"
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
        assert actual==DeviceDepth.at_step(*pair)
        assert sha256("\0".join(actual).encode()).hexdigest()==expected
        subprocess.run([*apply[:-1],"--reverse",apply[-1]],cwd=base,check=True)
        assert tuple(p.read_bytes().decode() for p in paths)==pair
        print("Exact accounting patch and reversal",expected)
        ThreadBoundary.hashes["accounting"] = expected
        ThreadBoundary.stage(work)
        ThreadBoundary.build(work,"accounting",DeviceDepth.at_step(*original),5)
        PublicationControl.playback(pair,actual)
