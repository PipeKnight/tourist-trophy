"""Try a backwards-readable v13 extension only in an unpacked migration package."""
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess

from ChipContinuity import edit, pkg, src
import StateExchange as exchange


def extend():
    def apply(path, *changes):
        path = src/path
        text = path.read_text()
        for old,new in changes:
            text = edit(text,old,new)
        path.write_text(text)
        print(path.relative_to(src),sha256(path.read_bytes()).hexdigest())

    apply("runtime/include/ps2/state.hpp",
          ("    virtual ~Stream() = default;", """    virtual ~Stream() = default;
    virtual std::size_t remaining() const { return 0; }"""),
          ("    Reader(const std::uint8_t *data,", """    std::size_t remaining() const override { return std::size_t(end_ - at_); }
    Reader(const std::uint8_t *data,"""))
    declaration = "void state(ps2::state::Stream &s);"
    apply("runtime/src/iop/spu2.hpp",
          (declaration,declaration+"\nvoid disk_tail(ps2::state::Stream &s);"))
    anchor = "void state(ps2::state::Stream &s) {"
    apply("runtime/src/iop/spu2.cpp",(anchor,"""// The original v13 reader stops at the first end tag. Keep the
// original prefix and finish the optional record with a second end tag
// for the Quick file check. An old file has no record at all.
void disk_tail(ps2::state::Stream &s) {
    if (s.transient() || s.version()!=13 || (s.loading() && !s.remaining())) return;
    s.tag("ttspu01");
    for (auto &core : g_block_end) for (auto &voice : core) for (bool &flag : voice) {
        std::uint8_t bit = flag ? 1 : 0;
        s.pod(bit);
        if (bit>1) throw std::runtime_error("invalid SPU2 block flag");
        if (s.loading()) flag = bit!=0;
    }
    s.pod(g_reverb_history);
    s.tag("end");
    if (s.loading() && s.remaining()) throw std::runtime_error("extra SPU2 state data");
}

"""+anchor))
    apply("runtime/src/system.cpp",('    s.tag("end");','    s.tag("end");\n    iop::spu2::disk_tail(s);'))


def chips():
    test = src/"tests/spu2_mix_random.cpp"
    extra = Path(__file__).with_name("ChipContinuity.cpp").read_text()
    extra = edit(extra,"    void bytes(void *p,", """    std::size_t remaining() const override { return data.size()-cursor; }
    void bytes(void *p,""")
    extra = edit(extra,"{0,13,14,15}","{0,13,13,13}")
    extra = edit(extra,"        iop::state(writer);\n    }","""        iop::state(writer);
        if (i==3) spu2::disk_tail(writer);
    }""")
    extra = edit(extra,"            iop::state(reader);","""            iop::state(reader);
            spu2::disk_tail(reader);""")
    extra = edit(extra,"index,modes[i],","index,i,")
    test.write_text(edit(test.read_text(),"int main(","int original_random_mix(")+"\n#include <algorithm>\n"+extra)
    subprocess.run(["cmake","--build",pkg/"build","-j","1","--target","ps2spu2mixrandomtest"],check=True)
    output = subprocess.check_output([pkg/"build/ps2spu2mixrandomtest"],text=True,timeout=180)
    table = {}
    for line in output.splitlines():
        if not line.startswith("chip "):
            print(line)
            continue
        index,i,size,first,last,count,ram = map(int,line.split()[1:])
        assert (index,i) not in table
        table[index,i] = size,first,last,count,ram
    assert len(table)==1440
    for index in range(360):
        assert table[index,1]==table[index,2]
        assert table[index,3][0]==table[index,1][0]+576
        assert table[index,3][1:]==table[index,0][1:]==(1024,0,0,0)
    for start in range(0,360,120):
        original = [table[i,1] for i in range(start,start+120)]
        print(start,"old PCM failures",sum(bool(v[3]) for v in original),
              "old RAM failures",sum(bool(v[4]) for v in original),"new exact 120/120")
    assert sum(table[i,1][3] for i in range(120))==3284


def reject(mode,state):
    data = state.read_bytes()
    assert data[-576:-568]==b"ttspu01\0" and data[-8:]==b"end"+bytes(5)
    folder = exchange.work/("damage"+mode)
    (folder/"states").mkdir(parents=True)
    sample = folder/"states"/state.name
    for label,bad,reason in (
            ("tag",data[:-576]+b"X"+data[-575:],"state section mismatch at ttspu01"),
            ("flag",data[:-568]+b"\x02"+data[-567:],"invalid SPU2 block flag"),
            ("short",data[:-9]+data[-8:],"state file is truncated"),
            ("extra",data+data[-8:],"extra SPU2 state data")):
        sample.write_bytes(bad)
        code,log = exchange.launch("migration",mode,folder,state=sample)
        assert code==1 and "[state] cannot load: "+reason in log and "[state] loaded frame" not in log
        result = exchange.launch("migration",mode,folder,keys="7:load")
        exchange.finished("migration",mode,result,10)
        assert "[state] quick load failed: "+reason in result[1]
        assert sample.read_bytes()==bad and state.read_bytes()==data
        print(mode,label,"startup rejected, live rollback passed")


def main():
    old = exchange.build("migration",jobs=1)
    assert (src/".tt-backend").read_text().strip()==(
        "845a44465c6ee96c78f5bd24e994d37d83611e3fa1968f2358c67a0b785ad6d8-linux")
    previous = exchange.work/"previous"
    (previous/"build").mkdir(parents=True)
    shutil.copy2(old,previous/"build/ps2run")
    shutil.copy2(pkg/"test.elf",previous/"test.elf")
    exchange.versions["previous"] = 13
    extend()
    chips()
    subprocess.run(["cmake","--build",pkg/"build","-j","1","--target","ps2run"],check=True)
    assert old.read_bytes()!=(previous/"build/ps2run").read_bytes()
    for mode in ("--ntsc","--pal"):
        states = {name:exchange.save(name,mode) for name in ("previous","migration")}
        original = states["previous"].read_bytes()
        new = states["migration"].read_bytes()
        assert len(original)==42025760 and new[:-576]==original
        for source in states:
            for target in states:
                exchange.exchange(source,target,mode,states)
        reject(mode,states["migration"])
    print("Both v13 readers and both writers passed NTSC and PAL; unchanged prefix, 576-byte extension.")


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    main()
