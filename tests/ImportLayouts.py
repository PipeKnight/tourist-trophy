"""Verify v12 layout detection with an incidental section marker in SPU2 RAM."""
from hashlib import sha256
import shutil
import struct
import subprocess
from unittest.mock import patch

import ChipTail
from ChipContinuity import edit
import LegacyEcho
import StateExchange as exchange


work = exchange.work
src = work/"new/src"
spu = 39912551
tag = b"spu2"+bytes(4)
size = struct.pack("<I",1 << 20)


def revise():
    # Keep both changes in disposable SDK sources. The public backend and
    # the packaged v13 reader remain untouched.
    with patch.object(ChipTail,"src",src):
        ChipTail.extend()
    path = src/"runtime/include/ps2/state.hpp"
    text = edit(path.read_text(),"    bool legacy_echo = false;", """    virtual bool word_at(std::size_t, std::uint32_t &) const { return false; }
    bool legacy_echo = false;""")
    text = edit(text,"    bool tag_at(std::size_t offset,", """    bool word_at(std::size_t offset, std::uint32_t &value) const override {
        if (offset > remaining() || remaining() - offset < sizeof value) return false;
        std::memcpy(&value, at_ + offset, sizeof value);
        return true;
    }
    bool tag_at(std::size_t offset,""")
    path.write_text(text)
    path = src/"runtime/src/iop/sio2.cpp"
    text = path.read_text()
    start = text.index("    if (s.loading() && !s.transient() && (s.version() == 12) &&")
    stop = text.index("    if (s.version() >= 12 && !s.legacy_echo)",start)
    text = text[:start]+"""    if (s.loading() && !s.transient() && s.version() == 12) {
        // Inspect only the two possible records, before applying either layout.
        // v12 serializes two cores, with variable-length DMA queues.
        const auto fits = [&s](std::size_t at, bool echo) {
            std::uint32_t words;
            if (!s.tag_at(at, "spu2") || !s.word_at(at + 8, words) || words != (1u << 20)) return false;
            at += 12 + 2 * words;
            for (int core = 0; core < 2; ++core) {
                at += 6597; // voice array through input_count
                std::uint32_t transfers;
                if (!s.word_at(at, transfers)) return false;
                at += 4;
                if (transfers > (s.remaining() - at) / 12) return false;
                at += 12ull * transfers + 1024; // madr, bytes, channel; then registers
            }
            return s.tag_at(at + 15 + (echo ? 16 : 0), "iopio");
        };
        const bool native = fits(sizeof(g_pads) + sizeof(g_mtap) + tail, false);
        const bool legacy = fits(sizeof(Pad) * 2 + tail, true);
        if (native == legacy) throw std::runtime_error("invalid or ambiguous v12 sound layout");
        s.legacy_echo = legacy;
    }
"""+text[stop:]
    path.write_text(text)
    subprocess.run(["cmake","--build",work/"new/build","-j","1","--target","ps2run"],check=True)


