"""Exercise the upstream TT profile's two-pad v12 importer against real synthetic saves."""
from hashlib import sha256
import re
import subprocess
import sys
import zipfile

import StateExchange as exchange
import backend

revision = "30bb7a85eedf77abe326bd8a31572becf03257b8"
work = exchange.work


def new_reader():
    repo = exchange.root/"sdk"
    assert subprocess.check_output(["git","-C",repo,"rev-parse","HEAD"],text=True).strip()==revision
    archive = work/"sdk.zip"
    subprocess.run([sys.executable,"-B",repo/"scripts/export_backend.py","tourist-trophy",revision,archive],check=True)
    dest = work/"new"
    with zipfile.ZipFile(archive) as sdk:
        sdk.extractall(dest)
    src = dest/"src"
    (dest/("ps2-native-recomp-"+revision)).rename(src)
    assert (src/"PIPEKNIGHT").read_text().splitlines()==["tourist-trophy",revision]
    assert (src/"LICENSE").read_bytes()==(repo/"LICENSE").read_bytes()
    backend.sdks(work/"downloads",src/"third_party")
    exchange.versions["new"] = 13
    exchange.build("new",jobs=1,exported=True)
    assert (dest/"test.elf").read_bytes()==(work/"public/test.elf").read_bytes()


def check(mode):
    states = {name:exchange.save(name,mode) for name in ("public","new")}
    source = states["public"]
    data = source.read_bytes()
    assert len(data)==42025740 and sha256(data).hexdigest()=={
        "--ntsc":"05dd4ee654c3469dd80fb9d05afb558c92f30e34a96e234878baac6b8c52cbe3",
        "--pal":"250e30aaf37be607715d7e9c1bac23988faabc1585110c2a45e5aff01d7f83f9"}[mode]
    exchange.exchange("new","public",mode,states)
    exchange.exchange("new","new",mode,states)
    home = work/("legacy"+mode)
    (home/"states").mkdir(parents=True)
    sample = home/"states"/source.name
    spu = data.rindex(b"spu2"+bytes(4))
    io = data.rindex(b"iopio"+bytes(3))
    assert spu==39912551 and spu+32<io<42025008
    # The event for field 4 is part of the old save. Only fields 5..10
    # use the new fractional NTSC clock. PAL never changed.
    expected = 58982420 if mode=="--pal" else 4*4915202+6*4920116+4
    failures = []
    for label,content,reason in (
            ("intact",data,None),
            ("pad",data[:spu]+b"X"+data[spu+1:],"spu2"),
            ("echo",data[:io-16]+data[io:],"iopio"),
            ("io",data[:io]+b"X"+data[io+1:],"iopio")):
        sample.write_bytes(content)
        for live in (False,True):
            code,log = exchange.launch("new",mode,home,**({"keys":"7:load"} if live else {"state":sample}))
            assert source.read_bytes()==data and sample.read_bytes()==content
            if reason:
                marker = "[state] quick load failed: " if live else "[state] cannot load: "
                ok = marker+"state section mismatch at "+reason in log and code==int(not live)
                if live:
                    exchange.finished("new",mode,(code,log),10)
            else:
                marker = "(frame 3)" if live else "[state] loaded frame 3"
                ok = (not code and marker in log and "[peek] 00101000: 00005AA5" in log and
                      f"10 frames, {expected} cycles:" in log and (not live or "in 14 refreshes" in log))
            print(mode,label,"live" if live else "startup", "ok" if ok else "FAILED",
                  re.findall(r"stopped after \d+ frames, (\d+) cycles",log))
            if not ok:
                failures.append((mode,label,live))
    return failures


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    exchange.build("public",jobs=1)
    new_reader()
    errors = check("--ntsc")+check("--pal")
    assert not errors,errors
    print("Both original v12 states imported. All 12 damaged loads rejected. Rollback preserved both formats.")
