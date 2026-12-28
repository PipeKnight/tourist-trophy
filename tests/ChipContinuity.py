"""Compare the disk format, two isolated extensions and transient SPU2 restores."""
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
pkg = root/"local/migration"
src, build = pkg/"src", pkg/"chip"


def edit(text, before, after):
    assert text.count(before)==1, before
    return text.replace(before,after)


def main():
    subprocess.run([sys.executable,"-B",pkg/"TouristTrophy/support/tools/backend.py",src,
                    "--downloads",pkg/"downloads"],check=True)
    assert (src/".tt-backend").read_text().strip()==(
        "845a44465c6ee96c78f5bd24e994d37d83611e3fa1968f2358c67a0b785ad6d8-linux")
    test = src/"tests/spu2_mix_random.cpp"
    original = test.read_text()
    extra = "#include <algorithm>\n" + Path(__file__).with_suffix(".cpp").read_text()
    test.write_text(edit(original,"int main(","int original_random_mix(")+"\n"+extra)
    subprocess.run(["cmake","-G","Ninja","-S",src,"-B",build,"-DCMAKE_BUILD_TYPE=Release",
                    "-DCMAKE_CXX_FLAGS=-ffp-contract=off","-DPS2_GENERATED="],check=True)

    def run(label):
        subprocess.run(["cmake","--build",build,"-j","1","--target","ps2spu2mixrandomtest"],check=True)
        output = subprocess.check_output([build/"ps2spu2mixrandomtest"],text=True,timeout=180)
        data = {}
        for line in output.splitlines():
            if not line.startswith("chip "):
                print(line)
                continue
            seed,mode,size,first,last,changed,ram = map(int,line.split()[1:])
            assert (seed,mode) not in data
            data[seed,mode] = size,first,last,changed,ram
        assert len(data)==1440
        for start,kind in ((0,"ordinary"),(120,"overwrite core 0"),(240,"overwrite core 1")):
            for mode in (0,13,14,15):
                rows = [data[i,mode] for i in range(start,start+120)]
                changed = [r for r in rows if r[3]]
                print(label,kind,mode,"PCM failures",len(changed),"RAM failures",sum(bool(r[4]) for r in rows),
                      "stereo frames changed",sum(r[3] for r in changed),
                      "first/last",min((r[1] for r in changed),default=None),max((r[2] for r in changed),default=None))
        return data

    before = run("original")
    chip = src/"runtime/src/iop/spu2.cpp"
    modified = edit(chip.read_text(),"if (s.transient()) {\n        s.pod(g_block_end);",
                    "if (s.transient() || s.version() >= 15) s.pod(g_block_end);\n"
                    "    if (s.transient() || s.version() >= 14) {")
    chip.write_text(edit(modified,"if (!s.transient() && s.loading())",
                        "if (!s.transient() && s.version() < 15 && s.loading())"))
    after = run("extended")
    for i in range(360):
        assert before[i,0]==after[i,0] and before[i,0][3:]==(0,0)
        assert before[i,13]==before[i,14]==before[i,15]==after[i,13]
        for mode,delta in ((14,464),(15,560)):
            assert after[i,mode][0]==before[i,13][0]+delta
        assert after[i,15][3:]==(0,0)
    assert sum(bool(before[i,13][3]) for i in range(120))==107
    assert sum(before[i,13][3] for i in range(120))==3284
    assert all(after[i,14][3:]==(0,0) for i in range(120))
    for start in (120,240):
        assert any(after[i,14][3] for i in range(start,start+120))
    print("Both reloads agreed for every stream. No machine save was changed.")


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    main()
