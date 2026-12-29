"""Exercise the packaged readers and launch commands with the two-sprite EE test only."""
from hashlib import sha256
import json
import os
import re
import signal
from pathlib import Path
from struct import pack
import subprocess
import sys
import tempfile
import zlib

from Crypto.Cipher import Salsa20
from PackageUpdates import (app, cards, check_launch_cache, entries, fixture,
                            launcher_arguments, ntsc_cycles, PAL_FIELD, player_hashes, root, verify_slot)
from check_install import easy_setup
from check_runtime import profile_arguments


def sprite_core(pal):
    """Encode only the existing synthetic test, with a separate zero data page."""
    code = fixture(512 if pal else 448)[256:]
    payload = (pack("<HHIIII", 0, 0, 2, 0x100000, 0x100000, len(code)) + code +
               pack("<II", 0x101000, 16) + bytes(16))
    container = pack("<HI", 0x101, len(payload)) + zlib.compress(payload, wbits=-15)
    nonce = b"QA-EU-01" if pal else b"QA-US-01"
    body = nonce + Salsa20.new(key=b"PolyphonyDigital", nonce=nonce).encrypt(container)
    crc = 0xffffffff
    for byte in body:
        crc ^= byte << 24
        for _ in range(8):
            crc = ((crc << 1) ^ (0x1edc6f41 if crc >> 31 else 0)) & 0xffffffff
    return body + pack("<I", crc ^ 0xffffffff)


def image(program, *, changed=False, version="1.00", wrong=False, layout="regular"):
    """A small ISO descriptor, two directory sectors and one sector per test file."""
    pal = program == app.EUROPE
    mode = "PAL" if pal != wrong else "NTSC"
    cfg = f"BOOT2 = cdrom0:\\{program};1\r\nVER = {version}\r\nVMODE = {mode}\r\n"
    files = {"SYSTEM.CNF": cfg.encode(), program: fixture()+b"CORE.TT",
             "TT.VOL": b"QA", "IOPRP300.IMG": b"QA", "CORE.TT": sprite_core(pal)}
    for name in ("DBCMAN DS2U_D LIBPDI LIBSD MCMAN MCSERV MTAPMAN PADMAN PDICDVD PDISPU2 "
                 "PDISTR PDIUSB SIO2D SIO2MAN USBD USTORAGE").split():
        files[f"IRX/{name}.IRX"] = b"\x7fELF" + name.encode() + bytes([changed and name=="PADMAN"])
    block = 2048
    assert layout in ("regular", "relocated", "missing")
    root_sector = 18 if layout == "regular" else 20 + len(files)
    root_size = block if layout == "regular" else 2*block
    count = 20 + len(files) + (0 if layout == "regular" else 2)
    iso = bytearray(block*count)

    def both(n, size=4):
        return n.to_bytes(size, "little")+n.to_bytes(size, "big")

    def entry(name, sector, size=block, directory=True):
        length = (34+len(name)) & ~1
        record = (bytes([length, 0]) + both(sector) + both(size) + bytes([126, 12, 28, 0, 0, 0, 0]) +
                  bytes([2 if directory else 0, 0, 0]) + both(1, 2) + bytes([len(name)]) + name)
        return record.ljust(length, b"\0")

    def put(sector, offset, data):
        assert offset + len(data) <= block
        at = sector*block + offset
        iso[at:at+len(data)] = data

    put(16, 0, b"\x01CD001\x01")
    put(16, 40, b"QA SPRITES".ljust(32))
    put(16, 80, both(count))
    put(16, 120, both(1, 2)*2 + both(block, 2))
    put(16, 156, entry(b"\0", root_sector, root_size))
    put(17, 0, b"\xffCD001\x01")
    dirs = {root_sector: entry(b"\0", root_sector, root_size)+entry(b"\1", root_sector, root_size),
            19: entry(b"\0", 19)+entry(b"\1", root_sector, root_size)}
    dirs[root_sector] += entry(b"IRX", 19)
    for sector, (path, data) in enumerate(files.items(), 20):
        put(sector, 0, data)
        if path=="TT.VOL" and layout!="regular":
            # Use two valid but unrelated files pointing at another sector.
            # Only the versioned entry on the far side of the padding is the volume.
            for decoy in (b"XTT.VOL;1",b"TT.VOL"):
                dirs[root_sector] += entry(decoy,20,len(files["SYSTEM.CNF"]),False)
            if layout=="relocated":
                put(root_sector+1,0,entry(b"tt.vol;1",sector,len(data),False))
            continue
        dirs[19 if "/" in path else root_sector] += entry((Path(path).name+";1").encode(), sector, len(data), False)
    for sector, records in dirs.items():
        put(sector, 0, records)
    return iso