def check(mode,states):
    data = states["public"].read_bytes()
    native = states["prior"].read_bytes()
    extended = states["new"].read_bytes()
    assert len(data)==42025740 and sha256(data).hexdigest()=={
        "--ntsc":"05dd4ee654c3469dd80fb9d05afb558c92f30e34a96e234878baac6b8c52cbe3",
        "--pal":"250e30aaf37be607715d7e9c1bac23988faabc1585110c2a45e5aff01d7f83f9"}[mode]
    assert extended[:-576]==native and extended[-576:-568]==b"ttspu01\0"
    assert native[spu+32:spu+44]==data[spu:spu+12]==tag+size
    exchange.exchange("new","public",mode,states)
    for source in ("prior","new"):
        for target in ("prior","new"):
            exchange.exchange(source,target,mode,states)
    # Use the actual 4-pad SIO2 record, omitting the historical 16-byte
    # echo. Preserve all v12 sections outside the two different layouts.
    sio = data.rindex(b"sio2"+bytes(4))
    io = data.rindex(b"iopio"+bytes(3))
    assert sio==39912362 and native[sio:sio+8]==data[sio:sio+8]
    four = data[:sio]+native[sio:spu+32]+data[spu:io-16]+data[io:]
    assert len(four)==len(data)+16
    collision = data[:spu+32]+tag+bytes(4)+data[spu+44:]
    assert collision!=data
    double = data[:spu+32]+tag+size+data[spu+44:]
    assert double[spu:spu+12]==double[spu+32:spu+44]==tag+size
    first = spu+12+2097152+6597
    second = first+7625
    assert data[first:first+4]==data[second:second+4]==bytes(4)
    assert second+4+1024+15+16==io
    # One pending transfer per core. The two headers are identical, and
    # the next section has moved by 24 bytes.
    dma = struct.pack("<IIII",1,0x1000,32,4)
    queued = double[:first]+dma+double[first+4:second]+dma+double[second+4:]
    expected = 58982420 if mode=="--pal" else 49181508
    for label,content in (
            ("legacy",data),("noise-echo",data[:io-16]+bytes(range(16))+data[io:]),
            ("native",four),("tag-in-ram",collision),
            ("both-headers",double),("queued",queued),
            ("oversized",double[:first]+b"\xff"*4+double[first+4:]),
            ("broken-second",queued[:second+12]+b"\xff"*4+queued[second+16:]),
            ("pad",data[:spu]+b"X"+data[spu+1:]),
            ("io",data[:io]+b"X"+data[io+1:]),
            ("missing-echo",data[:io-16]+data[io:]),
            ("wrong-size",collision[:spu+8]+bytes(4)+collision[spu+12:]),
            ("bad-native",four[:spu+40]+bytes(4)+four[spu+44:])):
        for target in ("public","prior","new"):
            if target=="public" and label not in ("legacy","tag-in-ram","noise-echo","both-headers","queued"):
                continue
            if target=="prior" and label in ("both-headers","queued","oversized","broken-second"):
                # The prior reader would deserialize guest samples as live
                # device fields. Do not feed it unbounded transfer counts.
                continue
            home = work/(target+mode+"-"+label)
            (home/"states").mkdir(parents=True)
            state = home/"states"/states["public"].name
            state.write_bytes(content)
            valid = label in ("legacy","native","noise-echo","both-headers","queued") or label=="tag-in-ram" and target!="prior"
            for live in (False,True):
                result = exchange.launch(target,mode,home,**({"keys":"7:load"} if live else {"state":state}))
                code,log = result
                assert state.read_bytes()==content
                if valid:
                    cycles = exchange.cycles(target,mode) if target=="public" else expected
                    assert not code and f"10 frames, {cycles} cycles:" in log and "[peek] 00101000: 00005AA5" in log
                    assert ("(frame 3)" in log and "in 14 refreshes" in log if live else
                            "[state] loaded frame 3" in log.splitlines())
                else:
                    reason = ("invalid or ambiguous v12 sound layout" if target=="new" else
                              "state section mismatch at iopio" if label in ("missing-echo","io") else
                              "state section mismatch at spu2" if label=="pad" else
                              "invalid SPU2 RAM size" if target=="prior" else "state section mismatch at spu2")
                    assert code==int(not live) and ("[state] quick load failed: " if live else
                            "[state] cannot load: ")+reason in log, log[-2500:]
                    if live:
                        exchange.finished(target,mode,result,10)
            print(mode,label,target,"accepted twice" if valid else "rejected twice; rollback passed")
    assert all(p.read_bytes()==original for p,original in zip(states.values(),(data,native,extended),strict=True))


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    exchange.build("public",jobs=1)
    LegacyEcho.new_reader()
    (work/"prior/build").mkdir(parents=True)
    for path in ("build/ps2run","test.elf"):
        shutil.copy2(work/"new"/path,work/"prior"/path)
    exchange.versions["prior"]=13
    revise()
    with patch.object(ChipTail,"src",src), patch.object(ChipTail,"pkg",work/"new"):
        ChipTail.chips()
    for mode in ("--ntsc","--pal"):
        check(mode,{name:exchange.save(name,mode) for name in ("public","prior","new")})
    print("Both v12 layouts and the optional v13 record passed both regions.")