def check(stage, build):
    assert build in ("previous","candidate","accounting","progress","pacing","volume","regional")
    volume = build in ("volume","regional")
    data = stage/"player"
    setup = data/"cache/setup"
    (data/"mods").mkdir(parents=True)
    (data/"mods/keep.txt").write_text("unchanged")
    (data/"keys.ini").write_bytes(b"cross = P, Space\n")
    discs = {}
    for program, card in cards.items():
        discs[program] = stage/f"test [{program}].iso"
        discs[program].write_bytes(image(program))
        (data/card).write_bytes(b"\xff"*(16384*528))
    protected = player_hashes(data)
    if sys.platform=="win32":
        base = root/"local"/build
        packed, = base.glob("*.exe")
        archive, = base.glob("*.zip")
        install = stage/"Easy Setup [test]"
        unpacked, _ = easy_setup(archive, packed, install, discs[app.USA], data)
        profile = json.loads((install/"recomplauncher.json").read_bytes())
        commands = {p: profile_arguments(profile, unpacked.name, d, data) for p,d in discs.items()}
    else:
        packed, unpacked = entries(build)
        commands = {p: launcher_arguments(unpacked, d, data) for p,d in discs.items()}
    slots, receipts, hashes = {}, {}, {}

    def run(exe, args, expected=None):
        # Exercise quiet launch with redirected output, independent of the
        # hosted worker's own terminal and without any real desktop input.
        quiet = volume and sys.platform=="win32" and "--direct" in args
        result = subprocess.run([exe,*args], cwd=stage, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                creationflags=subprocess.CREATE_NO_WINDOW if quiet else 0,
                                timeout=1500, text=True, errors="replace")
        if bool(result.returncode) != bool(expected) or (expected and expected not in result.stdout):
            raise RuntimeError(f"{exe.name} expected {expected or 'success'}: {result.stdout[-3500:]}")
        assert protected==player_hashes(data)
        return result.stdout

    def snapshot():
        return {p:(p.read_bytes(),p.stat().st_mtime_ns) for p in setup.glob("*/ready.json")}

    for exe in (packed, unpacked):
        assert run(exe, ["--version"]).strip()=="Tourist Trophy Recomp "+("1.0.0" if volume else "0.1.2-dev")
    for program, disc in discs.items():
        serial, mode = ("SCES-53372", "PAL") if program==app.EUROPE else ("SCUS-97502", "NTSC")
        for exe in (packed, unpacked):
            inspect = ["--inspect-disc", "--disc", disc]
            text = run(exe, inspect)
            assert f"{serial} v1.00 {mode}" in text, text
            match = re.search(r"EE ELF (\d+) bytes, SHA-256 ([0-9a-f]{64})", text)
            assert match and int(match[1])==8208, text
            assert match[2] == ("46394290f3e13113a12dd3b4325cd5b612a67de61cf1b4b2be3f7a167e69bfe6"
                                if program==app.EUROPE else
                                "688dee97198b92ade56f4ff6b74ac896dfb4f229da8f6e8cda52fe89b83922a7")
            assert hashes.setdefault(program,match[2])==match[2]
            assert " | TT.VOL 2 bytes | " in text
            disc.write_bytes(image(program,layout="relocated"))
            assert run(exe,inspect)==text
            disc.write_bytes(image(program,layout="missing"))
            run(exe,inspect,"TT.VOL;1")
            disc.write_bytes(image(program, wrong=True))
            run(exe, inspect, "Expected Tourist Trophy")
            disc.write_bytes(image(program)[:-2048])
            run(exe, inspect, "Truncated ISO volume")
            disc.write_bytes(image(program))
        print(program, "both readers", hashes[program], "relocated volume matched; decoys, wrong mode and truncation rejected")
    assert len(set(hashes.values()))==2 and not (data/"cache").exists()
    common = ["--jobs","1","--api","software","--presentation","sdl"]
    warning = "WARNING: The game data on this disc image"
    compared = "Checking the game data on the disc image: 100 %"

    def comparison(program):
        return setup/f"disc-contents-{program}.json"

    def verify_comparison(program):
        disc = discs[program]
        path = comparison(program)
        result = json.loads(path.read_bytes())
        expected = ("d87fedd2912c247a763da8a2ba4fa634561edf55da63cfa923ae41338aa0bb72" if program==app.EUROPE else
                    "2d9db9e5b1547148ae0ffba4ff12984238e804f6fb22ad988abd4640e861d871")
        assert result["image"]==[str(disc.resolve()),disc.stat().st_size,disc.stat().st_mtime_ns,expected]
        assert result["known"] is False
        assert list(setup.glob(path.stem+"*")) == [path]

    def comparisons():
        return {p:(p.read_bytes(),p.stat().st_mtime_ns) for p in setup.glob("disc-contents*")}

    for program, disc in discs.items():
        prepare, direct = commands[program]
        before = set((data/"logs").glob("*.log"))
        if volume:
            disc.write_bytes(image(program,layout="relocated"))
            # An unwritable result must fail before setup can publish a receipt.
            blocked = comparison(program)
            blocked.mkdir(parents=True)
            try:
                failure = run(unpacked,[*prepare,*common],blocked.name)
                assert failure.count(compared)==1 and "Building CXX object" not in failure
                assert snapshot()==receipts and set((data/"logs").glob("*.log"))==before
            finally:
                blocked.rmdir()
            assert not list(setup.glob(blocked.stem+"*"))
            print(program,"failed comparison did not publish an installation")
        if build!="previous" and os.name=="posix":
            # Only the extracted launcher's new session. Keep the mounted image
            # and previously prepared edition available throughout recovery.
            with subprocess.Popen([unpacked,*prepare,*common],cwd=stage,stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT,start_new_session=True) as child:
                for line in child.stdout:
                    if b"Building CXX object" in line and b"unit_" in line:
                        os.killpg(child.pid,signal.SIGKILL)
                        break
                else:
                    raise RuntimeError("Missing EE compilation before interruption")
                child.communicate(timeout=60)
                assert child.returncode!=0
            assert snapshot()==receipts and protected==player_hashes(data)
            run(packed, [*direct,*common,"--frames","10"], "Setup missing or incomplete")
            assert snapshot()==receipts and all(app.valid(s) for s in slots.values())
            print(program,"interrupted EE compilation: no receipt, direct refused, other slots intact")
            if volume:
                verify_comparison(program)
        text = run(packed, [*prepare,*common])
        assert text.count("Verified reuse of 2 compiled vector programs")==1, text[-1500:]
        if volume:
            assert text.count(compared)==int(os.name!="posix") and text.count(warning)==1
            verify_comparison(program)
        path, = snapshot().keys()-receipts.keys()
        slot = slots[program] = path.parent
        verify_slot(slot, build, program)
        assert app.fingerprint(slot/"game"/program)==hashes[program]
        deps = dict(line.split("  ",1)[::-1] for line in (slot/"game"/app.DEPENDENCIES).read_text().splitlines())
        assert deps["/IRX/PADMAN.IRX;1"]==sha256(b"\x7fELFPADMAN\0").hexdigest()
        receipts[path] = snapshot()[path]
        layout = "relocated" if volume else "regular"
        original = disc.read_bytes()
        changed = image(program, changed=True, layout=layout)
        assert sum(a!=b for a,b in zip(original,changed,strict=True))==1
        disc.write_bytes(changed)
        run(unpacked, [*direct,*common,"--frames","10"], "Setup missing or incomplete")
        disc.write_bytes(original)
        assert snapshot()==receipts and set((data/"logs").glob("*.log"))==before
        if volume:
            old = json.loads(comparison(program).read_bytes())["image"][2]
            os.utime(disc,ns=(old+2000000000,old+2000000000))
            refreshed = run(unpacked,[*prepare,*common])
            assert refreshed.count(compared)==refreshed.count(warning)==1
            assert refreshed.count("Reusing verified EE build and warmed VU cache")==1
            verify_comparison(program)
            assert snapshot()==receipts and set((data/"logs").glob("*.log"))==before
        print(program, "verified cold setup and rejected a PADMAN-only change")

    def launch(exe, program, *, change_version=False):
        before = set((data/"logs").glob("*.log"))
        records = comparisons()
        if not volume or change_version:
            discs[program].write_bytes(image(program, version="1.01" if (volume or exe==unpacked) else "1.00"))
        text = run(exe, [*commands[program][1],*common,"--frames","10"])
        assert text.count("Reusing verified EE build and warmed VU cache")==1
        session, = set((data/"logs").glob("*.log"))-before
        log = check_launch_cache(session, slots[program], program, 2)
        if volume:
            assert comparisons() == records
            assert "Checking the game data" not in text
            cached = not change_version
            assert text.count(warning)==int(cached)
            note = "differ from the known disc" if cached else "not compared yet"
            assert re.findall(r"^\[setup\] disc contents: (.+)$",log,re.M)==[note]
            print(program,"direct:",note)
        assert re.findall(r"^\[mc\] card in slot (.*)$",log,re.M)==[f"1: {data/cards[program]}"]
        assert "[mc] card file written:" not in log and "[mc] card use so far:" not in log
        cycles = 10*PAL_FIELD if program==app.EUROPE else ntsc_cycles(10)
        assert re.findall(r"^\[ee\] stopped after (.+)$",log,re.M)==[
            f"10 frames, {cycles} cycles: frame limit reached"]
        assert "[window] presenting through SDL" in log
        assert snapshot()==receipts and all(app.valid(s) for s in slots.values())
        print(exe.name,program,"direct, two VU programs, correct card and 10 SDL refreshes")

    for exe in (unpacked, packed):
        for program in discs:
            launch(exe, program, change_version=exe==packed)
    print("Both packaged readers: 4 relocated volumes, 12 bad inspections, 2 cold installs, 2 changed dependencies and 4 starts passed.")
    if build!="previous":
        for program, slot in slots.items():
            path = slot/"ready.json"
            inventory = json.loads(receipts.pop(path)[0])
            before = set((data/"logs").glob("*.log"))
            unit = next((slot/"game/generated").glob("unit_*.cpp"))
            with unit.open("r+b") as f:
                f.write(b"BAD")
            assert app.fingerprint(unit)!=inventory[unit.relative_to(slot).as_posix()]
            (slot/"build"/app.RUNNER).rename(stage/(program+".runner"))
            next(slot/k for k in inventory if k.startswith("vu/")).rename(stage/(program+".lib"))
            prepare,direct = commands[program]
            run(packed, [*direct,*common,"--frames","10"], "Setup missing or incomplete")
            assert snapshot()==receipts
            text = run(unpacked, [*prepare,*common])
            assert text.count("Verified reuse of 2 compiled vector programs")==1
            if volume:
                assert text.count(compared)==text.count(warning)==1
                verify_comparison(program)
            assert set((data/"logs").glob("*.log"))==before
            verify_slot(slot,build,program)
            assert app.fingerprint(unit)==inventory[unit.relative_to(slot).as_posix()]
            receipts[path] = snapshot()[path]
            launch(packed,program)
            print(program,"EE, runner and VU repaired, both slots intact")
        assert len(list((data/"logs").glob("*.log")))==6


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    with tempfile.TemporaryDirectory(prefix="TT [QA] ",dir=root/"local") as folder:
        check(Path(folder).resolve(), os.environ.get("TEST_BUILD","previous"))
